"""
ICategoryRepository interface - persistence operations for Category

Same mandatory owner_id pattern as the other repositories (see the
"Architecture decisions" section in PRD.md).
"""

import uuid
from abc import ABC, abstractmethod
from datetime import datetime
from typing import List, Optional
from ..entities.category import Category


class ICategoryRepository(ABC):
    """Category repository interface."""

    @abstractmethod
    def save(self, category: Category) -> Category:
        pass

    @abstractmethod
    def find_by_id(self, category_id: uuid.UUID, owner_id: str) -> Optional[Category]:
        pass

    @abstractmethod
    def find_all(self, owner_id: str) -> List[Category]:
        pass

    @abstractmethod
    def update(self, category: Category) -> Category:
        pass

    @abstractmethod
    def delete(self, category_id: uuid.UUID, owner_id: str) -> bool:
        """Soft delete — sets `deleted_at` and unlinks (does not cascade to) the decks referencing it."""
        pass

    @abstractmethod
    def exists(self, category_id: uuid.UUID, owner_id: str) -> bool:
        pass

    @abstractmethod
    def purge_soft_deleted(self, older_than: datetime) -> int:
        """Physically remove categories whose `deleted_at` is older than `older_than` (purge job)."""
        pass
