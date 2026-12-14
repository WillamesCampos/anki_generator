"""
IDeckRepository interface - persistence operations for Decks

Every read/write that locates a deck by ID or any other filter requires
`owner_id` as a mandatory parameter, embedded directly in the query
filter (see the "Architecture decisions" section in PRD.md).
"""

import uuid
from abc import ABC, abstractmethod
from datetime import datetime
from typing import List, Optional
from ..entities.deck import Deck


class IDeckRepository(ABC):
    """Deck repository interface."""

    @abstractmethod
    def save(self, deck: Deck) -> Deck:
        """Save a deck (owner_id is already embedded in the entity)."""
        pass

    @abstractmethod
    def find_by_id(self, deck_id: uuid.UUID, owner_id: str) -> Optional[Deck]:
        pass

    @abstractmethod
    def find_by_title(self, title: str, owner_id: str) -> List[Deck]:
        pass

    @abstractmethod
    def find_all(self, owner_id: str, skip: int = 0, limit: int = 100) -> List[Deck]:
        pass

    @abstractmethod
    def update(self, deck: Deck) -> Deck:
        """Update a deck (the filter embeds `_id` + `deck.owner_id`)."""
        pass

    @abstractmethod
    def delete(self, deck_id: uuid.UUID, owner_id: str) -> bool:
        """Soft delete — sets `deleted_at` and cascades to the deck's cards."""
        pass

    @abstractmethod
    def unlink_category(self, category_id: uuid.UUID, owner_id: str) -> int:
        """Clear `category_id` on every deck referencing this category."""
        pass

    @abstractmethod
    def count(self, owner_id: str) -> int:
        pass

    @abstractmethod
    def exists(self, deck_id: uuid.UUID, owner_id: str) -> bool:
        pass

    @abstractmethod
    def exists_by_title(self, title: str, owner_id: str) -> bool:
        pass

    @abstractmethod
    def purge_soft_deleted(self, older_than: datetime) -> int:
        """Physically remove decks whose `deleted_at` is older than `older_than` (purge job)."""
        pass
