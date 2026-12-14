"""
Password reset — the link points to the frontend and confirmation uses
allauth's signed token (`EmailAwarePasswordResetTokenGenerator`, a subclass of
Django's `PasswordResetTokenGenerator`), with no server-rendered HTML view in
the API-only backend. Multipart e-mail rendering is covered separately by
`test_password_reset_email.py`.

`uid`/`token` follow allauth's encoding (base36 for an integer PK, not plain
Django's base64) because `dj-rest-auth` delegates to
`AllAuthPasswordResetForm` when `allauth` is installed — see
apps/accounts/serializers.py.
"""

import re

import pytest
from allauth.account.forms import default_token_generator
from allauth.account.utils import user_pk_to_url_str
from django.core import mail
from rest_framework.test import APIClient

from apps.accounts.models import User

RESET_LINK_PATTERN = re.compile(
    r"http://localhost:5173/reset-password\?uid=([\w-]+)&token=([\w.%+-]+)"
)


@pytest.mark.django_db
def test_password_reset_sends_email_with_frontend_link():
    User.objects.create_user(
        username="reset1", email="reset1@example.com", password="old-password-123"
    )

    client = APIClient()
    response = client.post(
        "/api/v1/auth/password/reset/", {"email": "reset1@example.com"}, format="json"
    )

    assert response.status_code == 200
    assert len(mail.outbox) == 1

    sent_email = mail.outbox[0]
    assert sent_email.to == ["reset1@example.com"]

    match = RESET_LINK_PATTERN.search(sent_email.body)
    assert (
        match is not None
    ), "e-mail body should contain the frontend link with uid/token"


@pytest.mark.django_db
def test_password_reset_unknown_email_does_not_leak_existence():
    """Same response (200, no e-mail sent) for an unknown address — never
    reveals whether the account exists, the same principle as the 404 for
    resources owned by someone else (see apps/decks)."""
    client = APIClient()
    response = client.post(
        "/api/v1/auth/password/reset/",
        {"email": "does-not-exist@example.com"},
        format="json",
    )

    assert response.status_code == 200
    assert len(mail.outbox) == 0


@pytest.mark.django_db
def test_password_reset_confirm_changes_password_and_allows_login():
    User.objects.create_user(
        username="reset2", email="reset2@example.com", password="old-password-123"
    )

    client = APIClient()
    client.post(
        "/api/v1/auth/password/reset/", {"email": "reset2@example.com"}, format="json"
    )

    match = RESET_LINK_PATTERN.search(mail.outbox[0].body)
    uid, token = match.group(1), match.group(2)

    confirm_response = client.post(
        "/api/v1/auth/password/reset/confirm/",
        {
            "uid": uid,
            "token": token,
            "new_password1": "new-password-456",
            "new_password2": "new-password-456",
        },
        format="json",
    )
    assert confirm_response.status_code == 200

    login_response = client.post(
        "/api/v1/auth/login/",
        {"email": "reset2@example.com", "password": "new-password-456"},
        format="json",
    )
    assert login_response.status_code == 200

    old_password_login = client.post(
        "/api/v1/auth/login/",
        {"email": "reset2@example.com", "password": "old-password-123"},
        format="json",
    )
    assert old_password_login.status_code == 400


@pytest.mark.django_db
def test_password_reset_confirm_rejects_reused_token():
    """The token is invalidated after first use — the password changes, and
    the token is derived (among other things) from the current password hash."""
    user = User.objects.create_user(
        username="reset3", email="reset3@example.com", password="old-password-123"
    )
    uid = user_pk_to_url_str(user)
    token = default_token_generator.make_token(user)

    client = APIClient()
    first_attempt = client.post(
        "/api/v1/auth/password/reset/confirm/",
        {
            "uid": uid,
            "token": token,
            "new_password1": "new-password-456",
            "new_password2": "new-password-456",
        },
        format="json",
    )
    assert first_attempt.status_code == 200

    second_attempt = client.post(
        "/api/v1/auth/password/reset/confirm/",
        {
            "uid": uid,
            "token": token,
            "new_password1": "another-password-789",
            "new_password2": "another-password-789",
        },
        format="json",
    )
    assert second_attempt.status_code == 400


@pytest.mark.django_db
def test_password_reset_confirm_rejects_invalid_token():
    user = User.objects.create_user(
        username="reset4", email="reset4@example.com", password="old-password-123"
    )
    uid = user_pk_to_url_str(user)

    client = APIClient()
    response = client.post(
        "/api/v1/auth/password/reset/confirm/",
        {
            "uid": uid,
            "token": "tampered-invalid-token",
            "new_password1": "new-password-456",
            "new_password2": "new-password-456",
        },
        format="json",
    )
    assert response.status_code == 400
