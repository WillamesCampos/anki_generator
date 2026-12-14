"""
ICardRepository interface - persistence operations for Cards

Every read/write that locates a card by ID or any other filter requires
`owner_id` as a mandatory parameter, embedded directly in the query
filter — never checked afterwards in Python (multi-tenant isolation; see the
"Architecture decisions" in PRD.md).
"""

import uuid
from abc import ABC, abstractmethod
from datetime import datetime
from typing import List, Optional
from ..entities.card import Card


class ICardRepository(ABC):
    """Card repository interface."""

    @abstractmethod
    def save(self, card: Card) -> Card:
        """Save a card (owner_id is already embedded in the entity)."""
        pass

    @abstractmethod
    def save_many(self, cards: List[Card]) -> List[Card]:
        """Save multiple cards (owner_id is already embedded in each entity)."""
        pass

    @abstractmethod
    def find_by_id(self, card_id: uuid.UUID, owner_id: str) -> Optional[Card]:
        pass

    @abstractmethod
    def find_by_front(self, front: str, owner_id: str) -> List[Card]:
        pass

    @abstractmethod
    def find_by_deck_id(self, deck_id: uuid.UUID, owner_id: str) -> List[Card]:
        pass

    @abstractmethod
    def find_by_context(self, context: str, owner_id: str) -> List[Card]:
        pass

    @abstractmethod
    def find_similar_cards(
        self, front: str, owner_id: str, similarity_threshold: float = 0.8
    ) -> List[Card]:
        pass

    @abstractmethod
    def find_duplicates(self, card: Card, owner_id: str) -> List[Card]:
        pass

    @abstractmethod
    def find_due(
        self,
        owner_id: str,
        deck_id: Optional[uuid.UUID] = None,
        due_before: Optional[datetime] = None,
    ) -> List[Card]:
        """Due cards (`due_at <= due_before`, default now) for an owner, optionally limited to one deck."""
        pass

    @abstractmethod
    def update(self, card: Card) -> Card:
        """Update a card (the filter embeds `_id` + `card.owner_id`)."""
        pass

    @abstractmethod
    def delete(self, card_id: uuid.UUID, owner_id: str) -> bool:
        """Soft delete — sets `deleted_at`, no physical removal."""
        pass

    @abstractmethod
    def delete_by_deck_id(self, deck_id: uuid.UUID, owner_id: str) -> int:
        """Soft delete every card in the deck — cascades from `DeckRepository.delete()`."""
        pass

    @abstractmethod
    def count(self, owner_id: str) -> int:
        pass

    @abstractmethod
    def count_by_deck_id(self, deck_id: uuid.UUID, owner_id: str) -> int:
        pass

    @abstractmethod
    def exists(self, card_id: uuid.UUID, owner_id: str) -> bool:
        pass

    @abstractmethod
    def exists_by_front(
        self, front: str, owner_id: str, deck_id: Optional[uuid.UUID] = None
    ) -> bool:
        pass

    @abstractmethod
    def purge_soft_deleted(self, older_than: datetime) -> int:
        """Physically remove cards whose `deleted_at` is older than `older_than` (purge job)."""
        pass
