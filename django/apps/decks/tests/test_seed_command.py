"""
Seed command: production guard and `--reset` not duplicating data.

`pytest-django` forces `DEBUG=False` for every test by default (documented
plugin behavior, regardless of `core.settings.local`) — so the production
guard test already exercises the real case, and the successful-seed test
must explicitly revert it with `override_settings(DEBUG=True)`.
"""

import pytest
from django.core.management import CommandError, call_command
from django.test import override_settings

from apps.decks.infrastructure.mongodb_connection import ensure_mongodb_connection


def _count_documents(collection_name: str) -> int:
    manager = ensure_mongodb_connection()
    collection = manager.get_collection(collection_name)
    return collection.count_documents({})


@pytest.mark.django_db
@override_settings(DEBUG=False)
def test_seed_command_refuses_outside_debug():
    with pytest.raises(CommandError):
        call_command("seed_decks")

    assert _count_documents("decks") == 0


@pytest.mark.django_db
@override_settings(DEBUG=True)
def test_seed_command_reset_does_not_duplicate():
    call_command("seed_decks")
    first_deck_count = _count_documents("decks")
    first_card_count = _count_documents("cards")

    assert first_deck_count > 0
    assert first_card_count > 0

    call_command("seed_decks", "--reset")

    assert _count_documents("decks") == first_deck_count
    assert _count_documents("cards") == first_card_count
