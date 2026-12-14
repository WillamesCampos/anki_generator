"""
Purge of soft-deleted records.

Runs daily via
`CELERY_BEAT_SCHEDULE` (`core/settings/base.py`), removendo fisicamente
`Deck`/`Card`/`Category` records whose `deleted_at` is past the 7-day
retention window. No retry/DLQ needed: it is idempotent by nature (running
again over already-purged records simply finds nothing to delete).
"""

import logging
from datetime import datetime, timedelta, timezone

from celery import shared_task
from django.conf import settings

from core.service_clients import call_document_generator

from .infrastructure import export_records, export_storage
from .infrastructure.repositories.card_repository import CardRepository
from .infrastructure.repositories.category_repository import CategoryRepository
from .infrastructure.repositories.deck_repository import DeckRepository

RETENTION_DAYS = 7

logger = logging.getLogger(__name__)


@shared_task(name="apps.decks.tasks.purge_soft_deleted")
def purge_soft_deleted() -> dict:
    """
    Physically remove `Deck`/`Card`/`Category` records soft-deleted more
    than `RETENTION_DAYS` days ago. Each collection is purged independently
    — no cascade needed here, because the Deck→Card cascade already
    happened at deletion time (`deleted_at` set on both at once), so both
    cross the retention window together.
    """
    cutoff = datetime.now(timezone.utc) - timedelta(days=RETENTION_DAYS)

    decks_purged = DeckRepository().purge_soft_deleted(cutoff)
    cards_purged = CardRepository().purge_soft_deleted(cutoff)
    categories_purged = CategoryRepository().purge_soft_deleted(cutoff)

    result = {
        "decks_purged": decks_purged,
        "cards_purged": cards_purged,
        "categories_purged": categories_purged,
    }
    logger.info("purge_soft_deleted finished: %s", result)

    return result


@shared_task(
    name="apps.decks.tasks.export_deck",
    soft_time_limit=settings.EXPORT_TASK_SOFT_TIME_LIMIT,
    time_limit=settings.EXPORT_TASK_TIME_LIMIT,
)
def export_deck_task(
    export_id: str, owner_id: str, deck_id: str, content_hash: str, payload: dict
) -> dict:
    """
    Generate a deck's `.apkg` in `document-generator` and store it in S3.

    Receives the payload **snapshot** (built on `POST`) and never rereads
    Mongo: if the deck is edited while the task waits in the queue, the file
    stored under `content_hash` is still exactly what the hash describes.
    Any failure (network, HTTP, S3, time limit) becomes `failed` in the Redis
    record and frees the content for a new attempt — the task never
    propagates the exception to Celery; the status is the error channel.
    """
    if not export_records.touch_pending(export_id):
        # the record expired while the task waited in the queue: nothing to do
        logger.warning("export %s expired before starting; skipping", export_id)
        return {"export_id": export_id, "status": "expired"}

    try:
        response = call_document_generator(
            "POST",
            "/decks/export",
            json=payload,
            timeout=(
                settings.DOCUMENT_GENERATOR_EXPORT_CONNECT_TIMEOUT,
                settings.DOCUMENT_GENERATOR_EXPORT_READ_TIMEOUT,
            ),
        )
        response.raise_for_status()

        key = export_storage.export_key(owner_id, deck_id, content_hash)
        export_storage.upload_apkg(key, response.content)
    except Exception:
        logger.exception("export %s falhou", export_id)
        export_records.mark_failed(export_id)
        return {"export_id": export_id, "status": export_records.FAILED}

    export_records.mark_completed(export_id, key)
    logger.info("export %s completed (%s)", export_id, key)
    return {"export_id": export_id, "status": export_records.COMPLETED}
