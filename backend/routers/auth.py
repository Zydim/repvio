import bcrypt
import secrets
import os
from datetime import datetime, timedelta
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, EmailStr
from typing import Optional
from sqlalchemy.orm import Session

from models.database import User, PasswordReset, BetaFeedback, get_db
import stripe

from services.email_service import (
    FRONTEND_URL,
    send_access_granted,
    send_approval_request_to_owner,
    send_password_reset_email,
    send_verification_email,
)
from utils.auth import approval_signature, verify_approval_signature, verify_user_token
from urllib.parse import urlencode

DISPOSABLE_DOMAINS = {
    "mailinator.com", "tempmail.com", "guerrillamail.com", "10minutemail.com",
    "throwaway.email", "yopmail.com", "sharklasers.com", "guerrillamailblock.com",
    "grr.la", "guerrillamail.info", "spam4.me", "trashmail.com", "trashmail.me",
    "trashmail.net", "dispostable.com", "maildrop.cc", "spamgourmet.com",
    "tempr.email", "discard.email", "mailnull.com", "spamhereplease.com",
    "spamex.com", "mailnesia.com", "spamfree24.org", "tempinbox.com",
    "fakeinbox.com", "mailforspam.com", "spamhole.com", "spamify.com",
    "mt2015.com", "spamthisplease.com", "getairmail.com", "filzmail.com",
    "throwam.com", "spamgob.com", "wegwerfmail.de", "muellmail.com",
    "trash-mail.at", "tempail.com", "emailondeck.com", "owlpic.com",
}

router = APIRouter(prefix="/auth")


class RegisterRequest(BaseModel):
    email: EmailStr
    password: str


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


REGISTRATION_OPEN = os.getenv("REGISTRATION_OPEN", "false").lower() == "true"
# Geschlossene Beta: neue Konten müssen von Hand freigeschaltet werden (Mail an SUPPORT_EMAIL).
# BETA_APPROVAL=false → neue Konten sind sofort aktiv.
BETA_APPROVAL = os.getenv("BETA_APPROVAL", "true").lower() == "true"
NOT_APPROVED_DETAIL = "Dein Zugang wird noch geprüft. Du bekommst eine E-Mail, sobald du freigeschaltet bist."


def _request_approval(user: User, provider: str):
    """Schickt dir die Freischalt-Mail für ein neues, noch nicht freigeschaltetes Konto."""
    link = f"{FRONTEND_URL}/freischalten?" + urlencode({"email": user.email, "sig": approval_signature(user.email)})
    try:
        send_approval_request_to_owner(user.email, link, provider)
    except Exception as e:
        print(f"[EMAIL ERROR] {e}")


@router.post("/register")
def register(body: RegisterRequest, db: Session = Depends(get_db)):
    if not REGISTRATION_OPEN:
        raise HTTPException(
            status_code=403,
            detail="Die Registrierung ist derzeit geschlossen. Repvio befindet sich in der Beta-Phase.",
        )
    if len(body.password) < 6:
        raise HTTPException(status_code=400, detail="Passwort muss mindestens 6 Zeichen haben.")
    domain = body.email.split("@")[-1].lower()
    if domain in DISPOSABLE_DOMAINS:
        raise HTTPException(status_code=400, detail="Wegwerf-E-Mail-Adressen sind nicht erlaubt.")
    if db.query(User).filter(User.email == body.email).first():
        raise HTTPException(status_code=400, detail="E-Mail bereits registriert.")
    hashed = bcrypt.hashpw(body.password.encode(), bcrypt.gensalt()).decode()
    token = secrets.token_urlsafe(32)
    user = User(email=body.email, hashed_password=hashed, verification_token=token, approved=0 if BETA_APPROVAL else 1)
    db.add(user)
    db.commit()
    if not user.approved:
        _request_approval(user, "E-Mail & Passwort")

    try:
        send_verification_email(body.email, token)
    except Exception as e:
        print(f"[EMAIL ERROR] {e}")

    return {"email": user.email, "message": "Bitte bestätige deine E-Mail-Adresse."}


MAX_LOGIN_ATTEMPTS = 5
LOCKOUT_MINUTES = 15


