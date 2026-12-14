"""
Anki export payload and content hash.

`build_export_payload` builds exactly the object sent to `document-generator`;
`compute_content_hash` is computed **over that same object**. Since there is
a single builder, nothing exportable can change without changing the hash.
FSRS state, `owner_id` and timestamps are left out on purpose: they are not
in the `.apkg`, so a study review does not invalidate the cache.
"""

import hashlib
import json
from typing import Iterable

from ..entities.card import Card
from ..entities.deck import Deck

# Bump when the package format changes (Anki model template/fields in
# `document-generator`, see `EXPORT_FORMAT_VERSION` there) — it invalidates
# every hash, and therefore every cached `.apkg`, at once.
EXPORT_FORMAT_VERSION = 1


def build_export_payload(deck: Deck, cards: Iterable[Card]) -> dict:
    """
    Payload for `POST /document-generator/v1/decks/export` built from the deck
    and its active cards. Card order is deterministic (`created_at`, then
    `id`), regardless of the order the repository returned them in.
    """
    ordered = sorted(cards, key=lambda card: (card.created_at, str(card.id)))
    return {
        "deck_id": str(deck.id),
        "deck_title": deck.title,
        "cards": [
            {
                "id": str(card.id),
                "front": card.front.value,
                "back": card.back.value,
                "front_description": card.front_description,
                "back_description": card.back_description,
            }
            for card in ordered
        ],
    }


def compute_content_hash(payload: dict) -> str:
    """sha256 (hex) of the canonically serialized payload + the format version."""
    canonical = json.dumps(
        {"format_version": EXPORT_FORMAT_VERSION, "payload": payload},
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()
