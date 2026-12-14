"""
Redis registry for Anki exports.

Two keys per export, both in Django's Redis cache:

- `export:by-id:{export_id}` → `{owner_id, deck_id, content_hash, status, s3_key}`.
  Created when the export is **triggered**, so ownership can be checked while
  still `pending`, and an unknown/expired id simply does not exist (status 404).
- `export:by-content:{owner_id}:{deck_id}:{content_hash}` → `export_id`. Content
  cache index **and** lock against duplicate generation (`cache.add` is an
  atomic SET NX). `owner_id` is part of the key, so nothing is ever shared
  between tenants.

TTLs come from `settings.EXPORT_*_TTL_SECONDS`, read on every call.
"""

import uuid
from dataclasses import dataclass
from enum import Enum
from typing import Optional

from django.conf import settings
from django.core.cache import cache

from .exceptions import ExportRegistrationError

PENDING = "pending"
COMPLETED = "completed"
FAILED = "failed"


class ExportOutcome(Enum):
    MISS = "miss"  # nothing cached or in progress: enqueue the task
    IN_PROGRESS = "in_progress"  # same export already running: reuse its id
    HIT = "hit"  # already done for this content: nothing to generate


@dataclass(frozen=True)
class StartResult:
    outcome: ExportOutcome
    export_id: str


def by_id_key(export_id: str) -> str:
    return f"export:by-id:{export_id}"


def by_content_key(owner_id: str, deck_id: str, content_hash: str) -> str:
    return f"export:by-content:{owner_id}:{deck_id}:{content_hash}"


def _content_key_of(record: dict) -> str:
    return by_content_key(record["owner_id"], record["deck_id"], record["content_hash"])


def get_record(export_id: str) -> Optional[dict]:
    return cache.get(by_id_key(export_id))


def start_export(owner_id: str, deck_id: str, content_hash: str) -> StartResult:
    """
    Register a new export or reuse the existing one for the same content.

    The `by-id` record is written before the content pointer, so whoever reads
    the pointer always finds the record. If the `SET NX` loses the race, the
    freshly created record is discarded and the existing id is returned.
    """
    ttl = settings.EXPORT_PENDING_TTL_SECONDS
    export_id = str(uuid.uuid4())
    cache.set(
        by_id_key(export_id),
        {
            "owner_id": owner_id,
            "deck_id": deck_id,
            "content_hash": content_hash,
            "status": PENDING,
            "s3_key": None,
        },
        ttl,
    )
    content_key = by_content_key(owner_id, deck_id, content_hash)

    for _ in range(3):
        if cache.add(content_key, export_id, ttl):
            return StartResult(ExportOutcome.MISS, export_id)

        existing_id = cache.get(content_key)
        existing = get_record(existing_id) if existing_id else None
        if existing is None or existing["status"] == FAILED:
            # orphan pointer (the record expired first): release it and retry
            cache.delete(content_key)
            continue

        cache.delete(by_id_key(export_id))
        outcome = (
            ExportOutcome.HIT
            if existing["status"] == COMPLETED
            else ExportOutcome.IN_PROGRESS
        )
        return StartResult(outcome, existing_id)

    cache.delete(by_id_key(export_id))
    raise ExportRegistrationError(
        "could not register the export: content index kept changing"
    )


def touch_pending(export_id: str) -> bool:
    """Refresh the `pending` TTL (record and pointer) when the task starts.
    `False` if the record already expired while waiting in the queue."""
    record = get_record(export_id)
    if record is None:
        return False
    ttl = settings.EXPORT_PENDING_TTL_SECONDS
    cache.touch(by_id_key(export_id), ttl)
    cache.touch(_content_key_of(record), ttl)
    return True


def mark_completed(export_id: str, s3_key: str) -> bool:
    record = get_record(export_id)
    if record is None:
        return False
    ttl = settings.EXPORT_COMPLETED_TTL_SECONDS
    cache.set(
        by_id_key(export_id), {**record, "status": COMPLETED, "s3_key": s3_key}, ttl
    )
    cache.touch(_content_key_of(record), ttl)
    return True


def mark_failed(export_id: str) -> bool:
    """Mark as failed and release the content pointer (only if it still
    belongs to this export), so a new attempt can be enqueued."""
    record = get_record(export_id)
    if record is None:
        return False
    cache.set(
        by_id_key(export_id),
        {**record, "status": FAILED},
        settings.EXPORT_FAILED_TTL_SECONDS,
    )
    content_key = _content_key_of(record)
    if cache.get(content_key) == export_id:
        cache.delete(content_key)
    return True
