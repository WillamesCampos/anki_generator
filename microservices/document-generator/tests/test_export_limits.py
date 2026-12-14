"""100-card cap per export: defense in depth in `document-generator`,
independent of Django's validation."""

import uuid

from tests.conftest import EXPORT_PAYLOAD, make_service_token

EXPORT_PATH = "/document-generator/v1/decks/export"


def payload_with(n_cards: int) -> dict:
    return {
        **EXPORT_PAYLOAD,
        "cards": [
            {
                "id": str(uuid.UUID(int=i + 1)),
                "front": f"card number {i}",
                "back": "back",
                "front_description": "Front description",
                "back_description": "Back description",
            }
            for i in range(n_cards)
        ],
    }


def post(client, payload):
    token = make_service_token()
    return client.post(EXPORT_PATH, json=payload, headers={"Authorization": f"Bearer {token}"})


def test_export_with_exactly_100_cards_is_accepted(client):
    assert post(client, payload_with(100)).status_code == 200


def test_export_with_more_than_100_cards_is_rejected_without_generating(client, tts_calls):
    response = post(client, payload_with(101))

    assert response.status_code == 400
    assert "100" in response.json()["error"]
    assert tts_calls == []


def test_export_without_cards_is_rejected(client):
    assert post(client, payload_with(0)).status_code == 400
