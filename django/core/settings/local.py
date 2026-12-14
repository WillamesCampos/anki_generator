"""Local development settings."""

from .base import *  # noqa: F401,F403

DEBUG = True
ALLOWED_HOSTS = ["localhost", "127.0.0.1", "0.0.0.0"]

# The SPA runs on a separate origin (Vite, port 5173); without this the
# browser blocks it from reading API responses, even with a valid JWT.
CORS_ALLOWED_ORIGINS = [
    "http://localhost:5173",
    "http://127.0.0.1:5173",
    # :4173 is `vite preview` (production build served locally), allowed so
    # the real build can be tested without editing this file.
    "http://localhost:4173",
    "http://127.0.0.1:4173",
]

# Enables the seed command and other development tooling.
DEMO_DATA_ENABLED = True

# E-mail (password reset): console backend in dev — prints the e-mail to the
# terminal instead of sending it, so the flow works without a Resend account.
EMAIL_BACKEND = "django.core.mail.backends.console.EmailBackend"
