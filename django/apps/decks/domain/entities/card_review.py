"""
CardReview entity - a single card review event.

One event per review (not an aggregated "session") — the same granularity
real Anki uses internally (its `revlog` table). It is a separate entity,
deliberately distinct from `GenerationSession` (which represents an AI
card-generation job from the earlier prototype and is unchanged). See the
"Architecture decisions" section in PRD.md.
"""

import uuid
from datetime import datetime, timezone
from typing import Optional
from dataclasses import dataclass, field
from ..exceptions import DomainValidationError

VALID_RATINGS = {"again", "hard", "good", "easy"}


@dataclass
class CardReview:
    """
    A CardReview is a single review event of a card, together with the
    FSRS scheduling result after that review.
    """

    card_id: uuid.UUID
    owner_id: str
    rating: str

    id: uuid.UUID = field(default_factory=uuid.uuid4)
    reviewed_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))

    # Snapshot of the Card's scheduling right after this review (see
    # domain/services/scheduling_service.py)
    stability_after: Optional[float] = None
    difficulty_after: Optional[float] = None
    due_at_after: Optional[datetime] = None

    # Denormalized from Card.deck_id at review time — saves the SPA a
    # GET /cards/{id}/ just to find the deck (the home page's "last studied
    # deck" would otherwise need 2 chained requests, doubled by StrictMode in
    # dev). deck_id is a stable reference (it never changes), unlike a deck
    # title/name — so denormalizing this, and only this, is safe and never
    # goes stale if the deck is renamed later.
    deck_id: Optional[uuid.UUID] = None

    # Audit — CardReview is immutable (only ever created, never updated), so
    # updated_by always matches created_by.
    created_by: Optional[str] = None
    updated_by: Optional[str] = None

    def __post_init__(self):
        self._validate_card_review()

    def _validate_card_review(self) -> None:
        if not self.owner_id or not str(self.owner_id).strip():
            raise DomainValidationError("owner_id cannot be empty")

        if self.card_id is None:
            raise DomainValidationError("card_id cannot be None")

        if self.rating not in VALID_RATINGS:
            raise DomainValidationError(
                f"rating must be one of {sorted(VALID_RATINGS)}, got {self.rating!r}"
            )

    def to_dict(self) -> dict:
        return {
            "id": str(self.id),
            "card_id": str(self.card_id),
            "owner_id": self.owner_id,
            "rating": self.rating,
            "reviewed_at": self.reviewed_at.isoformat(),
            "stability_after": self.stability_after,
            "difficulty_after": self.difficulty_after,
            "due_at_after": (
                self.due_at_after.isoformat() if self.due_at_after else None
            ),
            "deck_id": str(self.deck_id) if self.deck_id else None,
            "created_by": self.created_by,
            "updated_by": self.updated_by,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "CardReview":
        return cls(
            id=uuid.UUID(data["id"]),
            card_id=uuid.UUID(data["card_id"]),
            owner_id=data["owner_id"],
            rating=data["rating"],
            reviewed_at=datetime.fromisoformat(data["reviewed_at"]),
            stability_after=data.get("stability_after"),
            difficulty_after=data.get("difficulty_after"),
            due_at_after=(
                datetime.fromisoformat(data["due_at_after"])
                if data.get("due_at_after")
                else None
            ),
            deck_id=uuid.UUID(data["deck_id"]) if data.get("deck_id") else None,
            created_by=data.get("created_by"),
            updated_by=data.get("updated_by"),
        )

    def __str__(self) -> str:
        return f"CardReview(card_id={self.card_id}, rating='{self.rating}')"

    def __repr__(self) -> str:
        return f"CardReview(id={self.id}, card_id={self.card_id}, rating='{self.rating}', reviewed_at={self.reviewed_at})"