@router.post("/login")
def login(body: LoginRequest, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == body.email).first()
    if not user:
        raise HTTPException(status_code=401, detail="E-Mail oder Passwort falsch.")

    # Check lockout
    if user.locked_until and datetime.utcnow() < user.locked_until:
        remaining = int((user.locked_until - datetime.utcnow()).total_seconds() / 60) + 1
        raise HTTPException(status_code=429, detail=f"Konto gesperrt. Versuche es in {remaining} Minuten erneut.")

    # Reset lockout if expired
    if user.locked_until and datetime.utcnow() >= user.locked_until:
        user.failed_login_attempts = 0
        user.locked_until = None

    if not bcrypt.checkpw(body.password.encode(), user.hashed_password.encode()):
        user.failed_login_attempts = (user.failed_login_attempts or 0) + 1
        if user.failed_login_attempts >= MAX_LOGIN_ATTEMPTS:
            user.locked_until = datetime.utcnow() + timedelta(minutes=LOCKOUT_MINUTES)
            db.commit()
            raise HTTPException(status_code=429, detail=f"Zu viele Versuche. Konto für {LOCKOUT_MINUTES} Minuten gesperrt.")
        db.commit()
        remaining = MAX_LOGIN_ATTEMPTS - user.failed_login_attempts
        raise HTTPException(status_code=401, detail=f"E-Mail oder Passwort falsch. Noch {remaining} Versuche.")

    if not user.email_verified and REGISTRATION_OPEN:
        raise HTTPException(status_code=403, detail="Bitte bestätige zuerst deine E-Mail-Adresse.")

    if not user.approved:
        raise HTTPException(status_code=403, detail=NOT_APPROVED_DETAIL)

    # Reset on successful login
    user.failed_login_attempts = 0
    user.locked_until = None
    db.commit()
    return {"email": user.email}


class VerifyEmailRequest(BaseModel):
    token: str


@router.post("/verify-email")
def verify_email(body: VerifyEmailRequest, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.verification_token == body.token).first()
    if not user:
        raise HTTPException(status_code=400, detail="Ungültiger Verifizierungs-Token.")
    user.email_verified = 1
    user.verification_token = None
    db.commit()
    return {"message": "E-Mail erfolgreich bestätigt!", "email": user.email}


class ResendVerificationRequest(BaseModel):
    email: EmailStr


@router.post("/resend-verification")
def resend_verification(body: ResendVerificationRequest, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == body.email).first()
    if not user or user.email_verified:
        return {"message": "Falls die E-Mail existiert, wurde ein neuer Link gesendet."}
    token = secrets.token_urlsafe(32)
    user.verification_token = token
    db.commit()
    try:
        send_verification_email(body.email, token)
    except Exception as e:
        print(f"[EMAIL ERROR] {e}")
    return {"message": "Falls die E-Mail existiert, wurde ein neuer Link gesendet."}


class SocialLoginRequest(BaseModel):
    email: EmailStr
    name: str = ""
    provider: str = "google"
    user_token: str = ""


@router.post("/social-login")
def social_login(body: SocialLoginRequest, db: Session = Depends(get_db)):
    # Nur der NextAuth-Server (kennt BACKEND_SECRET) darf hier Konten anlegen
    if not verify_user_token(body.email, body.user_token):
        raise HTTPException(status_code=401, detail="Ungültige Anfrage.")
    user = db.query(User).filter(User.email == body.email).first()
    if not user:
        # Konto mit Zufallspasswort anlegen (Anmeldung läuft über Google)
        random_pw = secrets.token_urlsafe(32)
        hashed = bcrypt.hashpw(random_pw.encode(), bcrypt.gensalt()).decode()
        user = User(email=body.email, hashed_password=hashed, approved=0 if BETA_APPROVAL else 1)
        db.add(user)
        db.commit()
    if not user.approved:
        # bei jedem Versuch erneut melden – falls die erste Mail nicht ankam
        _request_approval(user, body.provider.capitalize())
    return {"email": user.email, "plan": user.plan, "approved": bool(user.approved)}


class ApproveRequest(BaseModel):
    email: EmailStr
    sig: str


@router.post("/approve")
def approve_user(body: ApproveRequest, db: Session = Depends(get_db)):
    """Freischalt-Link aus der Admin-Mail. Die Signatur ist die Berechtigung."""
    if not verify_approval_signature(body.email, body.sig):
        raise HTTPException(status_code=403, detail="Der Freischalt-Link ist ungültig.")
    user = db.query(User).filter(User.email == body.email).first()
    if not user:
        raise HTTPException(status_code=404, detail="Dieses Konto gibt es nicht mehr.")
    if user.approved:
        return {"message": f"{user.email} ist bereits freigeschaltet.", "already": True}
    user.approved = 1
    if user.plan == "free":
        user.plan = "beta"  # Beta-Tester: 10 Analysen/Monat statt 3 – bezahlte Pläne bleiben unangetastet
    db.commit()
    try:
        send_access_granted(user.email)
    except Exception as e:
        print(f"[EMAIL ERROR] {e}")
    return {"message": f"{user.email} ist jetzt freigeschaltet und hat eine E-Mail bekommen.", "already": False}


class ForgotPasswordRequest(BaseModel):
    email: EmailStr


class ResetPasswordRequest(BaseModel):
    token: str
    password: str


