"""
Service JWT verification — authenticates Django -> document-generator calls.

Verification is always LOCAL: no call back to Django to confirm the token
(unlike OAuth2 introspection) — the signature itself is the proof.
`service_jwt_keys` (`app/config.py`) holds the same `{kid: secret}` map
configured on the Django side (`SERVICE_JWT_KEYS`); any `kid` present in that
map is accepted, not only the newest one, enabling zero-downtime rotation.
"""

import jwt
from fastapi import Request

from app.config import get_settings
from app.errors import UnauthorizedError

EXPECTED_AUDIENCE = "document-generator"


async def require_service_jwt(request: Request) -> dict:
    """
    FastAPI dependency — injected into every route that requires
    service-to-service authentication. Raises `UnauthorizedError` (401) if
    the `Authorization: Bearer <jwt>` header is missing, malformed, has an
    invalid signature, is expired, has the wrong `aud`, or an unknown `kid`.
    """
    auth_header = request.headers.get("Authorization", "")
    if not auth_header.startswith("Bearer "):
        raise UnauthorizedError("Missing bearer token.")

    token = auth_header.removeprefix("Bearer ").strip()

    try:
        unverified_header = jwt.get_unverified_header(token)
    except jwt.InvalidTokenError as exc:
        raise UnauthorizedError("Malformed service token.") from exc

    kid = unverified_header.get("kid")
    known_keys = get_settings().service_jwt_keys
    secret = known_keys.get(kid) if kid else None
    if not secret:
        raise UnauthorizedError("Unknown signing key (kid).")

    try:
        claims = jwt.decode(token, secret, algorithms=["HS256"], audience=EXPECTED_AUDIENCE)
    except jwt.InvalidTokenError as exc:
        raise UnauthorizedError("Invalid or expired service token.") from exc

    return claims
