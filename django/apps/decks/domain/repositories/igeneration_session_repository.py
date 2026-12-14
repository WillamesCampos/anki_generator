"""
IGenerationSessionRepository interface - persistence operations for GenerationSessions

This interface defines every operation needed to persist and load
generation sessions from the database.
"""

import uuid
from abc import ABC, abstractmethod
from typing import List, Optional
from ..entities.generation_session import GenerationSession, GenerationStatus


class IGenerationSessionRepository(ABC):
    """
    GenerationSession repository interface.

    Defines every persistence operation the GenerationSession entity needs.
    """

    @abstractmethod
    def save(self, session: GenerationSession) -> GenerationSession:
        """
        Save a generation session to the database.

        Args:
            session: Session to save

        Returns:
            The saved session (with a generated ID if new)

        Raises:
            RepositoryError: If persistence fails
        """
        pass

    @abstractmethod
    def find_by_id(
        self, session_id: uuid.UUID, owner_id: str
    ) -> Optional[GenerationSession]:
        """
        Find a session by ID. `owner_id` is passed on to `CardRepository`
        when loading `generated_cards`, since every `Card` access requires
        an owner_id; `GenerationSession` itself still has no owner field of
        its own.

        Args:
            session_id: Session ID
            owner_id: owner of the associated deck's cards

        Returns:
            The session if found, None otherwise

        Raises:
            RepositoryError: If the query fails
        """
        pass

    @abstractmethod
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
        pass

    @abstractmethod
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
        pass

    @abstractmethod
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
        pass

    @abstractmethod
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
        pass

    @abstractmethod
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
        pass

    @abstractmethod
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
        pass

    @abstractmethod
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
        pass

    @abstractmethod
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
        pass

    @abstractmethod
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
        pass

    @abstractmethod
    def count(self) -> int:
        """
        Count all sessions in the database.

        Returns:
            Total number of sessions

        Raises:
            RepositoryError: If the count fails
        """
        pass

    @abstractmethod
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
        pass

    @abstractmethod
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
        pass

    @abstractmethod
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
        pass

    @abstractmethod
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
        pass