@router.post("/forgot-password")
def forgot_password(body: ForgotPasswordRequest, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == body.email).first()
    if not user:
        # Don't reveal if email exists
        return {"message": "Falls die E-Mail existiert, wurde ein Reset-Link gesendet."}

    token = secrets.token_urlsafe(32)
    reset = PasswordReset(email=body.email, token=token)
    db.add(reset)
    db.commit()

    try:
        send_password_reset_email(body.email, token)
    except Exception as e:
        print(f"[EMAIL ERROR] {e}")

    return {"message": "Falls die E-Mail existiert, wurde ein Reset-Link gesendet."}


class DeleteAccountRequest(BaseModel):
    email: EmailStr
    user_token: str = ""


@router.post("/delete-account")
def delete_account(body: DeleteAccountRequest, db: Session = Depends(get_db)):
    """Konto löschen — funktioniert für E-Mail- und Google-Nutzer (Nachweis über die eingeloggte Sitzung)."""
    if not verify_user_token(body.email, body.user_token):
        raise HTTPException(status_code=401, detail="Ungültige oder abgelaufene Sitzung. Bitte neu einloggen.")
    user = db.query(User).filter(User.email == body.email).first()
    if not user:
        raise HTTPException(status_code=404, detail="Benutzer nicht gefunden.")
    if user.email.lower().endswith("@repvio.app"):
        # geteilte Team-/Testkonten – echte Beta-Tester dürfen ihr Konto selbst löschen (DSGVO)
        raise HTTPException(status_code=403, detail="Dieses Testkonto kann nicht selbst gelöscht werden. Kontaktiere repvio.app@gmail.com")

    # Laufendes Abo sofort beenden, damit nach dem Löschen nicht weiter abgebucht wird
    if user.stripe_subscription_id:
        try:
            stripe.Subscription.cancel(user.stripe_subscription_id)
        except stripe.InvalidRequestError:
            pass  # Abo existiert bereits nicht mehr
        except stripe.StripeError:
            raise HTTPException(
                status_code=500,
                detail="Dein Abo konnte nicht beendet werden, deshalb wurde das Konto nicht gelöscht. Bitte versuche es erneut.",
            )

    from models.database import AnalysisFeedback, AnalysisSession
    session_ids = [s.id for s in db.query(AnalysisSession.id).filter(AnalysisSession.user_email == body.email)]
    if session_ids:
        db.query(AnalysisFeedback).filter(AnalysisFeedback.session_id.in_(session_ids)).delete(synchronize_session=False)
    db.query(AnalysisSession).filter(AnalysisSession.user_email == body.email).delete()
    db.query(PasswordReset).filter(PasswordReset.email == body.email).delete()
    db.query(BetaFeedback).filter(BetaFeedback.user_email == body.email).delete()
    db.delete(user)
    db.commit()
    return {"message": "Konto wurde erfolgreich gelöscht."}


@router.post("/reset-password")
def reset_password(body: ResetPasswordRequest, db: Session = Depends(get_db)):
    if len(body.password) < 6:
        raise HTTPException(status_code=400, detail="Passwort muss mindestens 6 Zeichen haben.")

    reset = db.query(PasswordReset).filter(
        PasswordReset.token == body.token,
        PasswordReset.used == 0
    ).first()

    if not reset:
        raise HTTPException(status_code=400, detail="Ungültiger oder abgelaufener Token.")

    # Check if token is older than 1 hour
    if datetime.utcnow() - reset.created_at > timedelta(hours=1):
        raise HTTPException(status_code=400, detail="Token abgelaufen. Bitte erneut anfordern.")

    user = db.query(User).filter(User.email == reset.email).first()
    if not user:
        raise HTTPException(status_code=400, detail="Benutzer nicht gefunden.")

    hashed = bcrypt.hashpw(body.password.encode(), bcrypt.gensalt()).decode()
    user.hashed_password = hashed
    reset.used = 1
    db.commit()

    return {"message": "Passwort wurde erfolgreich zurückgesetzt."}


class BetaFeedbackRequest(BaseModel):
    email: Optional[EmailStr] = None
    message: str


@router.post("/beta-feedback")
def submit_beta_feedback(body: BetaFeedbackRequest, db: Session = Depends(get_db)):
    if not body.message.strip():
        raise HTTPException(status_code=400, detail="Feedback darf nicht leer sein.")
    if len(body.message) > 2000:
        raise HTTPException(status_code=400, detail="Feedback zu lang (max. 2000 Zeichen).")

    if body.email:
        user = db.query(User).filter(User.email == body.email).first()
        if not user:
            raise HTTPException(status_code=404, detail="Benutzer nicht gefunden.")
        stored_email = body.email
    else:
        stored_email = "anonym"

    feedback = BetaFeedback(user_email=stored_email, message=body.message.strip())
    db.add(feedback)
    db.commit()
    return {"message": "Danke für dein Feedback!"}
