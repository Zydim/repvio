import json
import logging
import uuid
from datetime import datetime
from pathlib import Path

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile
from sqlalchemy.orm import Session

from models.database import AnalysisSession, AnalysisFeedback, IpAnalysisTracker, User, PLAN_LIMITS, apply_pending_plan, get_db
from pydantic import BaseModel
from typing import Optional
from services.claude_service import analyze_exercise
from utils.auth import verify_user_token

logger = logging.getLogger(__name__)

IP_FREE_LIMIT = 10  # max free analyses per IP per month

router = APIRouter()

ALLOWED_EXTENSIONS = {".mp4", ".mov"}
MAX_FILE_SIZE = 100 * 1024 * 1024  # 100 MB
TMP_DIR = Path("/tmp/repvio")


def _check_and_increment_limit(user: User, db: Session):
    """Reset monthly counter if needed, then check and increment."""
    apply_pending_plan(user, db)  # vorgemerkter Downgrade greift ab Periodenende
    now = datetime.utcnow()
    # Reset counter if we're in a new month
    if (now.year, now.month) > (user.analyses_reset_at.year, user.analyses_reset_at.month):
        user.analyses_this_month = 0
        user.analyses_reset_at = now

    limit = PLAN_LIMITS.get(user.plan)
    if limit is not None and user.analyses_this_month >= limit:
        if user.plan == "beta":
            raise HTTPException(
                status_code=403,
                detail=f"Du hast dein Beta-Limit von {limit} Analysen erreicht.",
            )
        plan_label = "Free" if user.plan == "free" else user.plan.capitalize()
        raise HTTPException(
            status_code=403,
            detail=f"Monatliches Limit erreicht ({limit} Analysen im {plan_label}-Plan). Bitte upgraden.",
        )

    user.analyses_this_month += 1
    db.commit()


def _refund_analysis(user: Optional[User], ip: Optional[str], db: Session):
    """Gibt eine bereits gezählte Analyse zurück, wenn sie fehlgeschlagen ist."""
    try:
        if user and user.analyses_this_month > 0:
            user.analyses_this_month -= 1
        if ip:
            tracker = db.query(IpAnalysisTracker).filter(IpAnalysisTracker.ip_address == ip).first()
            if tracker and tracker.analyses_this_month > 0:
                tracker.analyses_this_month -= 1
        db.commit()
    except Exception:
        db.rollback()
        logger.exception("Analyse-Kontingent konnte nicht zurückgebucht werden")


def _check_ip_limit(ip: str, db: Session):
    now = datetime.utcnow()
    tracker = db.query(IpAnalysisTracker).filter(IpAnalysisTracker.ip_address == ip).first()
    if not tracker:
        tracker = IpAnalysisTracker(ip_address=ip, analyses_this_month=0, reset_at=now)
        db.add(tracker)
    elif (now.year, now.month) > (tracker.reset_at.year, tracker.reset_at.month):
        tracker.analyses_this_month = 0
        tracker.reset_at = now
    if tracker.analyses_this_month >= IP_FREE_LIMIT:
        raise HTTPException(status_code=429, detail="Zu viele Analysen von dieser IP-Adresse. Bitte registriere dich für mehr.")
    tracker.analyses_this_month += 1
    db.commit()


