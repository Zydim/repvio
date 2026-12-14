import logging
import os
from datetime import datetime

import stripe
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, EmailStr
from sqlalchemy.orm import Session

from models.database import User, apply_pending_plan, get_db
from services.email_service import (
    send_cancellation_confirmation,
    send_cancellation_request_receipt,
    send_cancellation_request_to_owner,
)
from utils.auth import verify_user_token

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/payment")

stripe.api_key = os.getenv("STRIPE_SECRET_KEY")

# Preis-IDs per Umgebungsvariable — beim Wechsel auf Stripe-Live nur die Variablen tauschen.
# Fallback = aktuelle Test-Preise.
PRICE_MAP = {
    "pro": os.getenv("STRIPE_PRICE_PRO", "price_1Umas51Mjn2g7FFmHlkef7u2"),  # 5 € Gründerpreis (Test)
    "elite": os.getenv("STRIPE_PRICE_ELITE", "price_1TGPZx1Mjn2g7FFmAebOA3ek"),
}

# Neu buchbar ist nur Pro. Elite bleibt im PRICE_MAP, damit bestehende Elite-Abos
# (Webhooks, Kündigung, Wechsel zurück) weiter funktionieren.
BOOKABLE_PLANS = {"pro"}
NOT_BOOKABLE_DETAIL = "Dieser Plan kann nicht mehr neu gebucht werden."

# Abo-Status, bei denen der Nutzer kein bezahltes Abo mehr hat
ENDED_SUBSCRIPTION_STATUSES = {"canceled", "unpaid", "incomplete_expired"}

# Erste Adresse aus CORS_ORIGIN = Hauptadresse für Links (E-Mails, Stripe-Rücksprung)
FRONTEND_URL = os.getenv("CORS_ORIGIN", "http://localhost:3000").split(",")[0].strip()


def stripe_obj_to_dict(obj):
    """Safely convert a Stripe object/metadata to a plain dict."""
    if obj is None:
        return {}
    try:
        return {k: v for k, v in obj.items()}
    except Exception:
        try:
            return obj._data.copy()
        except Exception:
            return {}


class CheckoutRequest(BaseModel):
    email: EmailStr
    plan: str


@router.post("/create-checkout-session")
def create_checkout_session(body: CheckoutRequest, db: Session = Depends(get_db)):
    if body.plan not in PRICE_MAP:
        raise HTTPException(status_code=400, detail="Ungültiger Plan.")
    if body.plan not in BOOKABLE_PLANS:
        raise HTTPException(status_code=400, detail=NOT_BOOKABLE_DETAIL)

    user = db.query(User).filter(User.email == body.email).first()
    if not user:
        raise HTTPException(status_code=404, detail="Benutzer nicht gefunden.")

    if user.plan == body.plan:
        raise HTTPException(status_code=400, detail=f"Du hast bereits den {body.plan.capitalize()}-Plan.")

    # Bestehendes bezahltes Abo → kein zweites Abo anlegen, sondern über /change-plan wechseln
    if user.plan in PRICE_MAP and user.stripe_subscription_id:
        raise HTTPException(
            status_code=400,
            detail="Du hast bereits ein Abo. Nutze 'Plan wechseln', damit du nicht doppelt zahlst.",
        )

    try:
        # Keine feste Liste → Stripe zeigt alle im Dashboard aktivierten Zahlarten
        # (Karte, PayPal, SEPA-Lastschrift, Apple Pay, Google Pay …)
        session = stripe.checkout.Session.create(
            mode="subscription",
            line_items=[{"price": PRICE_MAP[body.plan], "quantity": 1}],
            customer_email=body.email,
            success_url=f"{FRONTEND_URL}/pricing?success=true&session_id={{CHECKOUT_SESSION_ID}}",
            cancel_url=f"{FRONTEND_URL}/pricing?canceled=true",
            metadata={"user_email": body.email, "plan": body.plan},
        )
    except stripe.StripeError:
        logger.exception("Stripe Checkout-Session fehlgeschlagen")
        raise HTTPException(
            status_code=502,
            detail="Die Zahlungsseite konnte gerade nicht geöffnet werden. Bitte versuche es in ein paar Minuten erneut.",
        )

    return {"url": session.url}


class ChangePlanRequest(BaseModel):
    email: EmailStr
    user_token: str = ""
    plan: str


PLAN_RANK = {"pro": 1, "elite": 2}


