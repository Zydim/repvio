import html
import os
import resend
from dotenv import load_dotenv

load_dotenv(override=True)

resend.api_key = os.getenv("RESEND_API_KEY", "")

# Erste Adresse aus CORS_ORIGIN = Hauptadresse für Links (E-Mails, Stripe-Rücksprung)
FRONTEND_URL = os.getenv("CORS_ORIGIN", "http://localhost:3000").split(",")[0].strip()
# Absender: nach Domain-Verifizierung in Resend z.B. "Repvio <noreply@repvio.app>" setzen.
# resend.dev-Test-Absender liefert nur an die eigene Resend-Konto-Adresse aus!
EMAIL_FROM = os.getenv("EMAIL_FROM", "Repvio <onboarding@resend.dev>")


def send_verification_email(to_email: str, token: str):
    verify_link = f"{FRONTEND_URL}/verify-email?token={token}"

    resend.Emails.send({
        "from": EMAIL_FROM,
        "to": [to_email],
        "subject": "Bestätige deine E-Mail – Repvio",
        "html": f"""
        <div style="font-family: -apple-system, sans-serif; max-width: 480px; margin: 0 auto; padding: 40px 20px;">
            <h1 style="font-size: 24px; font-weight: 700; margin-bottom: 8px;">Willkommen bei Repvio!</h1>
            <p style="color: #71717a; font-size: 14px; margin-bottom: 24px;">
                Klicke auf den Button um deine E-Mail-Adresse zu bestätigen.
            </p>
            <a href="{verify_link}"
               style="display: inline-block; background: #fff; color: #09090b; padding: 12px 32px;
                      border-radius: 12px; text-decoration: none; font-weight: 600; font-size: 14px;">
                E-Mail bestätigen
            </a>
            <p style="color: #52525b; font-size: 12px; margin-top: 32px;">
                Oder kopiere diesen Link: {verify_link}
            </p>
        </div>
        """,
    })


def send_password_reset_email(to_email: str, token: str):
    reset_link = f"{FRONTEND_URL}/reset-password?token={token}"

    resend.Emails.send({
        "from": EMAIL_FROM,
        "to": [to_email],
        "subject": "Passwort zurücksetzen – Repvio",
        "html": f"""
        <div style="font-family: -apple-system, sans-serif; max-width: 480px; margin: 0 auto; padding: 40px 20px;">
            <h1 style="font-size: 24px; font-weight: 700; margin-bottom: 8px;">Passwort zurücksetzen</h1>
            <p style="color: #71717a; font-size: 14px; margin-bottom: 24px;">
                Klicke auf den Button um ein neues Passwort zu setzen. Der Link ist 1 Stunde gültig.
            </p>
            <a href="{reset_link}"
               style="display: inline-block; background: #fff; color: #09090b; padding: 12px 32px;
                      border-radius: 12px; text-decoration: none; font-weight: 600; font-size: 14px;">
                Neues Passwort setzen
            </a>
            <p style="color: #52525b; font-size: 12px; margin-top: 32px;">
                Oder kopiere diesen Link: {reset_link}
            </p>
            <p style="color: #52525b; font-size: 12px; margin-top: 16px;">
                Falls du kein neues Passwort angefordert hast, ignoriere diese E-Mail.
            </p>
        </div>
        """,
    })


SUPPORT_EMAIL = os.getenv("SUPPORT_EMAIL", "repvio.app@gmail.com")


def _wrap(title: str, body_html: str) -> str:
    return f"""
        <div style="font-family: -apple-system, sans-serif; max-width: 480px; margin: 0 auto; padding: 40px 20px;">
            <h1 style="font-size: 22px; font-weight: 700; margin-bottom: 12px;">{title}</h1>
            <div style="color: #3f3f46; font-size: 14px; line-height: 1.6;">{body_html}</div>
            <p style="color: #71717a; font-size: 12px; margin-top: 32px;">
                Fragen? Antworte einfach auf diese E-Mail oder schreib an {SUPPORT_EMAIL}.
            </p>
        </div>
    """


def send_cancellation_confirmation(to_email: str, plan: str, end_date: str | None):
    """Bestätigung einer sofort wirksamen Kündigung (eingeloggter Nutzer)."""
    until = f" Du kannst Repvio {plan.capitalize()} noch bis zum <strong>{end_date}</strong> nutzen." if end_date else ""
    resend.Emails.send({
        "from": EMAIL_FROM,
        "to": [to_email],
        "reply_to": SUPPORT_EMAIL,
        "subject": "Deine Kündigung ist eingegangen – Repvio",
        "html": _wrap(
            "Kündigung bestätigt",
            f"<p>Wir haben deine Kündigung für dein {plan.capitalize()}-Abo erhalten und verarbeitet.{until}</p>"
            "<p>Danach wird dein Abo nicht verlängert und es fallen keine weiteren Kosten an.</p>",
        ),
    })


def send_cancellation_request_receipt(to_email: str, name: str):
    """Eingangsbestätigung für eine Kündigung über das öffentliche Formular (nicht eingeloggt)."""
    greeting = f"Hallo {html.escape(name)}," if name else "Hallo,"
    resend.Emails.send({
        "from": EMAIL_FROM,
        "to": [to_email],
        "reply_to": SUPPORT_EMAIL,
        "subject": "Eingangsbestätigung deiner Kündigung – Repvio",
        "html": _wrap(
            "Kündigung eingegangen",
            f"<p>{greeting}</p><p>wir haben deine Kündigung für das Repvio-Abo zu dieser E-Mail-Adresse erhalten. "
            "Wir bearbeiten sie umgehend und schicken dir eine Bestätigung mit dem Datum, zu dem das Abo endet.</p>",
        ),
    })


def send_cancellation_request_to_owner(email: str, name: str, note: str, user_found: bool, plan: str | None):
    """Benachrichtigung an Repvio: Kündigung über das öffentliche Formular eingegangen."""
    resend.Emails.send({
        "from": EMAIL_FROM,
        "to": [SUPPORT_EMAIL],
        "reply_to": email,
        "subject": f"Kündigung über Formular: {email}",
        "html": _wrap(
            "Neue Kündigung (Formular)",
            f"<p><strong>E-Mail:</strong> {html.escape(email)}<br><strong>Name:</strong> {html.escape(name) or '-'}<br>"
            f"<strong>Konto gefunden:</strong> {'ja' if user_found else 'nein'}<br>"
            f"<strong>Aktueller Plan:</strong> {plan or '-'}<br><strong>Nachricht:</strong> {html.escape(note) or '-'}</p>"
            "<p>Bitte im Stripe-Dashboard kündigen und dem Kunden das Enddatum bestätigen.</p>",
        ),
    })
