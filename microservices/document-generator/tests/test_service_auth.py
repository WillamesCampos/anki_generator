"""
Service JWT verification. See `app/auth.py` (dependency) — verification is
always local, with no round-trip to Django; any `kid` in the configured map is
accepted, not only the newest one (zero-downtime rotation).
"""

from tests.conftest import (
    EXPORT_PAYLOAD,
    SIGNING_KID,
    SIGNING_SECRET,
    make_service_token,
)

EXPORT_PATH = "/document-generator/v1/decks/export"


def test_request_without_token_is_rejected(client):
    response = client.post(EXPORT_PATH, json=EXPORT_PAYLOAD)

    assert response.status_code == 401


def test_request_with_valid_token_is_accepted(client):
    token = make_service_token()

    response = client.post(
        EXPORT_PATH, json=EXPORT_PAYLOAD, headers={"Authorization": f"Bearer {token}"}
    )

    assert response.status_code == 200


def test_request_with_expired_token_is_rejected(client):
    token = make_service_token(expires_in=-10)

    response = client.post(
        EXPORT_PATH, json=EXPORT_PAYLOAD, headers={"Authorization": f"Bearer {token}"}
    )

    assert response.status_code == 401


def test_request_with_unknown_kid_is_rejected(client):
    token = make_service_token(kid="unknown-kid")

    response = client.post(
        EXPORT_PATH, json=EXPORT_PAYLOAD, headers={"Authorization": f"Bearer {token}"}
    )

    assert response.status_code == 401


def test_request_with_wrong_audience_is_rejected(client):
    token = make_service_token(audience="some-other-service")

    response = client.post(
        EXPORT_PATH, json=EXPORT_PAYLOAD, headers={"Authorization": f"Bearer {token}"}
    )

    assert response.status_code == 401


def test_request_with_wrong_secret_is_rejected(client):
    # Signed with a different key than the one configured for the same `kid`
    # (simulates a secret mismatch between the two sides).
    token = make_service_token(secret="a-completely-different-secret")

    response = client.post(
        EXPORT_PATH, json=EXPORT_PAYLOAD, headers={"Authorization": f"Bearer {token}"}
    )

    assert response.status_code == 401


def test_rotation_window_accepts_both_old_and_new_key(monkeypatch, client):
    from app.config import get_settings

    new_kid, new_secret = "v2", "new-signing-secret"
    monkeypatch.setenv(
        "SERVICE_JWT_KEYS",
        f'{{"{SIGNING_KID}": "{SIGNING_SECRET}", "{new_kid}": "{new_secret}"}}',
    )
    get_settings.cache_clear()

    old_token = make_service_token(kid=SIGNING_KID, secret=SIGNING_SECRET)
    new_token = make_service_token(kid=new_kid, secret=new_secret)

    for token in (old_token, new_token):
        response = client.post(
            EXPORT_PATH, json=EXPORT_PAYLOAD, headers={"Authorization": f"Bearer {token}"}
        )
        assert response.status_code == 200


def test_removed_key_is_rejected_after_rotation(monkeypatch, client):
    from app.config import get_settings

    # Only the new key remains configured — simulates the final rotation
    # step, after the old key was removed from both sides.
    monkeypatch.setenv("SERVICE_JWT_KEYS", '{"v2": "new-signing-secret"}')
    get_settings.cache_clear()

    old_token = make_service_token(kid=SIGNING_KID, secret=SIGNING_SECRET)

    response = client.post(
        EXPORT_PATH, json=EXPORT_PAYLOAD, headers={"Authorization": f"Bearer {old_token}"}
    )

    assert response.status_code == 401


def test_health_check_does_not_require_service_jwt(client):
    response = client.get("/document-generator/v1/health/")

    assert response.status_code == 200


def test_export_requires_deck_id_and_card_ids(client):
    token = make_service_token()
    payload = {
        "deck_title": "Sem ids",
        "cards": [
            {
                "front": "hello",
                "back": "a friendly greeting",
                "front_description": "Hello, how are you?",
                "back_description": "A friendly way to start a conversation.",
            }
        ],
    }

    response = client.post(
        EXPORT_PATH, json=payload, headers={"Authorization": f"Bearer {token}"}
    )

    assert response.status_code == 422
