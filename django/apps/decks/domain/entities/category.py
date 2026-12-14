"""
Category entity - groups decks by category.

It did not exist in the original prototype's domain — created from scratch
following the same pattern as `Deck`/`Card`
(dataclass + required owner_id from the first field; see the
"Architecture decisions" section in PRD.md).
"""

import uuid
from datetime import datetime, timezone
from typing import Optional
from dataclasses import dataclass, field
from ..exceptions import DomainValidationError


@dataclass
class Category:
    """
    The Category entity groups decks for organization.
    """

    name: str
    owner_id: str

    id: uuid.UUID = field(default_factory=uuid.uuid4)

    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))

    # Audit — who created/last changed it, filled by the serializer from the
    # authenticated request, never accepted from the client.
    created_by: Optional[str] = None
    updated_by: Optional[str] = None

    # Lifecycle — timestamp-based soft delete. Unlike the Deck→Card cascade,
    # deleting a category does NOT cascade to the decks referencing it —
    # they are unlinked (Deck.category_id = None) by the
    # repository/view, not by the Category entity itself (see the
    # "Architecture decisions" section in PRD.md).
    deleted_at: Optional[datetime] = None

    def __post_init__(self):
        self._validate_category()

    def _validate_category(self) -> None:
        if not self.name or not self.name.strip():
            raise DomainValidationError("Category name cannot be empty")

        if not self.owner_id or not str(self.owner_id).strip():
            raise DomainValidationError("owner_id cannot be empty")

        self.name = self.name.strip()

    def rename(self, new_name: str) -> None:
        if not new_name or not new_name.strip():
            raise DomainValidationError("Category name cannot be empty")

        self.name = new_name.strip()
        self.updated_at = datetime.now(timezone.utc)

    def soft_delete(self) -> None:
        """Mark the category as deleted (soft delete) — it is not physically removed."""
        self.deleted_at = datetime.now(timezone.utc)
        self.updated_at = self.deleted_at

    def to_dict(self) -> dict:
        return {
            "id": str(self.id),
            "name": self.name,
            "owner_id": self.owner_id,
            "created_at": self.created_at.isoformat(),
            "updated_at": self.updated_at.isoformat(),
            "created_by": self.created_by,
            "updated_by": self.updated_by,
            "deleted_at": self.deleted_at.isoformat() if self.deleted_at else None,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "Category":
        return cls(
            id=uuid.UUID(data["id"]),
            name=data["name"],
            owner_id=data["owner_id"],
            created_at=datetime.fromisoformat(data["created_at"]),
            updated_at=datetime.fromisoformat(data["updated_at"]),
            created_by=data.get("created_by"),
            updated_by=data.get("updated_by"),
            deleted_at=(
                datetime.fromisoformat(data["deleted_at"])
                if data.get("deleted_at")
                else None
            ),
        )

    def __str__(self) -> str:
        return f"Category(id={self.id}, name='{self.name}')"

    def __repr__(self) -> str:
        return f"Category(id={self.id}, name='{self.name}', owner_id={self.owner_id})"
