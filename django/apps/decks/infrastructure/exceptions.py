"""
Infrastructure-layer (Mongo) exceptions. `RepositoryError` and the
"not found" exceptions used to live loose inside `card_repository.py`,
with every other repository module importing them as if it were a
shared module — odd layering (infra importing from a sibling infra
module). They now live here, in one place, all descending from
`AppError` (core/exceptions.py).
"""

from core.exceptions import AppError


class InfrastructureError(AppError):
    """Base for any infrastructure-layer failure (Mongo, etc.)."""

    code = "infrastructure_error"


class RepositoryError(InfrastructureError):
    """Generic persistence/query failure in a Mongo repository."""

    code = "repository_error"


class CardNotFoundError(RepositoryError):
    code = "card_not_found"


class DeckNotFoundError(RepositoryError):
    code = "deck_not_found"


class CategoryNotFoundError(RepositoryError):
    code = "category_not_found"


class SessionNotFoundError(RepositoryError):
    code = "session_not_found"


class ExportRegistrationError(InfrastructureError):
    """Could not register the export in Redis (content index changing under
    concurrency)."""

    code = "export_registration_failed"


class MongoNotConnectedError(InfrastructureError):
    """An operation was attempted before `MongoDBConnectionManager.connect()`."""

    code = "mongodb_not_connected"


class MongoConfigError(InfrastructureError):
    """Invalid `MongoDBConfig` (host/port/pool size out of range)."""

    code = "mongodb_invalid_config"
