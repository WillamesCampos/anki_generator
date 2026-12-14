"""
ICardReviewRepository interface - persistence operations for
CardReview (one document per review event; see the "Architecture
decisions" section in PRD.md).
"""

import uuid
from abc import ABC, abstractmethod
from typing import Any, Dict, List
from ..entities.card_review import CardReview


class ICardReviewRepository(ABC):
    """CardReview repository interface."""

    @abstractmethod
    def save(self, review: CardReview) -> CardReview:
        pass

    @abstractmethod
    def find_by_card_id(self, card_id: uuid.UUID, owner_id: str) -> List[CardReview]:
        pass

    @abstractmethod
    def find_by_owner(self, owner_id: str, limit: int = 100) -> List[CardReview]:
        """The owner's reviews, newest first — feeds the home page (last studied deck, statistics chart)."""
        pass

    @abstractmethod
    def get_deck_statistics(self, owner_id: str, deck_id: uuid.UUID) -> Dict[str, Any]:
        """Aggregate an active deck's historical distribution and today's reviews."""
        pass