@router.post("/analyze")
async def analyze_video(
    request: Request,
    video: UploadFile = File(...),
    exercise_type: str = Form(...),
    user_email: str = Form(default="anonymous@repvio.app"),
    user_token: str = Form(default=""),
    muscle_focus: str = Form(default=""),
    db: Session = Depends(get_db),
):
    if not verify_user_token(user_email, user_token):
        raise HTTPException(status_code=401, detail="Ungültige oder abgelaufene Sitzung.")

    # Validate file extension
    suffix = Path(video.filename or "").suffix.lower()
    if suffix not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail=f"Ungültiges Dateiformat. Erlaubt: {', '.join(ALLOWED_EXTENSIONS)}",
        )

    # Read file and check size
    contents = await video.read()
    if len(contents) > MAX_FILE_SIZE:
        raise HTTPException(status_code=400, detail="Datei zu groß. Maximum: 100 MB")

    # Check plan limit
    user = db.query(User).filter(User.email == user_email).first()
    client_ip = None
    if user:
        _check_and_increment_limit(user, db)
        # IP-limit only for free users
        if user.plan == "free":
            client_ip = request.headers.get("x-forwarded-for", request.client.host).split(",")[0].strip()
            try:
                _check_ip_limit(client_ip, db)
            except HTTPException:
                _refund_analysis(user, None, db)
                raise

    # Save temporarily – eigener Dateiname, nie der vom Client gesendete
    TMP_DIR.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
    safe_filename = f"{timestamp}_{uuid.uuid4().hex[:12]}{suffix}"
    tmp_path = TMP_DIR / safe_filename

    try:
        with open(tmp_path, "wb") as f:
            f.write(contents)

        # Analyze with Claude – schlägt die Analyse fehl, zählt sie nicht gegen das Limit
        try:
            feedback = await analyze_exercise(str(tmp_path), exercise_type, muscle_focus or None)
        except ValueError as e:
            _refund_analysis(user, client_ip, db)
            raise HTTPException(status_code=400, detail=str(e))
        except Exception:
            logger.exception("Analyse fehlgeschlagen")
            _refund_analysis(user, client_ip, db)
            raise HTTPException(
                status_code=500,
                detail="Die Analyse ist fehlgeschlagen. Sie wurde nicht auf dein Kontingent angerechnet – bitte versuche es erneut.",
            )

        score = float(feedback.get("score", 0))

        # Save to DB
        session = AnalysisSession(
            user_email=user_email,
            exercise_type=exercise_type,
            video_filename=safe_filename,
            feedback_json=json.dumps(feedback, ensure_ascii=False),
            score=score,
        )
        db.add(session)
        db.commit()
        db.refresh(session)

        return {
            "session_id": session.id,
            "feedback": feedback,
            "score": score,
            "exercise_type": exercise_type,
            "created_at": session.created_at.isoformat(),
        }

    finally:
        if tmp_path.exists():
            tmp_path.unlink()


SCORE_RATINGS = {"zu_streng", "passt", "zu_grosszuegig"}


class AnalysisFeedbackRequest(BaseModel):
    email: str
    user_token: str
    session_id: int
    helpful: bool
    score_rating: Optional[str] = None  # "zu_streng" | "passt" | "zu_grosszuegig"


@router.post("/feedback")
def submit_analysis_feedback(body: AnalysisFeedbackRequest, db: Session = Depends(get_db)):
    if not verify_user_token(body.email, body.user_token):
        raise HTTPException(status_code=401, detail="Ungültige oder abgelaufene Sitzung.")
    if body.score_rating is not None and body.score_rating not in SCORE_RATINGS:
        raise HTTPException(status_code=400, detail="Ungültige Bewertung.")

    # Nur eigene Analysen bewerten; Übung und Score kommen aus der DB, nicht vom Client
    session = (
        db.query(AnalysisSession)
        .filter(AnalysisSession.id == body.session_id, AnalysisSession.user_email == body.email)
        .first()
    )
    if not session:
        raise HTTPException(status_code=404, detail="Analyse nicht gefunden.")

    # Eine Bewertung pro Analyse – erneutes Bewerten überschreibt
    feedback = db.query(AnalysisFeedback).filter(AnalysisFeedback.session_id == session.id).first()
    if not feedback:
        feedback = AnalysisFeedback(session_id=session.id)
        db.add(feedback)
    feedback.exercise_type = session.exercise_type
    feedback.score = session.score
    feedback.helpful = body.helpful
    feedback.score_rating = body.score_rating
    db.commit()
    return {"message": "Feedback gespeichert."}
