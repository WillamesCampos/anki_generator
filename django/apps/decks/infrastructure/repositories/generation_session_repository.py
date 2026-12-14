"""
MongoDB implementation of GenerationSessionRepository

Implements the IGenerationSessionRepository interface on MongoDB, via
pymongo (synchronous). Implements every operation defined in the
interface.
"""

import uuid
from typing import List, Optional
from datetime import datetime, timedelta, timezone
from pymongo.collection import Collection
from pymongo.errors import DuplicateKeyError, OperationFailure
from bson import ObjectId

from apps.decks.domain.entities.generation_session import (
    GenerationSession,
    GenerationStatus,
)
from apps.decks.domain.repositories.igeneration_session_repository import (
    IGenerationSessionRepository,
)
from apps.decks.infrastructure.exceptions import RepositoryError, SessionNotFoundError
from apps.decks.infrastructure.mongodb_connection import ensure_mongodb_connection
from apps.decks.infrastructure.schemas import GenerationSessionSchema, uuid_to_object_id


class GenerationSessionRepository(IGenerationSessionRepository):
    """
    MongoDB implementation of GenerationSessionRepository.

    Implements every operation of the IGenerationSessionRepository interface
    on MongoDB.
    """

    def __init__(self):
        """
        Initialize the repository.
        """
        self._collection_name = "generation_sessions"

    def _get_collection(self) -> Collection:
        """
        Return the MongoDB collection.

        Returns:
            Collection MongoDB

        Raises:
            RepositoryError: If the connection cannot be established
        """
        try:
            mongodb_manager = ensure_mongodb_connection()
            return mongodb_manager.get_collection(self._collection_name)
        except Exception as e:
            raise RepositoryError(f"Failed to get MongoDB collection: {e}")

    def save(self, session: GenerationSession) -> GenerationSession:
        """
        Save a generation session to the database.

        Args:
            session: Session to save

        Returns:
            The saved session

        Raises:
            RepositoryError: If persistence fails
        """
        try:
            collection = self._get_collection()
            session_data = session.to_dict()
            document = GenerationSessionSchema.to_document(session_data)

            # Insert the document
            result = collection.insert_one(document)

            # Update the session ID with the generated ObjectId
            session.id = uuid.UUID(int=int(str(result.inserted_id), 16))

            return session

        except DuplicateKeyError as e:
            raise RepositoryError(f"Session with duplicate key: {e}")
        except Exception as e:
            raise RepositoryError(f"Failed to save session: {e}")

    def find_by_id(
        self, session_id: uuid.UUID, owner_id: str
    ) -> Optional[GenerationSession]:
        """
        Find a session by ID.

        Args:
            session_id: Session ID
            owner_id: owner of the associated deck's cards (see the docstring
                on the IGenerationSessionRepository interface)

        Returns:
            The session if found, None otherwise

        Raises:
            RepositoryError: If the query fails
        """
        try:
            collection = self._get_collection()
            document = collection.find_one({"_id": uuid_to_object_id(session_id)})

            if document is None:
                return None

            session_data = GenerationSessionSchema.from_document(document)
            session = GenerationSession.from_dict(session_data)

            # Load the session's generated cards
            from apps.decks.infrastructure.repositories.card_repository import (
                CardRepository,
            )

            card_repository = CardRepository()
            cards = card_repository.find_by_deck_id(session.deck_id, owner_id)
            session.generated_cards = cards

            return session

        except Exception as e:
            raise RepositoryError(f"Failed to find session by ID: {e}")

    def find_by_deck_id(self, deck_id: uuid.UUID) -> List[GenerationSession]:
        """
        Find every session of a deck.

        Args:
            deck_id: Deck ID

        Returns:
            The deck's sessions

        Raises:
            RepositoryError: If the query fails
        """
        try:
            collection = self._get_collection()
            cursor = collection.find({"deck_id": uuid_to_object_id(deck_id)}).sort(
                "created_at", -1
            )
            documents = list(cursor)

            sessions = []
            for document in documents:
                session_data = GenerationSessionSchema.from_document(document)
                session = GenerationSession.from_dict(session_data)
                sessions.append(session)

            return sessions

        except Exception as e:
            raise RepositoryError(f"Failed to find sessions by deck ID: {e}")

    def find_by_status(self, status: GenerationStatus) -> List[GenerationSession]:
        """
        Find sessions by status.

        Args:
            status: Session status

        Returns:
            Sessions with the given status

        Raises:
            RepositoryError: If the query fails
        """
        try:
            collection = self._get_collection()
            cursor = collection.find({"status": status.value}).sort("created_at", -1)
            documents = list(cursor)

            sessions = []
            for document in documents:
                session_data = GenerationSessionSchema.from_document(document)
                session = GenerationSession.from_dict(session_data)
                sessions.append(session)

            return sessions

        except Exception as e:
            raise RepositoryError(f"Failed to find sessions by status: {e}")

    def find_by_context(self, context: str) -> List[GenerationSession]:
        """
        Find sessions by context.

        Args:
            context: Context to search for

        Returns:
            Sessions using the context

        Raises:
            RepositoryError: If the query fails
        """
        try:
            collection = self._get_collection()
            cursor = collection.find({"context": context}).sort("created_at", -1)
            documents = list(cursor)

            sessions = []
            for document in documents:
                session_data = GenerationSessionSchema.from_document(document)
                session = GenerationSession.from_dict(session_data)
                sessions.append(session)

            return sessions

        except Exception as e:
            raise RepositoryError(f"Failed to find sessions by context: {e}")

    def find_active_sessions(
        self, deck_id: Optional[uuid.UUID] = None
    ) -> List[GenerationSession]:
        """
        Find active (unfinished) sessions.

        Args:
            deck_id: Deck ID (optional, to filter by deck)

        Returns:
            Active sessions

        Raises:
            RepositoryError: If the query fails
        """
        try:
            collection = self._get_collection()

            active_statuses = [
                GenerationStatus.PENDING.value,
                GenerationStatus.IN_PROGRESS.value,
            ]

            query = {"status": {"$in": active_statuses}}
            if deck_id:
                query["deck_id"] = uuid_to_object_id(deck_id)

            cursor = collection.find(query).sort("created_at", -1)
            documents = list(cursor)

            sessions = []
            for document in documents:
                session_data = GenerationSessionSchema.from_document(document)
                session = GenerationSession.from_dict(session_data)
                sessions.append(session)

            return sessions

        except Exception as e:
            raise RepositoryError(f"Failed to find active sessions: {e}")

    def find_finished_sessions(
        self, deck_id: Optional[uuid.UUID] = None
    ) -> List[GenerationSession]:
        """
        Find finished sessions (completed, failed or cancelled).

        Args:
            deck_id: Deck ID (optional, to filter by deck)

        Returns:
            Finished sessions

        Raises:
            RepositoryError: If the query fails
        """
        try:
            collection = self._get_collection()

            finished_statuses = [
                GenerationStatus.COMPLETED.value,
                GenerationStatus.FAILED.value,
                GenerationStatus.CANCELLED.value,
            ]

            query = {"status": {"$in": finished_statuses}}
            if deck_id:
                query["deck_id"] = uuid_to_object_id(deck_id)

            cursor = collection.find(query).sort("created_at", -1)
            documents = list(cursor)

            sessions = []
            for document in documents:
                session_data = GenerationSessionSchema.from_document(document)
                session = GenerationSession.from_dict(session_data)
                sessions.append(session)

            return sessions

        except Exception as e:
            raise RepositoryError(f"Failed to find finished sessions: {e}")

    def find_recent_sessions(
        self, limit: int = 10, deck_id: Optional[uuid.UUID] = None
    ) -> List[GenerationSession]:
        """
        Find the most recent sessions.

        Args:
            limit: Maximum number of sessions to return
            deck_id: Deck ID (optional, to filter by deck)

        Returns:
            Sessions sorted by creation date (newest first)

        Raises:
            RepositoryError: If the query fails
        """
        try:
            collection = self._get_collection()

            query = {}
            if deck_id:
                query["deck_id"] = uuid_to_object_id(deck_id)

            cursor = collection.find(query).sort("created_at", -1).limit(limit)
            documents = list(cursor)

            sessions = []
            for document in documents:
                session_data = GenerationSessionSchema.from_document(document)
                session = GenerationSession.from_dict(session_data)
                sessions.append(session)

            return sessions

        except Exception as e:
            raise RepositoryError(f"Failed to find recent sessions: {e}")

    def update(self, session: GenerationSession) -> GenerationSession:
        """
        Update an existing session.

        Args:
            session: Session with updated data

        Returns:
            The updated session

        Raises:
            RepositoryError: If the update fails
            SessionNotFoundError: If the session does not exist
        """
        try:
            collection = self._get_collection()
            session_data = session.to_dict()
            document = GenerationSessionSchema.to_document(session_data)

            # Drop _id from the document for the update
            document.pop("_id", None)

            result = collection.replace_one(
                {"_id": uuid_to_object_id(session.id)}, document
            )

            if result.matched_count == 0:
                raise SessionNotFoundError(f"Session with ID {session.id} not found")

            return session

        except SessionNotFoundError:
            raise
        except Exception as e:
            raise RepositoryError(f"Failed to update session: {e}")

    def delete(self, session_id: uuid.UUID) -> bool:
        """
        Remove a session from the database.

        Args:
            session_id: ID of the session to remove

        Returns:
            True if the session was removed, False if it was not found

        Raises:
            RepositoryError: If the removal fails
        """
        try:
            collection = self._get_collection()
            result = collection.delete_one({"_id": uuid_to_object_id(session_id)})

            return result.deleted_count > 0

        except Exception as e:
            raise RepositoryError(f"Failed to delete session: {e}")

    def delete_by_deck_id(self, deck_id: uuid.UUID) -> int:
        """
        Remove every session of a deck.

        Args:
            deck_id: Deck ID

        Returns:
            Number of sessions removed

        Raises:
            RepositoryError: If the removal fails
        """
        try:
            collection = self._get_collection()
            result = collection.delete_many({"deck_id": uuid_to_object_id(deck_id)})

            return result.deleted_count

        except Exception as e:
            raise RepositoryError(f"Failed to delete sessions by deck ID: {e}")

    def count(self) -> int:
        """
        Count all sessions in the database.

        Returns:
            Total number of sessions

        Raises:
            RepositoryError: If the count fails
        """
        try:
            collection = self._get_collection()
            return collection.count_documents({})

        except Exception as e:
            raise RepositoryError(f"Failed to count sessions: {e}")

    def count_by_deck_id(self, deck_id: uuid.UUID) -> int:
        """
        Count a deck's sessions.

        Args:
            deck_id: Deck ID

        Returns:
            Number of sessions in the deck

        Raises:
            RepositoryError: If the count fails
        """
        try:
            collection = self._get_collection()
            return collection.count_documents({"deck_id": uuid_to_object_id(deck_id)})

        except Exception as e:
            raise RepositoryError(f"Failed to count sessions by deck ID: {e}")

    def count_by_status(self, status: GenerationStatus) -> int:
        """
        Count sessions with a given status.

        Args:
            status: Session status

        Returns:
            Number of sessions with that status

        Raises:
            RepositoryError: If the count fails
        """
        try:
            collection = self._get_collection()
            return collection.count_documents({"status": status.value})

        except Exception as e:
            raise RepositoryError(f"Failed to count sessions by status: {e}")

    def exists(self, session_id: uuid.UUID) -> bool:
        """
        Check whether a session exists.

        Args:
            session_id: Session ID

        Returns:
            True if the session exists, False otherwise

        Raises:
            RepositoryError: If the check fails
        """
        try:
            collection = self._get_collection()
            count = collection.count_documents({"_id": uuid_to_object_id(session_id)})
            return count > 0

        except Exception as e:
            raise RepositoryError(f"Failed to check if session exists: {e}")

    def cleanup_old_sessions(self, days_old: int = 30) -> int:
        """
        Remove old sessions (data cleanup).

        Args:
            days_old: Age in days after which a session counts as old

        Returns:
            Number of sessions removed

        Raises:
            RepositoryError: If the cleanup fails
        """
        try:
            collection = self._get_collection()

            # Compute the cutoff date
            cutoff_date = datetime.now(timezone.utc) - timedelta(days=days_old)

            # Remove old sessions that are already finished
            result = collection.delete_many(
                {
                    "created_at": {"$lt": cutoff_date},
                    "status": {
                        "$in": [
                            GenerationStatus.COMPLETED.value,
                            GenerationStatus.FAILED.value,
                            GenerationStatus.CANCELLED.value,
                        ]
                    },
                }
            )

            return result.deleted_count

        except Exception as e:
            raise RepositoryError(f"Failed to cleanup old sessions: {e}")
