"""Settings, read from the environment (and .env)."""

import os
from datetime import timedelta
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent
load_dotenv(ROOT / ".env")


def load_config() -> dict:
    env = os.environ.get
    max_file = int(env("MAX_FILE_MB", "25")) * 1024 * 1024
    secure = env("COOKIE_SECURE", "0") == "1"
    return {
        "SECRET_KEY": env("SECRET_KEY", ""),
        "MONGO_URI": env("MONGO_URI", "mongodb://127.0.0.1:27017"),
        "MONGO_DB": env("MONGO_DB", "vaultx_share"),
        "OUTBOX_FILE": ROOT / "instance" / "outbox.log",
        "TRUST_PROXY": env("TRUST_PROXY", "0") == "1",
        "APP_BASE_URL": env("APP_BASE_URL", "http://127.0.0.1:5000").rstrip("/"),
        "MAX_FILE_BYTES": max_file,  # before encryption
        "QUOTA_BYTES": int(env("QUOTA_MB", "200")) * 1024 * 1024,
        # Leave room for the multipart envelope around the largest allowed file.
        "MAX_CONTENT_LENGTH": max_file + 1024 * 1024,
        "SESSION_COOKIE_NAME": "vaultx_session",
        "SESSION_COOKIE_HTTPONLY": True,
        "SESSION_COOKIE_SAMESITE": "Lax",
        "SESSION_COOKIE_SECURE": secure,
        "PERMANENT_SESSION_LIFETIME": timedelta(minutes=30),
        # Only real activity extends a session; the live status poll must not.
        "SESSION_REFRESH_EACH_REQUEST": False,
        "WTF_CSRF_TIME_LIMIT": None,  # tokens live as long as the session
        "SMTP_HOST": env("SMTP_HOST", ""),
        "SMTP_PORT": int(env("SMTP_PORT", "587")),
        "SMTP_USER": env("SMTP_USER", ""),
        "SMTP_PASSWORD": env("SMTP_PASSWORD", ""),
        "MAIL_FROM": env("MAIL_FROM", ""),
    }
