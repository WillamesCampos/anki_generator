"""
Repository Interfaces

Repositories define data-access contracts, following the dependency
inversion principle. The domain defines the interfaces and the infrastructure
implements them.

Repository characteristics:
- Pure abstractions (no implementation)
- Well-defined contracts
- Technology-agnostic
- Focused on business operations
"""

from .icard_repository import ICardRepository
from .ideck_repository import IDeckRepository
from .icategory_repository import ICategoryRepository
from .icard_review_repository import ICardReviewRepository
from .igeneration_session_repository import IGenerationSessionRepository

__all__ = [
    "ICardRepository",
    "IDeckRepository",
    "ICategoryRepository",
    "ICardReviewRepository",
    "IGenerationSessionRepository",
]
