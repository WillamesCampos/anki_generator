"""
Authenticated HTTP client for calling microservices (service-to-service JWT);
today only `document-generator`.

This is the authenticated-call infrastructure only: call sites import
`call_document_generator` instead of re-implementing token signing, and the
resilience policy (retry + circuit breaker) lives in `core/resilience.py`.
"""

from typing import Any

import requests
from django.conf import settings

from .resilience import call_with_resilience
from .service_auth import mint_service_token

DOCUMENT_GENERATOR_AUDIENCE = "document-generator"
DOCUMENT_GENERATOR_API_PREFIX = "/document-generator/v1"


def call_document_generator(method: str, path: str, **kwargs: Any) -> requests.Response:
    """
    Call `document-generator` with a service JWT, exponential retry and a
    shared circuit breaker (see `core/resilience.py`).

    Every ATTEMPT signs a fresh JWT: the token lives 60 s (never reused, see
    `service_auth.mint_service_token`) and a read can take up to 300 s, so
    reusing the first attempt's token would make the second one fail with 401.

    Args:
        method: HTTP verb ("GET", "POST", ...).
        path: path relative to `DOCUMENT_GENERATOR_API_PREFIX`
            (e.g. "/decks/export", not the full path).
        **kwargs: passed straight to `requests.request` (json, per-call-site
            `timeout`, etc.). `headers` is merged with the `Authorization` built
            here, which a caller-supplied `Authorization` can never override.

    Returns:
        The response. 4xx returns immediately, with no retry (the caller decides);
        5xx/network errors exhaust the attempts and raise (see `call_with_resilience`).
    """
    extra_headers = kwargs.pop("headers", {})
    url = f"{settings.DOCUMENT_GENERATOR_BASE_URL}{DOCUMENT_GENERATOR_API_PREFIX}{path}"

    def attempt() -> requests.Response:
        token = mint_service_token(audience=DOCUMENT_GENERATOR_AUDIENCE)
        headers = {**extra_headers, "Authorization": f"Bearer {token}"}
        return requests.request(method, url, headers=headers, **kwargs)

    return call_with_resilience(DOCUMENT_GENERATOR_AUDIENCE, attempt)
