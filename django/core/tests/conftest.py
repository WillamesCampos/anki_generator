import pytest
from django.core.cache import cache


@pytest.fixture(autouse=True)
def _clean_redis_and_fast_backoff(settings):
    """Circuit breaker state lives in Redis (same DB as the cache): clear it
    between tests and zero the backoff wait so the suite never really sleeps."""
    cache.clear()
    settings.SERVICE_RETRY_WAIT_INITIAL = 0
    settings.SERVICE_RETRY_WAIT_MAX = 0
    settings.SERVICE_RETRY_JITTER = 0
    yield
    cache.clear()
