"""
Settings shared by every environment.

`local.py` and `production.py` import this module and override only what
differs per environment. `python-dotenv` is loaded here, once, when Django
starts.
"""

import json
import os
from datetime import timedelta
from pathlib import Path

from celery.schedules import crontab
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent.parent

load_dotenv(BASE_DIR / ".env")

# SECRET_KEY always comes from DJANGO_SECRET_KEY, never hardcoded.
SECRET_KEY = os.environ["DJANGO_SECRET_KEY"]

DEBUG = False
ALLOWED_HOSTS: list[str] = []

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "django.contrib.sites",  # required by allauth
    "corsheaders",
    "rest_framework",
    "rest_framework_simplejwt",
    "allauth",
    "allauth.account",
    "allauth.socialaccount",
    "allauth.socialaccount.providers.google",
    "dj_rest_auth",
    "dj_rest_auth.registration",
    "apps.accounts",
    "apps.decks",
]

SITE_ID = 1

AUTHENTICATION_BACKENDS = [
    "django.contrib.auth.backends.ModelBackend",
    "allauth.account.auth_backends.AuthenticationBackend",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    # CorsMiddleware as high as possible, always before CommonMiddleware (as
    # the library recommends): the SPA (localhost:5173 in dev) is served
    # from a different origin than the API.
    "corsheaders.middleware.CorsMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "allauth.account.middleware.AccountMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "core.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        # Overrides package templates (notably allauth transactional e-mails)
        # live here. Project DIRS are searched before APP_DIRS.
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

WSGI_APPLICATION = "core.wsgi.application"
ASGI_APPLICATION = "core.asgi.application"

# PostgreSQL is the only relational database (auth/Permission/Group/sessions/
# admin/migrations). SQLite is never used, not even locally, for dev/prod
# parity. Decks/cards/statistics live in MongoDB (see
# apps/decks/infrastructure/mongodb_config.py), outside the Django ORM.
DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": os.environ.get("POSTGRES_DB", "anki_generator"),
        "USER": os.environ.get("POSTGRES_USER", "anki_generator"),
        "PASSWORD": os.environ.get("POSTGRES_PASSWORD", ""),
        "HOST": os.environ.get("POSTGRES_HOST", "localhost"),
        "PORT": os.environ.get("POSTGRES_PORT", "5432"),
    }
}

# Reuses Django's built-in user model with email as the unique login key —
# see apps/accounts/models.py.
AUTH_USER_MODEL = "accounts.User"

