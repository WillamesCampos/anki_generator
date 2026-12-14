"""
Domain - Business Rules Layer

This is the most important DDD layer: it holds all business rules.
It is independent of technical details such as databases, APIs, etc.

Structure:
- entities/: Entities with a unique identity
- value_objects/: Immutable value objects
- repositories/: Data-access interfaces
- services/: Domain services for complex rules
"""

from .entities import Card, Deck, GenerationSession, GenerationStatus
from .value_objects import Word, Translation, AudioPath

__all__ = [
    # Entities
    "Card",
    "Deck",
    "GenerationSession",
    "GenerationStatus",
    # Value Objects
    "Word",
    "Translation",
    "AudioPath",
]
