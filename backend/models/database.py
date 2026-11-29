from sqlalchemy import create_engine, event, Column, Integer, String, Float, DateTime, Text, Boolean
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker
from datetime import datetime
import os
from dotenv import load_dotenv

load_dotenv(override=True)

DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./repvio.db")

if DATABASE_URL.startswith("sqlite"):
    engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False})

    # WAL mode: erlaubt gleichzeitige Reads + Writes ohne Lock-Konflikte
    @event.listens_for(engine, "connect")
    def set_sqlite_pragma(dbapi_connection, connection_record):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA journal_mode=WAL")
        cursor.execute("PRAGMA busy_timeout=5000")  # 5s warten statt sofort fehler
        cursor.close()
else:
    engine = create_engine(DATABASE_URL)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()

PLAN_LIMITS = {
    "free": 3,
    "beta": 10,
    "pro": 30,
    "elite": 100,
}


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    email = Column(String, unique=True, index=True, nullable=False)
    hashed_password = Column(String, nullable=False)
    plan = Column(String, default="free", nullable=False)
    stripe_customer_id = Column(String, nullable=True)
    stripe_subscription_id = Column(String, nullable=True)
    email_verified = Column(Integer, default=0, nullable=False)
    verification_token = Column(String, nullable=True)
    analyses_this_month = Column(Integer, default=0, nullable=False)
    analyses_reset_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)
    failed_login_attempts = Column(Integer, default=0, nullable=False)
    locked_until = Column(DateTime, nullable=True)
    # Vorgemerkter Downgrade: greift erst zum Ende des bezahlten Zeitraums
    pending_plan = Column(String, nullable=True)
    pending_plan_at = Column(DateTime, nullable=True)
    approved = Column(Integer, default=0, nullable=False)  # Beta: 1 = von Hand freigeschaltet


def apply_pending_plan(user: "User", db) -> None:
    """Vorgemerkten Planwechsel anwenden, sobald der bezahlte Zeitraum vorbei ist."""
    if user.pending_plan and user.pending_plan_at and datetime.utcnow() >= user.pending_plan_at:
        user.plan = user.pending_plan
        user.pending_plan = None
        user.pending_plan_at = None
        # Neuer Abrechnungszeitraum beginnt → Analyse-Zähler zurücksetzen
        user.analyses_this_month = 0
        user.analyses_reset_at = datetime.utcnow()
        db.commit()


class PasswordReset(Base):
    __tablename__ = "password_resets"

    id = Column(Integer, primary_key=True, index=True)
    email = Column(String, index=True, nullable=False)
    token = Column(String, unique=True, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)
    used = Column(Integer, default=0)


class AnalysisSession(Base):
    __tablename__ = "analysis_sessions"

    id = Column(Integer, primary_key=True, index=True)
    user_email = Column(String, index=True, nullable=False)
    exercise_type = Column(String, nullable=False)
    video_filename = Column(String, nullable=True)
    feedback_json = Column(Text, nullable=False)
    score = Column(Float, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)


class AnalysisFeedback(Base):
    __tablename__ = "analysis_feedback"

    id = Column(Integer, primary_key=True, index=True)
    session_id = Column(Integer, index=True, nullable=False)
    exercise_type = Column(String, nullable=False)
    score = Column(Float, nullable=False)
    helpful = Column(Boolean, nullable=False)          # True = 👍, False = 👎
    score_rating = Column(String, nullable=True)       # "zu_streng" | "passt" | "zu_grosszuegig"
    created_at = Column(DateTime, default=datetime.utcnow)


class BetaFeedback(Base):
    __tablename__ = "beta_feedback"

    id = Column(Integer, primary_key=True, index=True)
    user_email = Column(String, index=True, nullable=False)
    message = Column(Text, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)


class IpAnalysisTracker(Base):
    __tablename__ = "ip_analysis_tracker"

    id = Column(Integer, primary_key=True, index=True)
    ip_address = Column(String, index=True, nullable=False)
    analyses_this_month = Column(Integer, default=0, nullable=False)
    reset_at = Column(DateTime, default=datetime.utcnow, nullable=False)


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def create_tables():
    Base.metadata.create_all(bind=engine)
    _add_missing_columns()


def _add_missing_columns():
    """create_all legt nur neue Tabellen an — neue Spalten in bestehenden Tabellen hier nachziehen."""
    from sqlalchemy import inspect, text

    wanted = {
        # approved: bestehende Nutzer bekommen DEFAULT 1 (bleiben freigeschaltet), neue setzt das ORM auf 0
        "users": {"pending_plan": "VARCHAR", "pending_plan_at": "TIMESTAMP", "approved": "INTEGER NOT NULL DEFAULT 1"},
    }
    insp = inspect(engine)
    with engine.begin() as conn:
        for table, cols in wanted.items():
            existing = {c["name"] for c in insp.get_columns(table)}
            for name, sql_type in cols.items():
                if name not in existing:
                    conn.execute(text(f"ALTER TABLE {table} ADD COLUMN {name} {sql_type}"))
