"""
GenerationSession entity - tracks a card-generation session

A GenerationSession is a card-generation session based on a context.
Ela controla:
- The context provided by the user
- The cards generated in the session
- The session status (in progress, completed, etc.)
- Generation metadata
"""

import uuid
from datetime import datetime, timezone
from enum import Enum
from typing import List, Optional
from dataclasses import dataclass, field

from .card import Card
from ..exceptions import DomainValidationError


class GenerationStatus(Enum):
    """
    Possible states of a generation session.
    """

    PENDING = "pending"  # Session created, awaiting processing
    IN_PROGRESS = "in_progress"  # Session being processed
    COMPLETED = "completed"  # Session completed successfully
    FAILED = "failed"  # Session failed
    CANCELLED = "cancelled"  # Session cancelled


@dataclass
class GenerationSession:
    """
    The GenerationSession entity tracks a card-generation session.

    Atributos:
    - context: Context provided by the user
    - deck_id: Associated deck ID
    - id: Unique session identifier
    - status: Current session status
    - generated_cards: Cards generated in the session
    - max_cards: Maximum cards to generate
    - created_at: Creation date
    - updated_at: Last update date
    - completed_at: Completion date (if applicable)
    - error_message: Error message (if applicable)
    """

    # Session properties (required)
    context: str
    deck_id: uuid.UUID

    # Entity unique identity
    id: uuid.UUID = field(default_factory=uuid.uuid4)

    # Status e controle
    status: GenerationStatus = GenerationStatus.PENDING
    generated_cards: List[Card] = field(default_factory=list)
    max_cards: int = 10

    # Metadados
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    completed_at: Optional[datetime] = None
    error_message: Optional[str] = None

    def __post_init__(self):
        """
        Validations run after the object is created.
        """
        self._validate_session()

    def _validate_session(self) -> None:
        """
        Validate that the session is in a valid state.

        Business rules:
        1. Context cannot be empty
        2. Max cards must be between 1 and 20
        3. Deck ID cannot be None
        """
        if not self.context or not self.context.strip():
            raise DomainValidationError("Context cannot be empty")

        if not (1 <= self.max_cards <= 20):
            raise DomainValidationError("Max cards must be between 1 and 20")

        if self.deck_id is None:
            raise DomainValidationError("Deck ID cannot be None")

        # Normalize the context
        self.context = self.context.strip()

    @property
    def cards_generated_count(self) -> int:
        """
        Return the number of cards generated in the session.
        """
        return len(self.generated_cards)

    @property
    def is_pending(self) -> bool:
        """
        Check whether the session is pending.
        """
        return self.status == GenerationStatus.PENDING

    @property
    def is_in_progress(self) -> bool:
        """
        Check whether the session is in progress.
        """
        return self.status == GenerationStatus.IN_PROGRESS

    @property
    def is_completed(self) -> bool:
        """
        Check whether the session is completed.
        """
        return self.status == GenerationStatus.COMPLETED

    @property
    def is_failed(self) -> bool:
        """
        Check whether the session failed.
        """
        return self.status == GenerationStatus.FAILED

    @property
    def is_cancelled(self) -> bool:
        """
        Check whether the session was cancelled.
        """
        return self.status == GenerationStatus.CANCELLED

    @property
    def is_finished(self) -> bool:
        """
        Check whether the session is finished (completed, failed or cancelled).
        """
        return self.status in [
            GenerationStatus.COMPLETED,
            GenerationStatus.FAILED,
            GenerationStatus.CANCELLED,
        ]

    @property
    def can_add_cards(self) -> bool:
        """
        Check whether cards can still be added to the session.
        """
        return (
            self.status in [GenerationStatus.PENDING, GenerationStatus.IN_PROGRESS]
            and self.cards_generated_count < self.max_cards
        )

    def start_generation(self) -> None:
        """
        Start card generation.

        Business rules:
        1. Can only start when pending
        2. Sets status to IN_PROGRESS
        """
        if not self.is_pending:
            raise DomainValidationError(
                f"Cannot start generation. Current status: {self.status.value}"
            )

        self.status = GenerationStatus.IN_PROGRESS
        self.updated_at = datetime.now(timezone.utc)

    def add_generated_card(self, card: Card) -> None:
        """
        Add a generated card to the session.

        Business rules:
        1. Only allowed when the session accepts cards
        2. Card must be linked to the session's deck
        3. Cannot exceed the maximum number of cards
        """
        if not self.can_add_cards:
            raise DomainValidationError(
                f"Cannot add card. Status: {self.status.value}, Cards: {self.cards_generated_count}/{self.max_cards}"
            )

        if card is None:
            raise DomainValidationError("Card cannot be None")

        # Link the card to the session's deck
        card.assign_to_deck(self.deck_id)

        # Add the card
        self.generated_cards.append(card)

        # Atualiza timestamp
        self.updated_at = datetime.now(timezone.utc)

    def complete_generation(self) -> None:
        """
        Mark the session as completed.

        Business rules:
        1. Can only complete when in progress
        2. Must have at least one generated card
        3. Sets the completion timestamp
        """
        if not self.is_in_progress:
            raise DomainValidationError(
                f"Cannot complete generation. Current status: {self.status.value}"
            )

        if self.cards_generated_count == 0:
            raise DomainValidationError("Cannot complete generation without any cards")

        self.status = GenerationStatus.COMPLETED
        self.completed_at = datetime.now(timezone.utc)
        self.updated_at = datetime.now(timezone.utc)

    def fail_generation(self, error_message: str) -> None:
        """
        Mark the session as failed.

        Args:
            error_message: Descriptive error message
        """
        if self.is_finished:
            raise DomainValidationError(
                f"Cannot fail generation. Current status: {self.status.value}"
            )

        self.status = GenerationStatus.FAILED
        self.error_message = error_message
        self.completed_at = datetime.now(timezone.utc)
        self.updated_at = datetime.now(timezone.utc)

    def cancel_generation(self) -> None:
        """
        Cancel the generation session.
        """
        if self.is_finished:
            raise DomainValidationError(
                f"Cannot cancel generation. Current status: {self.status.value}"
            )

        self.status = GenerationStatus.CANCELLED
        self.completed_at = datetime.now(timezone.utc)
        self.updated_at = datetime.now(timezone.utc)

    def get_cards_by_front(self, front: str) -> List[Card]:
        """
        Find generated cards by word.

        Args:
            front: Front to search for

        Returns:
            Cards containing the word
        """
        front_normalized = front.lower().strip()
        return [
            card
            for card in self.generated_cards
            if card.front.normalized == front_normalized
        ]

    def has_duplicate_front(self, front: str) -> bool:
        """
        Check whether a card with the given word already exists.

        Args:
            front: Front to check

        Returns:
            True if a card with that word already exists
        """
        return len(self.get_cards_by_front(front)) > 0

    def get_unique_fronts(self) -> List[str]:
        """
        Return the unique fronts generated in the session.
        """
        return list(set(card.front.normalized for card in self.generated_cards))

    def to_dict(self) -> dict:
        """
        Convert the session to a dictionary.
        """
        return {
            "id": str(self.id),
            "context": self.context,
            "deck_id": str(self.deck_id),
            "status": self.status.value,
            "generated_cards": [card.to_dict() for card in self.generated_cards],
            "max_cards": self.max_cards,
            "created_at": self.created_at.isoformat(),
            "updated_at": self.updated_at.isoformat(),
            "completed_at": (
                self.completed_at.isoformat() if self.completed_at else None
            ),
            "error_message": self.error_message,
            "cards_generated_count": self.cards_generated_count,
            "is_finished": self.is_finished,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "GenerationSession":
        """
        Build a session from a dictionary.
        """
        session = cls(
            id=uuid.UUID(data["id"]),
            context=data["context"],
            deck_id=uuid.UUID(data["deck_id"]),
            status=GenerationStatus(data["status"]),
            max_cards=data.get("max_cards", 10),
            created_at=datetime.fromisoformat(data["created_at"]),
            updated_at=datetime.fromisoformat(data["updated_at"]),
            completed_at=(
                datetime.fromisoformat(data["completed_at"])
                if data.get("completed_at")
                else None
            ),
            error_message=data.get("error_message"),
        )

        # Add the generated cards
        cards_data = data.get("generated_cards", [])
        for card_data in cards_data:
            card = Card.from_dict(card_data)
            session.generated_cards.append(card)

        return session

    def __str__(self) -> str:
        return f"GenerationSession(id={self.id}, status={self.status.value}, cards={self.cards_generated_count})"

    def __repr__(self) -> str:
        return f"GenerationSession(id={self.id}, status={self.status.value}, cards={self.cards_generated_count}, context='{self.context[:30]}...')"
