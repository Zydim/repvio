import logging
import os

from dotenv import load_dotenv
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from models.database import create_tables
from routers.analysis import router as analysis_router
from routers.auth import router as auth_router
from routers.history import router as history_router
from routers.payment import router as payment_router

load_dotenv(override=True)
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")

app = FastAPI(title="Repvio API", version="1.0.0")

# CORS
# Mehrere Adressen kommagetrennt möglich, z.B. "https://repvio.app,https://repvio.vercel.app"
cors_origins = [o.strip() for o in os.getenv("CORS_ORIGIN", "http://localhost:3000").split(",") if o.strip()]
app.add_middleware(
    CORSMiddleware,
    allow_origins=cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Routers
app.include_router(auth_router)
app.include_router(analysis_router)
app.include_router(history_router)
app.include_router(payment_router)


@app.on_event("startup")
def on_startup():
    create_tables()


@app.get("/")
def health_check():
    return {"status": "ok", "app": "Repvio API"}