AUTH_PASSWORD_VALIDATORS = [
    {
        "NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"
    },
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

LANGUAGE_CODE = "en-us"
TIME_ZONE = "UTC"
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

REST_FRAMEWORK = {
    "DEFAULT_PERMISSION_CLASSES": [
        "rest_framework.permissions.IsAuthenticated",
    ],
    # JWT authentication, not sessions: the SPA (S3) lives on a separate
    # origin from the API.
    "DEFAULT_AUTHENTICATION_CLASSES": [
        "rest_framework_simplejwt.authentication.JWTAuthentication",
    ],
    # Rate limit: 10 req/s per user/client, backed by the Redis cache
    # configured in CACHES below.
    "DEFAULT_THROTTLE_CLASSES": [
        "rest_framework.throttling.UserRateThrottle",
        "rest_framework.throttling.AnonRateThrottle",
    ],
    "DEFAULT_THROTTLE_RATES": {
        "user": "10/second",
        "anon": "10/second",
    },
    # Generic Views over decks/cards (Mongo) return an already-resolved Python
    # list from `get_queryset()`, not a QuerySet. PageNumberPagination only
    # needs something sliceable/countable, so it works the same way.
    "DEFAULT_PAGINATION_CLASS": "rest_framework.pagination.PageNumberPagination",
    "PAGE_SIZE": 20,
}

# Short-lived access token + longer refresh token, rotated on every use.
# Revocation (Redis blocklist) lives in apps/accounts/tokens.py and is called
# explicitly on logout. Each blocklist entry's TTL is derived from the
# token's real `exp`, so changing the lifetimes here needs no other change.
SIMPLE_JWT = {
    "ACCESS_TOKEN_LIFETIME": timedelta(hours=1),
    "REFRESH_TOKEN_LIFETIME": timedelta(days=7),
    "ROTATE_REFRESH_TOKENS": True,
    "AUTH_HEADER_TYPES": ("Bearer",),
}

# Service JWT: signs Django -> microservice calls (currently only
# document-generator). The key is DELIBERATELY separate from SIMPLE_JWT above,
# so a leak on one side never compromises the other.
#
# `SERVICE_JWT_KEYS` is a JSON `{"kid": "secret", ...}` with every key this
# process accepts. `SERVICE_JWT_ACTIVE_KID` names the one that signs new
# tokens. Zero-downtime rotation: add a new kid on both sides (Django and
# document-generator), promote it to active, then remove the old kid from
# both sides — two redeploys, no token rejected mid-rotation.
SERVICE_JWT_KEYS = json.loads(os.environ.get("SERVICE_JWT_KEYS", "{}"))
SERVICE_JWT_ACTIVE_KID = os.environ.get("SERVICE_JWT_ACTIVE_KID", "")

# Docker Compose service name, resolved over the internal Compose network
# (not `localhost`, which only works with both processes outside containers).
DOCUMENT_GENERATOR_BASE_URL = os.environ.get(
    "DOCUMENT_GENERATOR_BASE_URL", "http://document-generator:8001"
)

# `USE_JWT=True` makes dj-rest-auth issue tokens through simplejwt instead of
# DRF's default non-expiring TokenAuthentication. `JWT_AUTH_HTTPONLY=False`
# returns the refresh token in the response body instead of an httponly
# cookie: the SPA (separate origin, no cookies) manages tokens itself.
REST_AUTH = {
    "USE_JWT": True,
    "JWT_AUTH_HTTPONLY": False,
    # No `rest_framework.authtoken`: authentication is JWT only.
    "TOKEN_MODEL": None,
    # Custom serializer: the "forgot password" e-mail links to the frontend
    # (FRONTEND_URL) instead of dj-rest-auth's default server-rendered Django
    # view, which does not exist in this API-only architecture.
    "PASSWORD_RESET_SERIALIZER": "apps.accounts.serializers.CustomPasswordResetSerializer",
}

# allauth: e-mail login (not username). User.USERNAME_FIELD is already
# "email"; without this, allauth 65.x defaults to username, which breaks
# dj-rest-auth's LoginSerializer sending {email, password}. Local sign-up is
# not wired yet — only login for existing users (e.g. seeded ones).
ACCOUNT_LOGIN_METHODS = {"email"}
# allauth's default sign-up requires "username" (account.W001 conflicts with
# ACCOUNT_LOGIN_METHODS=email), so the config must stay consistent even
# before sign-up is wired. The format is a LIST OF STRINGS with "*" for
# required fields — a dict here silently makes every field optional.
ACCOUNT_SIGNUP_FIELDS = ["email*", "password1*", "password2*"]
ACCOUNT_EMAIL_VERIFICATION = "none"

# SPA base URL, used only to build the "reset password" link in the e-mail
# (apps/accounts/serializers.py). The backend is API-only; the frontend
# renders the "new password" screen.
FRONTEND_URL = os.environ.get("FRONTEND_URL", "http://localhost:5173")

# Password-reset sender. `onboarding@resend.dev` is Resend's test address,
# usable before a custom domain is verified; switch to a verified-domain
# address once the domain exists.
DEFAULT_FROM_EMAIL = os.environ.get("DEFAULT_FROM_EMAIL", "onboarding@resend.dev")

SOCIALACCOUNT_PROVIDERS = {
    "google": {
        "APP": {
            "client_id": os.environ.get("GOOGLE_OAUTH_CLIENT_ID", ""),
            "secret": os.environ.get("GOOGLE_OAUTH_CLIENT_SECRET", ""),
            "key": "",
        },
        "SCOPE": ["profile", "email"],
    }
}

# Open item: exponential retry, DLQ and rate limiting are defined; mapping
# which operations need idempotency guarantees is planned (see PRD.md).

# Celery + RabbitMQ (broker) + Redis (result backend/cache).
CELERY_BROKER_URL = os.environ.get(
    "CELERY_BROKER_URL", "amqp://guest:guest@localhost:5672//"
)
CELERY_RESULT_BACKEND = os.environ.get(
    "CELERY_RESULT_BACKEND", "redis://localhost:6379/0"
)
CELERY_ACCEPT_CONTENT = ["json"]
CELERY_TASK_SERIALIZER = "json"
CELERY_RESULT_SERIALIZER = "json"

# Django's TIME_ZONE stays UTC (everything is stored in UTC), but
# CELERY_BEAT_SCHEDULE times (e.g. "midnight") follow the user's real time
# zone. CELERY_TIMEZONE only affects how `crontab(...)` is evaluated, not how
# timestamps are stored.
CELERY_TIMEZONE = "America/Sao_Paulo"

# Daily hard delete of Deck/Card/Category soft-deleted more than 7 days ago.
# `crontab` (not `timedelta`) on purpose: a fixed time (midnight in
# CELERY_TIMEZONE) instead of "24h after celery-beat started", which would
# depend on when the container last restarted.
CELERY_BEAT_SCHEDULE = {
    "purge-soft-deleted-daily": {
        "task": "apps.decks.tasks.purge_soft_deleted",
        "schedule": crontab(hour=0, minute=0),
    },
}

# --- Anki export -------------------------------------------------------------
# Max active cards per export: each card is a sequential network call to gTTS
# in `document-generator` (100 cards take ~81-114 s).
EXPORT_MAX_CARDS = int(os.environ.get("EXPORT_MAX_CARDS", "100"))
# TTLs of the export's Redis record. Completed = 6 days (1 day below the 7-day
# S3 lifecycle, so the pointer never outlives the object).
# Pending = 900 s, which must stay above the task's `time_limit`.
EXPORT_PENDING_TTL_SECONDS = int(os.environ.get("EXPORT_PENDING_TTL_SECONDS", "900"))
EXPORT_COMPLETED_TTL_SECONDS = int(
    os.environ.get("EXPORT_COMPLETED_TTL_SECONDS", str(6 * 24 * 3600))
)
EXPORT_FAILED_TTL_SECONDS = int(os.environ.get("EXPORT_FAILED_TTL_SECONDS", "3600"))

# Resilience of Django -> microservice calls (acceptance criterion 9):
# 2 attempts, exponential backoff
# with jitter (5 s initial, 30 s max); the breaker opens after 3 consecutive
# failed operations and probes for recovery after 120 s. Breaker state in Redis.
SERVICE_RETRY_ATTEMPTS = int(os.environ.get("SERVICE_RETRY_ATTEMPTS", "2"))
SERVICE_RETRY_WAIT_INITIAL = float(os.environ.get("SERVICE_RETRY_WAIT_INITIAL", "5"))
SERVICE_RETRY_WAIT_MAX = float(os.environ.get("SERVICE_RETRY_WAIT_MAX", "30"))
SERVICE_RETRY_JITTER = float(os.environ.get("SERVICE_RETRY_JITTER", "1"))
SERVICE_BREAKER_FAIL_MAX = int(os.environ.get("SERVICE_BREAKER_FAIL_MAX", "3"))
SERVICE_BREAKER_RESET_TIMEOUT = int(
    os.environ.get("SERVICE_BREAKER_RESET_TIMEOUT", "120")
)

# Django -> document-generator call during export: a policy of its OWN, much
# longer than other calls — 100 sequential gTTS cards take 81-114 s and the
# service only answers when it finishes. Read timeout 300 s, connect timeout 5 s.
DOCUMENT_GENERATOR_EXPORT_CONNECT_TIMEOUT = int(
    os.environ.get("DOCUMENT_GENERATOR_EXPORT_CONNECT_TIMEOUT", "5")
)
DOCUMENT_GENERATOR_EXPORT_READ_TIMEOUT = int(
    os.environ.get("DOCUMENT_GENERATOR_EXPORT_READ_TIMEOUT", "300")
)
# Export task limits: above the worst case (2 x 300 s + backoff ≈ 606 s).
EXPORT_TASK_SOFT_TIME_LIMIT = int(os.environ.get("EXPORT_TASK_SOFT_TIME_LIMIT", "660"))
EXPORT_TASK_TIME_LIMIT = int(os.environ.get("EXPORT_TASK_TIME_LIMIT", "720"))

# --- Export storage (S3) -----------------------------------------------------
# Credentials NEVER here: boto3 reads AWS_ACCESS_KEY_ID/AWS_SECRET_ACCESS_KEY
# from the environment. In dev, AWS_S3_ENDPOINT_URL points to the compose's
# local S3 (internal, used for uploads); AWS_S3_PUBLIC_ENDPOINT_URL is the host
# the BROWSER reaches, used only to sign the download URL. Empty in production -> real AWS.
AWS_S3_EXPORT_BUCKET = os.environ.get("AWS_S3_EXPORT_BUCKET", "")
AWS_S3_REGION_NAME = os.environ.get("AWS_S3_REGION_NAME", "us-east-1")
AWS_S3_ENDPOINT_URL = os.environ.get("AWS_S3_ENDPOINT_URL", "")
AWS_S3_PUBLIC_ENDPOINT_URL = os.environ.get("AWS_S3_PUBLIC_ENDPOINT_URL", "")
EXPORT_DOWNLOAD_URL_TTL_SECONDS = int(
    os.environ.get("EXPORT_DOWNLOAD_URL_TTL_SECONDS", "900")
)

# Redis do cache do Django e do estado do circuit breaker (`core/resilience.py`).
REDIS_URL = os.environ.get("REDIS_URL", "redis://localhost:6379/1")

CACHES = {
    "default": {
        "BACKEND": "django.core.cache.backends.redis.RedisCache",
        "LOCATION": REDIS_URL,
    }
}
