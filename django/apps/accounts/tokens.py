"""
Refresh-token blocklist in Redis: logout revokes the refresh token
immediately instead of waiting for it to expire.

Reuses the Redis cache already configured in `core/settings/base.py`
(`CACHES["default"]`) instead of adding a new component.
"""

import time

from django.core.cache import cache
from rest_framework_simplejwt.tokens import RefreshToken


def _blocklist_key(jti: str) -> str:
    return f"jwt:blocklist:{jti}"


def revoke_refresh_token(raw_token: str) -> None:
    """Mark the refresh token as revoked until it naturally expires."""
    token = RefreshToken(raw_token)
    jti = token["jti"]
    ttl_seconds = max(int(token["exp"] - time.time()), 0)
    cache.set(_blocklist_key(jti), True, timeout=ttl_seconds)


def is_refresh_token_revoked(jti: str) -> bool:
    return cache.get(_blocklist_key(jti)) is not None
