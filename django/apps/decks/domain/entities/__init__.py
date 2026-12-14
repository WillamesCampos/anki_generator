"""
Domain Entities

Entities are objects with a unique identity and a lifecycle.
They represent the core domain concepts and hold the business rules.

Entity characteristics:
- Unique identity (ID)
- Mutable (can change)
- Invariants (always in a valid state)
- Domain-specific behavior
"""

from .card import Card
from .deck import Deck
from .category import Category
from .card_review import CardReview
from .generation_session import GenerationSession, GenerationStatus

__all__ = [
    "Card",
    "Deck",
    "Category",
    "CardReview",
    "GenerationSession",
    "GenerationStatus",
]