@router.post("/change-plan")
def change_plan(body: ChangePlanRequest, db: Session = Depends(get_db)):
    """Bestehendes Abo auf einen anderen Plan umstellen (statt ein zweites Abo anzulegen).

    Upgrade (Pro → Elite): gilt sofort, der anteilige Differenzbetrag wird sofort abgebucht.
        Schlägt die Zahlung fehl, bleibt alles beim Alten.
    Downgrade (Elite → Pro): wird vorgemerkt. Elite bleibt bis zum Ende des bezahlten Zeitraums,
        ab der nächsten Rechnung gilt Pro (kein Guthaben, keine Limit-Probleme).
    Plan = aktueller Plan bei vorgemerktem Downgrade: Downgrade wird abgebrochen.
    """
    if not verify_user_token(body.email, body.user_token):
        raise HTTPException(status_code=401, detail="Ungültige oder abgelaufene Sitzung. Bitte neu einloggen.")
    if body.plan not in PRICE_MAP:
        raise HTTPException(status_code=400, detail="Ungültiger Plan.")

    user = db.query(User).filter(User.email == body.email).first()
    if not user:
        raise HTTPException(status_code=404, detail="Benutzer nicht gefunden.")
    apply_pending_plan(user, db)
    # Wechsel zu Elite nur, um einen vorgemerkten Downgrade eines Elite-Nutzers abzubrechen
    if body.plan not in BOOKABLE_PLANS and body.plan != user.plan:
        raise HTTPException(status_code=400, detail=NOT_BOOKABLE_DETAIL)
    if user.plan not in PRICE_MAP or not user.stripe_subscription_id:
        raise HTTPException(status_code=400, detail="Kein aktives Abo gefunden. Bitte schließe zuerst ein Abo ab.")

    cancel_pending = user.plan == body.plan and bool(user.pending_plan)
    if user.plan == body.plan and not cancel_pending:
        raise HTTPException(status_code=400, detail=f"Du hast bereits den {body.plan.capitalize()}-Plan.")
    if body.plan == user.pending_plan:
        raise HTTPException(status_code=400, detail=f"Der Wechsel zu {body.plan.capitalize()} ist bereits vorgemerkt.")

    is_upgrade = PLAN_RANK[body.plan] > PLAN_RANK[user.plan]
    try:
        sub = stripe.Subscription.retrieve(user.stripe_subscription_id)
        item = sub["items"]["data"][0]
        if is_upgrade:
            proration = "always_invoice"  # Differenz sofort abrechnen
        else:
            proration = "none"  # Downgrade/Abbruch: bezahlter Zeitraum bleibt, neuer Preis ab nächster Rechnung
        stripe.Subscription.modify(
            user.stripe_subscription_id,
            items=[{"id": item["id"], "price": PRICE_MAP[body.plan]}],
            proration_behavior=proration,
            payment_behavior="error_if_incomplete",
            cancel_at_period_end=False,  # Wechsel hebt eine vorgemerkte Kündigung auf
        )
    except stripe.CardError:
        raise HTTPException(status_code=402, detail="Die Zahlung für das Upgrade ist fehlgeschlagen. Dein Plan bleibt unverändert.")
    except stripe.StripeError:
        raise HTTPException(status_code=500, detail="Planwechsel fehlgeschlagen. Bitte versuche es erneut.")

    if cancel_pending:
        user.pending_plan = None
        user.pending_plan_at = None
        db.commit()
        return {"plan": user.plan, "pending_plan": None, "pending_plan_at": None,
                "message": f"Der vorgemerkte Wechsel wurde abgebrochen. Du bleibst bei {user.plan.capitalize()}."}

    if is_upgrade:
        user.plan = body.plan
        user.pending_plan = None
        user.pending_plan_at = None
        db.commit()
        return {"plan": user.plan, "pending_plan": None, "pending_plan_at": None,
                "message": f"Dein Plan wurde auf {body.plan.capitalize()} umgestellt."}

    # Downgrade vormerken: Ende des bezahlten Zeitraums (neuere Stripe-API: am Abo-Item, ältere: am Abo)
    period_end = _get(item, "current_period_end") or _get(sub, "current_period_end")
    user.pending_plan = body.plan
    user.pending_plan_at = datetime.utcfromtimestamp(period_end) if period_end else datetime.utcnow()
    db.commit()
    date_str = user.pending_plan_at.strftime("%d.%m.%Y")
    return {"plan": user.plan, "pending_plan": user.pending_plan, "pending_plan_at": user.pending_plan_at.isoformat(),
            "message": f"Du behältst {user.plan.capitalize()} bis zum {date_str}. Danach gilt automatisch {body.plan.capitalize()}."}


