"""
Repository implementations

This module holds the concrete MongoDB repository implementations.
Each repository implements its domain interface.

Available implementations:
- CardRepository: MongoDB implementation of ICardRepository
- DeckRepository: MongoDB implementation of IDeckRepository
- GenerationSessionRepository: MongoDB implementation of IGenerationSessionRepository
"""

from .card_repository import CardRepository
from .deck_repository import DeckRepository
from .category_repository import CategoryRepository
from .card_review_repository import CardReviewRepository
from .generation_session_repository import GenerationSessionRepository
from ..exceptions import (
    CardNotFoundError,
    CategoryNotFoundError,
    DeckNotFoundError,
    RepositoryError,
    SessionNotFoundError,
)

__all__ = [
    "CardRepository",
    "DeckRepository",
    "CategoryRepository",
    "CardReviewRepository",
    "GenerationSessionRepository",
    "RepositoryError",
    "CardNotFoundError",
    "DeckNotFoundError",
    "CategoryNotFoundError",
    "SessionNotFoundError",
]
