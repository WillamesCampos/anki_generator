"""
Deck/card test fixtures. They require a real MongoDB running
(`docker compose up -d mongo`) — the same convention as the rest of the
suite (real Postgres/Redis, never mocked).
"""

import boto3
import pytest
from moto import mock_aws
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import RefreshToken

from apps.accounts.models import User
from apps.decks.infrastructure.mongodb_connection import ensure_mongodb_connection
from apps.decks.infrastructure.schemas import uuid_to_object_id

SEEDED_COLLECTIONS = (
    "cards",
    "decks",
    "categories",
    "card_reviews",
    "generation_sessions",
)


def _clear_collections():
    manager = ensure_mongodb_connection()
    for name in SEEDED_COLLECTIONS:
        collection = manager.get_collection(name)
        collection.delete_many({})


def read_raw_document(collection_name: str, entity_id):
    """Read a document straight from Mongo, bypassing any domain filter
    (e.g. `base_filter`/soft delete) — used to confirm a soft delete wrote
    `deleted_at` without relying on the very filter that hides it from
    normal reads."""
    manager = ensure_mongodb_connection()
    collection = manager.get_collection(collection_name)
    return collection.find_one({"_id": uuid_to_object_id(entity_id)})


def backdate_deleted_at(collection_name: str, entity_id, when):
    """Force `deleted_at` into the past — simulates "past the 7-day
    retention window" without actually waiting 7 days."""
    manager = ensure_mongodb_connection()
    collection = manager.get_collection(collection_name)
    collection.update_one(
        {"_id": uuid_to_object_id(entity_id)}, {"$set": {"deleted_at": when}}
    )


@pytest.fixture(autouse=True)
def _clean_mongo():
    """Mongo is not part of Django's test transaction — clean it up by hand."""
    _clear_collections()
    yield
    _clear_collections()


@pytest.fixture(autouse=True)
def _clear_cache():
    """Keep one test's throttle state from leaking into the next (shared Redis cache)."""
    from django.core.cache import cache

    cache.clear()
    yield
    cache.clear()


@pytest.fixture
def owner_a(db):
    return User.objects.create_user(
        username="deck_owner_a", email="deck_owner_a@example.com"
    )


@pytest.fixture
def owner_b(db):
    return User.objects.create_user(
        username="deck_owner_b", email="deck_owner_b@example.com"
    )


def api_client_for(user: User) -> APIClient:
    token = str(RefreshToken.for_user(user).access_token)
    client = APIClient()
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")
    return client


@pytest.fixture
def client_a(owner_a) -> APIClient:
    return api_client_for(owner_a)


@pytest.fixture
def client_b(owner_b) -> APIClient:
    return api_client_for(owner_b)


EXPORT_TEST_BUCKET = "anki-exports-test"


@pytest.fixture
def s3_bucket(monkeypatch, settings):
    """In-process fake S3 (`moto`): a private bucket and fake credentials — no
    test touches real AWS or needs credentials in CI. Returns a boto3 client
    pointing at the mock so tests can inspect what was written."""
    monkeypatch.setenv("AWS_ACCESS_KEY_ID", "testing")
    monkeypatch.setenv("AWS_SECRET_ACCESS_KEY", "testing")
    monkeypatch.setenv("AWS_SESSION_TOKEN", "testing")
    settings.AWS_S3_EXPORT_BUCKET = EXPORT_TEST_BUCKET
    settings.AWS_S3_REGION_NAME = "sa-east-1"
    settings.AWS_S3_ENDPOINT_URL = ""
    settings.AWS_S3_PUBLIC_ENDPOINT_URL = ""

    with mock_aws():
        client = boto3.client("s3", region_name="sa-east-1")
        client.create_bucket(
            Bucket=EXPORT_TEST_BUCKET,
            CreateBucketConfiguration={"LocationConstraint": "sa-east-1"},
        )
        yield client