def _get(obj, key):
    try:
        return obj[key]
    except (KeyError, TypeError):
        return None


@router.post("/webhook")
async def stripe_webhook(request: Request, db: Session = Depends(get_db)):
    payload = await request.body()
    sig_header = request.headers.get("stripe-signature")
    webhook_secret = os.getenv("STRIPE_WEBHOOK_SECRET")

    if not webhook_secret:
        raise HTTPException(status_code=500, detail="Webhook-Secret nicht konfiguriert.")
    if not sig_header:
        raise HTTPException(status_code=400, detail="Fehlende Webhook-Signatur.")
    try:
        event = stripe.Webhook.construct_event(payload, sig_header, webhook_secret)
    except (ValueError, stripe.SignatureVerificationError):
        raise HTTPException(status_code=400, detail="Ungültige Webhook-Signatur.")

    event_type = event["type"] if "type" in event else getattr(event, "type", None)

    if event_type == "checkout.session.completed":
        session_data = event["data"]["object"]
        raw_metadata = session_data["metadata"] if "metadata" in session_data else None
        metadata = stripe_obj_to_dict(raw_metadata)
        user_email = metadata.get("user_email")
        plan = metadata.get("plan")
        customer = session_data["customer"] if "customer" in session_data else None
        subscription = session_data["subscription"] if "subscription" in session_data else None

        if user_email and plan:
            user = db.query(User).filter(User.email == user_email).first()
            if user:
                user.plan = plan
                user.stripe_customer_id = customer
                user.stripe_subscription_id = subscription
                user.pending_plan = None
                user.pending_plan_at = None
                db.commit()

    elif event_type in ("customer.subscription.deleted", "customer.subscription.updated"):
        # Abo beendet (Kündigung zum Periodenende, Zahlung endgültig fehlgeschlagen) → zurück auf Free
        sub = event["data"]["object"]
        sub_id = sub["id"] if "id" in sub else None
        status = sub["status"] if "status" in sub else None
        if sub_id and (event_type == "customer.subscription.deleted" or status in ENDED_SUBSCRIPTION_STATUSES):
            user = db.query(User).filter(User.stripe_subscription_id == sub_id).first()
            if user and user.plan in PRICE_MAP:  # Beta-/Studio-Accounts nicht anfassen
                user.plan = "free"
                user.stripe_subscription_id = None
                user.pending_plan = None
                user.pending_plan_at = None
                db.commit()
        elif sub_id and status in ("active", "trialing"):
            # Plan mit dem tatsächlichen Stripe-Preis synchron halten (z.B. nach Planwechsel)
            try:
                price_id = sub["items"]["data"][0]["price"]["id"]
            except (KeyError, IndexError, TypeError):
                price_id = None
            plan_for_price = {v: k for k, v in PRICE_MAP.items()}.get(price_id)
            user = db.query(User).filter(User.stripe_subscription_id == sub_id).first()
            if user:
                apply_pending_plan(user, db)
            # Vorgemerkter Downgrade: Stripe-Preis ist schon der neue, der Plan wechselt aber erst zum Periodenende
            if user and plan_for_price and plan_for_price == user.pending_plan:
                pass
            elif user and plan_for_price and user.plan in PRICE_MAP and user.plan != plan_for_price:
                user.plan = plan_for_price
                user.pending_plan = None
                user.pending_plan_at = None
                db.commit()

    return {"status": "ok"}


@router.post("/verify-session")
def verify_session(session_id: str, db: Session = Depends(get_db)):
    """Fallback: Verify checkout session and update plan if paid."""
    try:
        checkout_session = stripe.checkout.Session.retrieve(session_id)
    except stripe.StripeError:
        raise HTTPException(status_code=400, detail="Ungültige Session.")

    payment_status = checkout_session["payment_status"] if "payment_status" in checkout_session else getattr(checkout_session, "payment_status", None)

    if payment_status != "paid":
        return {"status": "not_paid"}

    raw_metadata = checkout_session["metadata"] if "metadata" in checkout_session else None
    metadata = stripe_obj_to_dict(raw_metadata)
    user_email = metadata.get("user_email")
    plan = metadata.get("plan")

    if user_email and plan:
        user = db.query(User).filter(User.email == user_email).first()
        if user and user.plan != plan:
            user.plan = plan
            user.stripe_customer_id = checkout_session["customer"] if "customer" in checkout_session else None
            user.stripe_subscription_id = checkout_session["subscription"] if "subscription" in checkout_session else None
            db.commit()

    return {"status": "ok", "plan": plan}


