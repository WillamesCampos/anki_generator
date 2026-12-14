"""
Deck entity - a collection of Anki cards

A Deck is an organized collection of cards to be studied in Anki.
Each deck has:
- A unique identity
- Title and description
- A list of cards
- Metadata (creation, update, etc.)
- Specific business rules
"""

import uuid
from datetime import datetime, timezone
from typing import List, Optional, Set
from dataclasses import dataclass, field

from .card import Card
from ..exceptions import DomainValidationError


@dataclass
class Deck:
    """
    The Deck entity represents a collection of Anki cards.

    Attributes:
    - title: Deck title
    - id: Unique identifier (UUID)
    - description: Optional deck description
    - cards: Cards in the deck
    - max_cards_per_generation: Maximum cards per generation (default 10)
    - created_at: Creation date
    - updated_at: Last update date
    """

    # Basic properties (required)
    title: str
    owner_id: str

    # Entity unique identity
    id: uuid.UUID = field(default_factory=uuid.uuid4)

    # Optional fields
    description: str = ""
    category_id: Optional[uuid.UUID] = None

    # Deck cards
    cards: List[Card] = field(default_factory=list)

    # Settings
    max_cards_per_generation: int = 10

    # Metadata
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))

    # Audit — who created/last changed it, filled by the serializer from the
    # authenticated request, never accepted from the client.
    created_by: Optional[str] = None
    updated_by: Optional[str] = None

    # Lifecycle — timestamp-based soft delete (not a boolean, so the 7-day
    # retention window can be computed directly) and a daily review goal,
    # replacing the earlier client-side goal from the
    # first version (see the "Architecture decisions" section in PRD.md).
    deleted_at: Optional[datetime] = None
    daily_review_goal: Optional[int] = None

    def __post_init__(self):
        """
        Validations run after the object is created.
        """
        self._validate_deck()

    def _validate_deck(self) -> None:
        """
        Validate that the deck is in a valid state.

        Business rules:
        1. Title cannot be empty
        2. Max cards per generation must be between 1 and 20
        3. Description may be empty but not None
        4. owner_id is required (multi-tenant isolation)
        """
        if not self.title or not self.title.strip():
            raise DomainValidationError("Deck title cannot be empty")

        if not (1 <= self.max_cards_per_generation <= 20):
            raise DomainValidationError(
                "Max cards per generation must be between 1 and 20"
            )

        if self.description is None:
            self.description = ""

        if not self.owner_id or not str(self.owner_id).strip():
            raise DomainValidationError("owner_id cannot be empty")

        if self.daily_review_goal is not None and self.daily_review_goal <= 0:
            raise DomainValidationError("daily_review_goal must be a positive integer")

        # Normalize the title
        self.title = self.title.strip()

    @property
    def card_count(self) -> int:
        """
        Return the number of cards in the deck.
        """
        return len(self.cards)

    @property
    def is_empty(self) -> bool:
        """
        Check whether the deck is empty.
        """
        return self.card_count == 0

    @property
    def has_cards(self) -> bool:
        """
        Check whether the deck has cards.
        """
        return self.card_count > 0

    @property
    def unique_fronts(self) -> Set[str]:
        """
        Return a set with every unique word in the deck.
        Useful for duplicate checks.
        """
        return {card.front.normalized for card in self.cards}

    @property
    def contexts_used(self) -> Set[str]:
        """
        Return a set with every context used in the deck.
        """
        return {card.context for card in self.cards if card.context}

    def add_card(self, card: Card) -> None:
        """
        Add a card to the deck.

        Business rules:
        1. Card cannot be None
        2. Card must be linked to the deck
        3. Update the modification timestamp
        """
        if card is None:
            raise DomainValidationError("Card cannot be None")

        # Link the card to the deck
        card.assign_to_deck(self.id)

        # Append the card to the list
        self.cards.append(card)

        # Update the timestamp
        self.updated_at = datetime.now(timezone.utc)

    def add_cards(self, cards: List[Card]) -> None:
        """
        Add multiple cards to the deck.

        Args:
            cards: Cards to add
        """
        if not cards:
            return

        for card in cards:
            self.add_card(card)

    def remove_card(self, card_id: uuid.UUID) -> bool:
        """
        Remove a card from the deck.

        Args:
            card_id: ID of the card to remove

        Returns:
            True if the card was removed, False if it was not found
        """
        for i, card in enumerate(self.cards):
            if card.id == card_id:
                del self.cards[i]
                self.updated_at = datetime.now(timezone.utc)
                return True

        return False

    def get_card_by_id(self, card_id: uuid.UUID) -> Optional[Card]:
        """
        Find a card by ID.

        Args:
            card_id: Card ID

        Returns:
            The Card if found, None otherwise
        """
        for card in self.cards:
            if card.id == card_id:
                return card

        return None

    def get_cards_by_context(self, context: str) -> List[Card]:
        """
        Find cards by context.

        Args:
            context: Context to search for

        Returns:
            Cards using the given context
        """
        return [card for card in self.cards if card.context == context]

    def has_front(self, front: str) -> bool:
        """
        Check whether the deck already contains a given word.

        Args:
            front: Front to check

        Returns:
            True if the word already exists in the deck
        """
        front_normalized = front.lower().strip()
        return front_normalized in self.unique_fronts

    def find_similar_card(self, front: str) -> Optional[Card]:
        """
        Find a card similar to the given word.

        Args:
            front: Front to search for

        Returns:
            A similar Card if found, None otherwise
        """
        front_normalized = front.lower().strip()

        for card in self.cards:
            if card.front.normalized == front_normalized:
                return card

        return None

    def can_add_more_cards(self, count: int = 1) -> bool:
        """
        Check whether more cards can be added without exceeding the limit.

        Args:
            count: Number of cards to add

        Returns:
            True if they can be added, False otherwise
        """
        return (
            self.card_count + count <= self.max_cards_per_generation * 10
        )  # Reasonable limit

    def get_generation_batches(self) -> List[List[Card]]:
        """
        Split the cards into generation batches.

        Returns:
            Batches of up to max_cards_per_generation cards each
        """
        batches = []
        for i in range(0, len(self.cards), self.max_cards_per_generation):
            batch = self.cards[i : i + self.max_cards_per_generation]
            batches.append(batch)

        return batches

    def update_title(self, new_title: str) -> None:
        """
        Update the deck title.

        Args:
            new_title: New title
        """
        if not new_title or not new_title.strip():
            raise DomainValidationError("Deck title cannot be empty")

        self.title = new_title.strip()
        self.updated_at = datetime.now(timezone.utc)

    def update_description(self, new_description: str) -> None:
        """
        Update the deck description.

        Args:
            new_description: New description
        """
        if new_description is None:
            new_description = ""

        self.description = new_description
        self.updated_at = datetime.now(timezone.utc)

    def soft_delete(self) -> None:
        """
        Mark the deck as deleted (soft delete) — it is not physically removed.
        The 7-day retention window is computed from `deleted_at` by the
        purge job (Celery Beat), not from a separate field.
        """
        self.deleted_at = datetime.now(timezone.utc)
        self.updated_at = self.deleted_at

    def update_daily_review_goal(self, goal: Optional[int]) -> None:
        """
        Update this deck's daily review goal.

        Args:
            goal: New goal, or None to clear it.
        """
        self.daily_review_goal = goal
        self.updated_at = datetime.now(timezone.utc)

    def clear_cards(self) -> None:
        """
        Remove every card from the deck.
        """
        self.cards.clear()
        self.updated_at = datetime.now(timezone.utc)

    def to_dict(self) -> dict:
        """
        Convert the deck to a dictionary.
        """
        return {
            "id": str(self.id),
            "title": self.title,
            "owner_id": self.owner_id,
            "description": self.description,
            "category_id": str(self.category_id) if self.category_id else None,
            "cards": [card.to_dict() for card in self.cards],
            "max_cards_per_generation": self.max_cards_per_generation,
            "created_at": self.created_at.isoformat(),
            "updated_at": self.updated_at.isoformat(),
            "created_by": self.created_by,
            "updated_by": self.updated_by,
            "deleted_at": self.deleted_at.isoformat() if self.deleted_at else None,
            "daily_review_goal": self.daily_review_goal,
            "card_count": self.card_count,
            "is_empty": self.is_empty,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "Deck":
        """
        Build a deck from a dictionary.
        """
        deck = cls(
            id=uuid.UUID(data["id"]),
            title=data["title"],
            owner_id=data["owner_id"],
            description=data.get("description", ""),
            category_id=(
                uuid.UUID(data["category_id"]) if data.get("category_id") else None
            ),
            max_cards_per_generation=data.get("max_cards_per_generation", 10),
            created_at=datetime.fromisoformat(data["created_at"]),
            updated_at=datetime.fromisoformat(data["updated_at"]),
            created_by=data.get("created_by"),
            updated_by=data.get("updated_by"),
            deleted_at=(
                datetime.fromisoformat(data["deleted_at"])
                if data.get("deleted_at")
                else None
            ),
            daily_review_goal=data.get("daily_review_goal"),
        )

        # Add the cards
        cards_data = data.get("cards", [])
        for card_data in cards_data:
            card = Card.from_dict(card_data)
            deck.cards.append(card)

        return deck

    def __str__(self) -> str:
        return f"Deck(id={self.id}, title='{self.title}', cards={self.card_count})"

    def __repr__(self) -> str:
        return f"Deck(id={self.id}, title='{self.title}', cards={self.card_count}, created_at={self.created_at})"
