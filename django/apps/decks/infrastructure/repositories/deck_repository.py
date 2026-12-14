"""
MongoDB implementation of DeckRepository

Implements the IDeckRepository interface on MongoDB, via pymongo
(synchronous). Every read/write requires `owner_id` and embeds that filter
directly in the query (see the "Architecture decisions" section in
PRD.md).
"""

import uuid
from datetime import datetime, timezone
from typing import List, Optional
from pymongo.collection import Collection
from pymongo.errors import DuplicateKeyError, OperationFailure
from bson import ObjectId

from apps.decks.domain.entities.deck import Deck
from apps.decks.domain.repositories.ideck_repository import IDeckRepository
from apps.decks.infrastructure.exceptions import DeckNotFoundError, RepositoryError
from apps.decks.infrastructure.mongodb_connection import ensure_mongodb_connection
from apps.decks.infrastructure.schemas import DeckSchema, base_filter, uuid_to_object_id


class DeckRepository(IDeckRepository):
    """MongoDB implementation of DeckRepository."""

    def __init__(self):
        self._collection_name = "decks"

    def _get_collection(self) -> Collection:
        try:
            mongodb_manager = ensure_mongodb_connection()
            return mongodb_manager.get_collection(self._collection_name)
        except Exception as e:
            raise RepositoryError(f"Failed to get MongoDB collection: {e}")

    def save(self, deck: Deck) -> Deck:
        try:
            collection = self._get_collection()
            deck_data = deck.to_dict()
            document = DeckSchema.to_document(deck_data)

            result = collection.insert_one(document)
            deck.id = uuid.UUID(int=int(str(result.inserted_id), 16))

            return deck

        except DuplicateKeyError as e:
            raise RepositoryError(f"Deck with duplicate key: {e}")
        except Exception as e:
            raise RepositoryError(f"Failed to save deck: {e}")

    def find_by_id(self, deck_id: uuid.UUID, owner_id: str) -> Optional[Deck]:
        try:
            collection = self._get_collection()
            document = collection.find_one(
                {
                    "_id": uuid_to_object_id(deck_id),
                    **base_filter(owner_id),
                }
            )

            if document is None:
                return None

            deck_data = DeckSchema.from_document(document)
            return Deck.from_dict(deck_data)

        except Exception as e:
            raise RepositoryError(f"Failed to find deck by ID: {e}")

    def find_by_title(self, title: str, owner_id: str) -> List[Deck]:
        try:
            collection = self._get_collection()

            cursor = collection.find(
                {
                    "title": {"$regex": title, "$options": "i"},
                    **base_filter(owner_id),
                }
            )
            documents = list(cursor)

            return [Deck.from_dict(DeckSchema.from_document(doc)) for doc in documents]

        except Exception as e:
            raise RepositoryError(f"Failed to find decks by title: {e}")

    def find_all(self, owner_id: str, skip: int = 0, limit: int = 100) -> List[Deck]:
        try:
            collection = self._get_collection()
            cursor = (
                collection.find(base_filter(owner_id))
                .skip(skip)
                .limit(limit)
                .sort("created_at", -1)
            )
            documents = list(cursor)

            return [Deck.from_dict(DeckSchema.from_document(doc)) for doc in documents]

        except Exception as e:
            raise RepositoryError(f"Failed to find all decks: {e}")

    def update(self, deck: Deck) -> Deck:
        try:
            collection = self._get_collection()
            deck_data = deck.to_dict()
            document = DeckSchema.to_document(deck_data)
            document.pop("_id", None)

            result = collection.replace_one(
                {"_id": uuid_to_object_id(deck.id), **base_filter(deck.owner_id)},
                document,
            )

            if result.matched_count == 0:
                raise DeckNotFoundError(f"Deck with ID {deck.id} not found")

            return deck

        except DeckNotFoundError:
            raise
        except Exception as e:
            raise RepositoryError(f"Failed to update deck: {e}")

    def delete(self, deck_id: uuid.UUID, owner_id: str) -> bool:
        """Soft delete — sets `deleted_at` and cascades to the deck's cards."""
        try:
            collection = self._get_collection()
            now = datetime.now(timezone.utc)

            result = collection.update_one(
                {"_id": uuid_to_object_id(deck_id), **base_filter(owner_id)},
                {"$set": {"deleted_at": now, "updated_at": now}},
            )

            if result.matched_count > 0:
                from apps.decks.infrastructure.repositories.card_repository import (
                    CardRepository,
                )

                card_repository = CardRepository()
                card_repository.delete_by_deck_id(deck_id, owner_id)

                return True

            return False

        except Exception as e:
            raise RepositoryError(f"Failed to delete deck: {e}")

    def unlink_category(self, category_id: uuid.UUID, owner_id: str) -> int:
        """Clear `category_id` on every deck referencing this category — called by `CategoryRepository.delete()`; it does not cascade the deletion to the deck itself."""
        try:
            collection = self._get_collection()
            now = datetime.now(timezone.utc)

            result = collection.update_many(
                {"category_id": uuid_to_object_id(category_id), "owner_id": owner_id},
                {"$set": {"category_id": None, "updated_at": now}},
            )

            return result.modified_count

        except Exception as e:
            raise RepositoryError(f"Failed to unlink category from decks: {e}")

    def count(self, owner_id: str) -> int:
        try:
            collection = self._get_collection()
            return collection.count_documents(base_filter(owner_id))

        except Exception as e:
            raise RepositoryError(f"Failed to count decks: {e}")

    def exists(self, deck_id: uuid.UUID, owner_id: str) -> bool:
        try:
            collection = self._get_collection()
            count = collection.count_documents(
                {
                    "_id": uuid_to_object_id(deck_id),
                    **base_filter(owner_id),
                }
            )
            return count > 0

        except Exception as e:
            raise RepositoryError(f"Failed to check if deck exists: {e}")

    def exists_by_title(self, title: str, owner_id: str) -> bool:
        try:
            collection = self._get_collection()

            query = {
                "title": {"$regex": f"^{title}$", "$options": "i"},
                **base_filter(owner_id),
            }

            count = collection.count_documents(query)
            return count > 0

        except Exception as e:
            raise RepositoryError(f"Failed to check if title exists: {e}")

    def purge_soft_deleted(self, older_than: datetime) -> int:
        """Physically remove decks whose `deleted_at` is older than `older_than` — not scoped by `owner_id` (the maintenance job sweeps every owner)."""
        try:
            collection = self._get_collection()
            result = collection.delete_many(
                {"deleted_at": {"$ne": None, "$lt": older_than}}
            )
            return result.deleted_count

        except Exception as e:
            raise RepositoryError(f"Failed to purge soft-deleted decks: {e}")