class CancelRequest(BaseModel):
    email: EmailStr
    user_token: str = ""


@router.post("/cancel-subscription")
def cancel_subscription(body: CancelRequest, db: Session = Depends(get_db)):
    # Nur der eingeloggte Nutzer selbst darf sein Abo kündigen
    if not verify_user_token(body.email, body.user_token):
        raise HTTPException(status_code=401, detail="Ungültige oder abgelaufene Sitzung. Bitte neu einloggen.")
    user = db.query(User).filter(User.email == body.email).first()
    if not user:
        raise HTTPException(status_code=404, detail="Benutzer nicht gefunden.")
    if user.plan == "beta":
        raise HTTPException(status_code=403, detail="Beta-Accounts können nicht selbst gekündigt werden. Kontaktiere repvio.app@gmail.com")
    if not user.stripe_subscription_id:
        raise HTTPException(status_code=400, detail="Kein aktives Abo gefunden.")
    try:
        sub = stripe.Subscription.modify(
            user.stripe_subscription_id,
            cancel_at_period_end=True,
        )
    except stripe.StripeError:
        raise HTTPException(status_code=500, detail="Kündigung fehlgeschlagen. Bitte versuche es erneut oder schreib an repvio.app@gmail.com.")

    # Ein vorgemerkter Downgrade ist mit der Kündigung hinfällig
    user.pending_plan = None
    user.pending_plan_at = None
    db.commit()

    period_end = _get(sub, "cancel_at") or _get(sub, "current_period_end")
    if not period_end:
        try:
            period_end = _get(sub["items"]["data"][0], "current_period_end")
        except (KeyError, IndexError, TypeError):
            period_end = None
    end_date = datetime.utcfromtimestamp(period_end).strftime("%d.%m.%Y") if period_end else None

    try:
        send_cancellation_confirmation(user.email, user.plan, end_date)
    except Exception as e:
        print(f"[EMAIL ERROR] {e}")

    until = f" Du kannst {user.plan.capitalize()} noch bis zum {end_date} nutzen." if end_date else ""
    return {"message": f"Dein Abo ist gekündigt.{until} Eine Bestätigung haben wir dir per E-Mail geschickt.",
            "end_date": end_date}


class CancelFormRequest(BaseModel):
    email: EmailStr
    name: str = ""
    note: str = ""


_cancel_request_log: dict[str, list[float]] = {}


@router.post("/cancel-request")
def cancel_request(body: CancelFormRequest, request: Request, db: Session = Depends(get_db)):
    """Kündigung ohne Login (§ 312k BGB): Eingangsbestätigung an den Kunden, Benachrichtigung an Repvio.

    Wird bewusst NICHT automatisch ausgeführt — sonst könnte jeder fremde Abos per E-Mail-Adresse kündigen.
    """
    # Schutz vor Mail-Spam: max. 3 Anfragen pro Stunde und IP
    ip = request.headers.get("x-forwarded-for", request.client.host if request.client else "?").split(",")[0].strip()
    now = datetime.utcnow().timestamp()
    recent = [t for t in _cancel_request_log.get(ip, []) if now - t < 3600]
    if len(recent) >= 3:
        raise HTTPException(status_code=429, detail="Zu viele Anfragen. Bitte versuche es später erneut oder schreib an repvio.app@gmail.com.")
    _cancel_request_log[ip] = recent + [now]

    name = body.name.strip()[:100]
    note = body.note.strip()[:1000]
    user = db.query(User).filter(User.email == body.email).first()
    try:
        send_cancellation_request_receipt(body.email, name)
        send_cancellation_request_to_owner(body.email, name, note, bool(user), user.plan if user else None)
    except Exception as e:
        print(f"[EMAIL ERROR] {e}")
        raise HTTPException(status_code=500, detail="Die Kündigung konnte gerade nicht übermittelt werden. Bitte schreib an repvio.app@gmail.com.")
    return {"message": "Deine Kündigung ist eingegangen. Du erhältst eine Eingangsbestätigung per E-Mail."}


@router.get("/user-plan")
def get_user_plan(email: str, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == email).first()
    if not user:
        raise HTTPException(status_code=404, detail="Benutzer nicht gefunden.")
    apply_pending_plan(user, db)
    return {
        "plan": user.plan,
        "analyses_this_month": user.analyses_this_month,
        "pending_plan": user.pending_plan,
        "pending_plan_at": user.pending_plan_at.isoformat() if user.pending_plan_at else None,
    }
