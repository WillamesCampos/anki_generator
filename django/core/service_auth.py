"""
Service JWT issuing for Django -> microservice calls.

Each issuer/verifier pair has its own key set — today only Django ->
document-generator exists. The keys are never the user-facing
`DJANGO_SECRET_KEY`/`SIMPLE_JWT`: they are a separate secret shared only by
the two ends of this channel (`SERVICE_JWT_KEYS`/`SERVICE_JWT_ACTIVE_KID`,
see core/settings/base.py).

Verification always happens locally on the receiving side (no round-trip
back to Django), which is why this module only issues tokens.
"""

import time
import uuid

import jwt
from django.conf import settings

SERVICE_ISSUER = "django-core"
TOKEN_TTL_SECONDS = 60


def mint_service_token(audience: str) -> str:
    """
    Mint a short-lived service JWT (HS256) signed with the active key
    (`SERVICE_JWT_ACTIVE_KID`). Minted per call and never cached — the short
    expiry is only safe because tokens are never reused.

    Args:
        audience: target service name (`aud` claim), e.g.
            "document-generator". The verifier rejects tokens whose `aud`
            is not its own name.

    Raises:
        ImproperlyConfigured: if `SERVICE_JWT_ACTIVE_KID` has no matching
            key in `SERVICE_JWT_KEYS` — fails loudly and early instead of
            signing with a missing secret.
    """
    from django.core.exceptions import ImproperlyConfigured

    active_kid = settings.SERVICE_JWT_ACTIVE_KID
    secret = settings.SERVICE_JWT_KEYS.get(active_kid)
    if not active_kid or not secret:
        raise ImproperlyConfigured(
            "SERVICE_JWT_ACTIVE_KID must point to a key present in " "SERVICE_JWT_KEYS."
        )

    now = int(time.time())
    payload = {
        "iss": SERVICE_ISSUER,
        "aud": audience,
        "iat": now,
        "exp": now + TOKEN_TTL_SECONDS,
        "jti": str(uuid.uuid4()),
    }
    return jwt.encode(payload, secret, algorithm="HS256", headers={"kid": active_kid})
