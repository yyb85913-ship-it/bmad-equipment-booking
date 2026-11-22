import os
from pathlib import Path
from tempfile import gettempdir
from uuid import uuid4

BASE_DIR = Path(__file__).resolve().parent.parent
SECRET_KEY = os.environ.get("DJANGO_SECRET_KEY", "local-development-only")
INSTALLED_APPS = [
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "inventory",
]
MIDDLEWARE = [
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
]
DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": os.environ.get("BOOKING_DB_PATH", BASE_DIR / "db.sqlite3"),
        "OPTIONS": {"timeout": 1.0},
        # File-backed tests exercise the same SQLite locking as the application.
        "TEST": {"NAME": Path(gettempdir()) / f"equipment-booking-{uuid4().hex}.sqlite3"},
    }
}
TIME_ZONE = "Asia/Shanghai"
USE_TZ = True
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

ROOT_URLCONF = "equipment_booking.urls"
ALLOWED_HOSTS = ["localhost", "127.0.0.1"]
TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": ["django.template.context_processors.request"],
        },
    }
]

LOGIN_REDIRECT_URL = "availability"
