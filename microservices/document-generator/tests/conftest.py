"""
Fixtures for the `document-generator` tests (service JWT).

`get_settings()` is `@lru_cache`d (`app/config.py`) — without clearing the
cache between tests, the first `SERVICE_JWT_KEYS` value read "sticks" to later
tests even if the env var changes. `_clear_settings_cache` makes sure each test
sees the current `.env`/env var.
"""

import time

import jwt
import pytest
from fastapi.testclient import TestClient

from app.config import get_settings
from app.main import app

SIGNING_SECRET = "test-signing-secret"
SIGNING_KID = "v1"
AUDIENCE = "document-generator"


@pytest.fixture(autouse=True)
def _clear_settings_cache():
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


@pytest.fixture
def configured_keys(monkeypatch):
    """`document-generator` configured to accept `SIGNING_KID`/`SIGNING_SECRET`."""
    monkeypatch.setenv("SERVICE_JWT_KEYS", f'{{"{SIGNING_KID}": "{SIGNING_SECRET}"}}')
    get_settings.cache_clear()


@pytest.fixture
def client(configured_keys) -> TestClient:
    return TestClient(app)


class FakeTTS:
    """Replaces gTTS (a network call to Google) in tests — writes a small file
    and records each requested text in `FakeTTS.calls`."""

    calls: list[str] = []

    def __init__(self, text, lang="en", tld="com", **kwargs):
        self.text = text
        FakeTTS.calls.append(text)

    def save(self, path):
        with open(path, "wb") as f:
            f.write(b"ID3-fake-audio:" + self.text.encode())


@pytest.fixture(autouse=True)
def tts_calls(monkeypatch):
    """No test calls the real gTTS; returns the list of requested texts."""
    FakeTTS.calls = []
    monkeypatch.setattr("app.generator.gTTS", FakeTTS)
    return FakeTTS.calls


@pytest.fixture(autouse=True)
def audio_dir(monkeypatch, tmp_path):
    """Isolated output directory per test (the default `/data/anki_audio` only
    exists inside the container)."""
    path = tmp_path / "anki_audio"
    monkeypatch.setenv("AUDIO_OUTPUT_DIR", str(path))
    get_settings.cache_clear()
    return path


def make_service_token(
    *,
    secret: str = SIGNING_SECRET,
    kid: str = SIGNING_KID,
    audience: str = AUDIENCE,
    issuer: str = "django-core",
    expires_in: int = 60,
) -> str:
    now = int(time.time())
    payload = {
        "iss": issuer,
        "aud": audience,
        "iat": now,
        "exp": now + expires_in,
        "jti": "test-jti",
    }
    return jwt.encode(payload, secret, algorithm="HS256", headers={"kid": kid})


EXPORT_PAYLOAD = {
    "deck_id": "0b0f0b1e-6f6d-4d8e-9c47-2f1f5f0a1111",
    "deck_title": "Test deck",
    "cards": [
        {
            "id": "c1a1c1a1-0000-4000-8000-000000000001",
            "front": "hello",
            "back": "a friendly greeting",
            "front_description": "Hello, how are you?",
            "back_description": "A friendly way to start a conversation.",
        }
    ],
}
