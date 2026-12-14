"""
Exponential retry + circuit breaker for Django -> microservice calls
(acceptance criterion 9). Reusable: any call site (Anki export, PDF, and the
upcoming WhatsApp/report integrations) passes a SINGLE-attempt operation to
`call_with_resilience`.

How the two layers compose (`pybreaker` OUTSIDE, `tenacity` INSIDE): the
breaker sees the whole operation — every attempt — as one success or one
failure. If it counted each attempt, a call with 2 attempts would already
use up 2 of `fail_max`, opening the breaker too early.

Classification (what is retried and what counts towards the breaker):
  - transient = timeout, connection error or a 5xx response -> retried and,
    once attempts are exhausted, counted as a breaker failure;
  - 4xx = caller error (bad payload, invalid JWT): returned immediately,
    without retry and without touching the breaker — the service is healthy,
    and retrying would not change the outcome.

The breaker state lives in Redis (`CircuitRedisStorage`), not in process
memory: the Celery worker is prefork and traffic is sporadic, so per-process
counters would rarely reach `fail_max` in any one of them. One breaker per
target service (namespace). If Redis is down, it degrades to an in-memory
breaker (no shared state) instead of failing the call.
"""

import logging
from functools import lru_cache
from typing import Callable, Optional

import pybreaker
import redis
import requests
import tenacity
from django.conf import settings

from .exceptions import AppError

logger = logging.getLogger(__name__)


class TransientServiceError(AppError):
    """The service answered 5xx on every attempt (carries the last response)."""

    code = "service_unavailable"

    def __init__(self, message: str, response: Optional[requests.Response] = None):
        super().__init__(message)
        self.response = response


TRANSIENT_EXCEPTIONS = (
    requests.Timeout,
    requests.ConnectionError,
    TransientServiceError,
)


@lru_cache(maxsize=None)
def get_redis(url: str) -> redis.Redis:
    # NO `decode_responses`: `pybreaker` decodes the bytes itself.
    return redis.Redis.from_url(url, socket_connect_timeout=1, socket_timeout=1)


def _breaker_for(service: str) -> pybreaker.CircuitBreaker:
    storage = None
    try:
        storage = pybreaker.CircuitRedisStorage(
            pybreaker.STATE_CLOSED,
            get_redis(settings.REDIS_URL),
            namespace=f"breaker:{service}",
        )
    except redis.RedisError:
        # the constructor already talks to Redis; when it is down, no shared state
        logger.warning(
            "Redis unavailable: circuit breaker for %s is in-memory only", service
        )

    return pybreaker.CircuitBreaker(
        fail_max=settings.SERVICE_BREAKER_FAIL_MAX,
        reset_timeout=settings.SERVICE_BREAKER_RESET_TIMEOUT,
        state_storage=storage,
        name=service,
        # the call that opens the breaker reports the real cause, not a generic error
        throw_new_error_on_trip=False,
    )


def call_with_resilience(
    service: str,
    operation: Callable[[], requests.Response],
    *,
    attempts: Optional[int] = None,
) -> requests.Response:
    """
    Run `operation` (ONE HTTP attempt that returns a `requests.Response`)
    with exponential retry inside the `service` circuit breaker.

    Raises:
        pybreaker.CircuitBreakerError: breaker open — no request was made.
        TransientServiceError: 5xx on every attempt.
        requests.Timeout / requests.ConnectionError: same, for network failures.
    """

    def attempt() -> requests.Response:
        response = operation()
        if response.status_code >= 500:
            raise TransientServiceError(
                f"{service} responded {response.status_code}", response
            )
        return response

    retrying = tenacity.Retrying(
        stop=tenacity.stop_after_attempt(attempts or settings.SERVICE_RETRY_ATTEMPTS),
        wait=tenacity.wait_exponential_jitter(
            initial=settings.SERVICE_RETRY_WAIT_INITIAL,
            max=settings.SERVICE_RETRY_WAIT_MAX,
            jitter=settings.SERVICE_RETRY_JITTER,
        ),
        retry=tenacity.retry_if_exception_type(TRANSIENT_EXCEPTIONS),
        reraise=True,
    )
    return _breaker_for(service).call(retrying, attempt)
