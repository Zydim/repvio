import os

import stripe
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, EmailStr
from sqlalchemy.orm import Session

from models.database import User, get_db
from utils.auth import verify_user_token

router = APIRouter(prefix="/payment")

stripe.api_key = os.getenv("STRIPE_SECRET_KEY")

# Preis-IDs per Umgebungsvariable — beim Wechsel auf Stripe-Live nur die Variablen tauschen.
# Fallback = aktuelle Test-Preise.
PRICE_MAP = {
    "pro": os.getenv("STRIPE_PRICE_PRO", "price_1TGPZl1Mjn2g7FFmRt74Heg3"),
    "elite": os.getenv("STRIPE_PRICE_ELITE", "price_1TGPZx1Mjn2g7FFmAebOA3ek"),
}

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
    except stripe.StripeError as e:
        raise HTTPException(status_code=500, detail=str(e))

    return {"url": session.url}


class ChangePlanRequest(BaseModel):
    email: EmailStr
    user_token: str = ""
    plan: str


PLAN_RANK = {"pro": 1, "elite": 2}


@router.post("/change-plan")
def change_plan(body: ChangePlanRequest, db: Session = Depends(get_db)):
    """Bestehendes Abo auf einen anderen Plan umstellen (statt ein zweites Abo anzulegen).

    Upgrade: anteiliger Differenzbetrag wird sofort berechnet, schlägt die Zahlung fehl, bleibt alles beim Alten.
    Downgrade: sofort umgestellt, Guthaben wird mit der nächsten Rechnung verrechnet.
    """
    if not verify_user_token(body.email, body.user_token):
        raise HTTPException(status_code=401, detail="Ungültige oder abgelaufene Sitzung. Bitte neu einloggen.")
    if body.plan not in PRICE_MAP:
        raise HTTPException(status_code=400, detail="Ungültiger Plan.")

    user = db.query(User).filter(User.email == body.email).first()
    if not user:
        raise HTTPException(status_code=404, detail="Benutzer nicht gefunden.")
    if user.plan == body.plan:
        raise HTTPException(status_code=400, detail=f"Du hast bereits den {body.plan.capitalize()}-Plan.")
    if user.plan not in PRICE_MAP or not user.stripe_subscription_id:
        raise HTTPException(status_code=400, detail="Kein aktives Abo gefunden. Bitte schließe zuerst ein Abo ab.")

    is_upgrade = PLAN_RANK[body.plan] > PLAN_RANK[user.plan]
    try:
        sub = stripe.Subscription.retrieve(user.stripe_subscription_id)
        item_id = sub["items"]["data"][0]["id"]
        stripe.Subscription.modify(
            user.stripe_subscription_id,
            items=[{"id": item_id, "price": PRICE_MAP[body.plan]}],
            # Upgrade: Differenz sofort abrechnen; Downgrade: Gutschrift auf nächste Rechnung
            proration_behavior="always_invoice" if is_upgrade else "create_prorations",
            payment_behavior="error_if_incomplete",
            cancel_at_period_end=False,  # Wechsel hebt eine vorgemerkte Kündigung auf
        )
    except stripe.CardError:
        raise HTTPException(status_code=402, detail="Die Zahlung für das Upgrade ist fehlgeschlagen. Dein Plan bleibt unverändert.")
    except stripe.StripeError:
        raise HTTPException(status_code=500, detail="Planwechsel fehlgeschlagen. Bitte versuche es erneut.")

    user.plan = body.plan
    db.commit()
    return {"plan": body.plan, "message": f"Dein Plan wurde auf {body.plan.capitalize()} umgestellt."}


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
                db.commit()
        elif sub_id and status in ("active", "trialing"):
            # Plan mit dem tatsächlichen Stripe-Preis synchron halten (z.B. nach Planwechsel)
            try:
                price_id = sub["items"]["data"][0]["price"]["id"]
            except (KeyError, IndexError, TypeError):
                price_id = None
            plan_for_price = {v: k for k, v in PRICE_MAP.items()}.get(price_id)
            user = db.query(User).filter(User.stripe_subscription_id == sub_id).first()
            if user and plan_for_price and user.plan in PRICE_MAP and user.plan != plan_for_price:
                user.plan = plan_for_price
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
        stripe.Subscription.modify(
            user.stripe_subscription_id,
            cancel_at_period_end=True,
        )
        return {"message": "Abo wird zum Ende des Abrechnungszeitraums gekündigt."}
    except stripe.StripeError as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/user-plan")
def get_user_plan(email: str, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == email).first()
    if not user:
        raise HTTPException(status_code=404, detail="Benutzer nicht gefunden.")
    return {
        "plan": user.plan,
        "analyses_this_month": user.analyses_this_month,
    }
