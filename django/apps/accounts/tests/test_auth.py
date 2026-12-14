"""
Covers the refresh-token blocklist. The real Google handshake
(django-allauth) is not tested here — it is an external-provider integration,
out of scope for automated tests. What matters is JWT issuing/revocation,
which already assumes an authenticated user.
"""

import pytest
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import RefreshToken

from apps.accounts.models import User
from apps.accounts.tokens import is_refresh_token_revoked


@pytest.mark.django_db
def test_refresh_token_works_before_revocation():
    user = User.objects.create_user(username="auth1", email="auth1@example.com")
    refresh = RefreshToken.for_user(user)

    client = APIClient()
    response = client.post(
        "/api/v1/auth/token/refresh/", {"refresh": str(refresh)}, format="json"
    )

    assert response.status_code == 200
    assert "access" in response.data


@pytest.mark.django_db
def test_logout_revokes_refresh_token_and_blocks_future_refresh():
    user = User.objects.create_user(username="auth2", email="auth2@example.com")
    refresh = RefreshToken.for_user(user)
    access = refresh.access_token

    client = APIClient()
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {access}")

    logout_response = client.post(
        "/api/v1/auth/logout/", {"refresh": str(refresh)}, format="json"
    )
    assert logout_response.status_code == 200
    assert is_refresh_token_revoked(refresh["jti"]) is True

    client.credentials()  # drop the auth header for the next call
    refresh_response = client.post(
        "/api/v1/auth/token/refresh/", {"refresh": str(refresh)}, format="json"
    )
    assert refresh_response.status_code == 401
