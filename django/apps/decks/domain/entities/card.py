"""
Card entity - a single Anki card

This entity is the heart of the system. Each card represents a word/phrase
to be studied in Anki, with its translations and examples.

Card entity characteristics:
- Has a unique identity (id)
- Is mutable (can be edited)
- Holds business rules (validations)
- Is independent of technical details (database, API, etc.)
"""

import uuid
from datetime import datetime, timezone
from typing import Optional, List
from dataclasses import dataclass, field

from ..value_objects.word import Word
from ..value_objects.translation import Translation
from ..value_objects.audio_path import AudioPath
from ..exceptions import DomainValidationError


@dataclass
class Card:
    """
    The Card entity represents a single Anki card.

    Atributos:
    - front: main content of the card front
    - back: main content of the card back
    - front_description: description/context shown on the front
    - back_description: description/context shown on the back
    - owner_id: card owner (multi-tenant isolation — see the
      "Architecture decisions" section in PRD.md)
    - id: Unique identifier (UUID)
    - audio_path: Path to the audio file (optional)
    - context: Context that produced this card
    - deck_id: ID of the deck it belongs to
    - tags: free-form tags for categorization/indexing
    - stability/difficulty/due_at/fsrs_state/fsrs_step: FSRS scheduling
      fields — never computed here, only persisted; they are computed by
      `domain/services/scheduling_service.py`
    - created_at: Creation date
    - updated_at: Last update date
    """

    # Value objects composing the card (required)
    front: Word
    back: Translation
    front_description: str
    back_description: str
    owner_id: str

    # Entity unique identity
    id: uuid.UUID = field(default_factory=uuid.uuid4)

    # Campos opcionais
    audio_path: Optional[AudioPath] = None

    # Metadados
    context: str = ""
    deck_id: Optional[uuid.UUID] = None
    tags: List[str] = field(default_factory=list)
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))

    # Spaced-repetition scheduling (FSRS). fsrs_state uses the same values
    # as the `fsrs.State` enum (1=Learning, 2=Review, 3=Relearning) without
    # importing the package, so the domain does not depend on the algorithm.
    fsrs_state: int = 1
    fsrs_step: Optional[int] = 0
    stability: Optional[float] = None
    difficulty: Optional[float] = None
    due_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    last_reviewed_at: Optional[datetime] = None

    # Audit — who created/last changed it, filled by the serializer from the
    # authenticated request, never accepted from the client.
    created_by: Optional[str] = None
    updated_by: Optional[str] = None

    # Lifecycle — timestamp-based soft delete, same semantics as Deck
    # (see deleted_at on Deck).
    deleted_at: Optional[datetime] = None

    def __post_init__(self):
        """
        Validations run after the object is created.
        In DDD, entities must always be in a valid state.
        """
        self._validate_card()

    def _validate_card(self) -> None:
        """
        Validate that the card is in a valid state.

        Business rules:
        1. Front cannot be empty
        2. Back cannot be empty
        3. Descriptions must be at least 10 characters long
        4. Context cannot be None (may be an empty string)
        5. owner_id is required (multi-tenant isolation)
        """
        if not self.front or not self.front.value.strip():
            raise DomainValidationError("Front cannot be empty")

        if not self.back or not self.back.value.strip():
            raise DomainValidationError("Back cannot be empty")

        self.front_description = " ".join(self.front_description.split())
        self.back_description = " ".join(self.back_description.split())
        if len(self.front_description) < 10:
            raise DomainValidationError(
                "front_description must have at least 10 characters"
            )
        if len(self.back_description) < 10:
            raise DomainValidationError(
                "back_description must have at least 10 characters"
            )

        if self.context is None:
            self.context = ""

        if not self.owner_id or not str(self.owner_id).strip():
            raise DomainValidationError("owner_id cannot be empty")

    def add_audio(self, audio_path: AudioPath) -> None:
        """
        Add audio to the card.

        Business rule: a card can have only one audio file.
        An existing one is replaced.
        """
        self.audio_path = audio_path
        self.updated_at = datetime.now(timezone.utc)

    def update_back(self, new_back: Translation) -> None:
        """
        Update the card back.

        Business rule: the new back must differ from the current one.
        """
        if new_back.value.strip() == self.back.value.strip():
            raise DomainValidationError("New back must be different from current")

        self.back = new_back
        self.updated_at = datetime.now(timezone.utc)

    def update_descriptions(
        self, front_description: str, back_description: str
    ) -> None:
        """
        Update the front and back descriptions.

        Business rule: each description must be at least 10 characters long.
        """
        front_description = " ".join(front_description.split())
        back_description = " ".join(back_description.split())
        if len(front_description) < 10 or len(back_description) < 10:
            raise DomainValidationError(
                "Card descriptions must have at least 10 characters"
            )

        self.front_description = front_description
        self.back_description = back_description
        self.updated_at = datetime.now(timezone.utc)

    def assign_to_deck(self, deck_id: uuid.UUID) -> None:
        """
        Assign the card to a specific deck.

        Business rule: a card belongs to exactly one deck.
        """
        self.deck_id = deck_id
        self.updated_at = datetime.now(timezone.utc)

    def soft_delete(self) -> None:
        """Mark the card as deleted (soft delete) — it is not physically removed."""
        self.deleted_at = datetime.now(timezone.utc)
        self.updated_at = self.deleted_at

    def is_similar_to(self, other: "Card", similarity_threshold: float = 0.8) -> bool:
        """
        Check whether this card is similar to another card.

        Used for duplicate detection.
        For now it only compares words, but it can be extended
        to use more sophisticated similarity algorithms.

        Args:
            other: Other card to compare
            similarity_threshold: Similarity threshold (0.0 to 1.0)

        Returns:
            True if the cards are considered similar
        """
        if not isinstance(other, Card):
            return False

        # Simple comparison for now
        # TODO: implement a more sophisticated similarity algorithm
        word_similarity = (
            self.front.value.lower().strip() == other.front.value.lower().strip()
        )
        translation_similarity = (
            self.back.value.lower().strip() == other.back.value.lower().strip()
        )

        return word_similarity and translation_similarity

    def to_dict(self) -> dict:
        """
        Convert the card to a dictionary.

        Useful for serialization and persistence.
        """
        return {
            "id": str(self.id),
            "front": self.front.to_dict(),
            "back": self.back.to_dict(),
            "front_description": self.front_description,
            "back_description": self.back_description,
            "owner_id": self.owner_id,
            "audio_path": self.audio_path.to_dict() if self.audio_path else None,
            "context": self.context,
            "deck_id": str(self.deck_id) if self.deck_id else None,
            "tags": list(self.tags),
            "fsrs_state": self.fsrs_state,
            "fsrs_step": self.fsrs_step,
            "stability": self.stability,
            "difficulty": self.difficulty,
            "due_at": self.due_at.isoformat(),
            "last_reviewed_at": (
                self.last_reviewed_at.isoformat() if self.last_reviewed_at else None
            ),
            "created_at": self.created_at.isoformat(),
            "updated_at": self.updated_at.isoformat(),
            "created_by": self.created_by,
            "updated_by": self.updated_by,
            "deleted_at": self.deleted_at.isoformat() if self.deleted_at else None,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "Card":
        """
        Build a card from a dictionary.

        Useful for deserialization and loading from the database.
        """
        from ..value_objects.word import Word
        from ..value_objects.translation import Translation
        from ..value_objects.audio_path import AudioPath

        return cls(
            id=uuid.UUID(data["id"]),
            front=Word.from_dict(data["front"]),
            back=Translation.from_dict(data["back"]),
            front_description=data["front_description"],
            back_description=data["back_description"],
            owner_id=data["owner_id"],
            audio_path=(
                AudioPath.from_dict(data["audio_path"])
                if data.get("audio_path")
                else None
            ),
            context=data.get("context", ""),
            tags=list(data.get("tags", [])),
            fsrs_state=data.get("fsrs_state", 1),
            fsrs_step=data.get("fsrs_step", 0),
            stability=data.get("stability"),
            difficulty=data.get("difficulty"),
            due_at=(
                datetime.fromisoformat(data["due_at"])
                if data.get("due_at")
                else datetime.now(timezone.utc)
            ),
            last_reviewed_at=(
                datetime.fromisoformat(data["last_reviewed_at"])
                if data.get("last_reviewed_at")
                else None
            ),
            deck_id=uuid.UUID(data["deck_id"]) if data.get("deck_id") else None,
            created_at=datetime.fromisoformat(data["created_at"]),
            updated_at=datetime.fromisoformat(data["updated_at"]),
            created_by=data.get("created_by"),
            updated_by=data.get("updated_by"),
            deleted_at=(
                datetime.fromisoformat(data["deleted_at"])
                if data.get("deleted_at")
                else None
            ),
        )

    def __str__(self) -> str:
        return (
            f"Card(id={self.id}, front='{self.front.value}', back='{self.back.value}')"
        )

    def __repr__(self) -> str:
        return f"Card(id={self.id}, front='{self.front.value}', back='{self.back.value}', deck_id={self.deck_id})"
