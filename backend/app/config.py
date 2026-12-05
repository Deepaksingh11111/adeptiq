import os
from datetime import timedelta
from dotenv import load_dotenv

load_dotenv()
BASE = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))


def _db_url():
    url = os.getenv("DATABASE_URL")
    if not url:
        return f"sqlite:///{os.path.join(BASE, 'adeptiq.db')}"
    # Render/Heroku style URLs -> the psycopg3 driver SQLAlchemy expects
    if url.startswith("postgres://"):
        url = "postgresql+psycopg://" + url[len("postgres://"):]
    elif url.startswith("postgresql://"):
        url = "postgresql+psycopg://" + url[len("postgresql://"):]
    return url


if os.getenv("APP_ENV") == "production":
    for _k in ("SECRET_KEY", "JWT_SECRET_KEY"):
        if not os.getenv(_k) or "change-me" in os.getenv(_k, ""):
            raise RuntimeError(f"{_k} must be set to a long random value when APP_ENV=production")


class Config:
    SECRET_KEY = os.getenv("SECRET_KEY", "dev-secret")
    JWT_SECRET_KEY = os.getenv("JWT_SECRET_KEY", "dev-jwt-secret-change-me-32-bytes-min!")
    JWT_ACCESS_TOKEN_EXPIRES = timedelta(hours=8)
    SQLALCHEMY_DATABASE_URI = _db_url()
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    FRONTEND_ORIGIN = os.getenv("FRONTEND_ORIGIN", "http://localhost:5173")
    GROQ_API_KEY = os.getenv("GROQ_API_KEY")
    GROQ_MODEL = os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile")
    LLM_TIMEOUT = int(os.getenv("LLM_TIMEOUT", "60"))
    MAX_CONTENT_LENGTH = 10 * 1024 * 1024
