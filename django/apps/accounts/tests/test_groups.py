"""
Automatic `standard_user` group assignment — via a `post_save` signal on
`User` (`apps/accounts/signals.py`), covering every creation flow (Google,
e-mail/password, seed via `get_or_create`) without per-view hooks.
"""

import pytest
from django.contrib.auth.models import Group

from apps.accounts.groups import STANDARD_USER_GROUP
from apps.accounts.models import User


@pytest.mark.django_db
def test_new_user_is_assigned_to_standard_user_group_on_create():
    user = User.objects.create_user(username="new_user", email="new_user@example.com")

    assert user.groups.filter(name=STANDARD_USER_GROUP).exists()


@pytest.mark.django_db
def test_get_or_create_new_user_is_assigned_to_group():
    """Same path the seed command (`seed_decks.py`) uses."""
    user, created = User.objects.get_or_create(
        username="seed_style_user", defaults={"email": "seed_style_user@example.com"}
    )

    assert created
    assert user.groups.filter(name=STANDARD_USER_GROUP).exists()


@pytest.mark.django_db
def test_get_or_create_existing_user_is_not_duplicated_in_group():
    user = User.objects.create_user(
        username="existing_user", email="existing_user@example.com"
    )
    assert user.groups.filter(name=STANDARD_USER_GROUP).count() == 1

    # The second call does not create (created=False): it must not duplicate
    # the membership or fail in the signal (which only runs on created=True).
    same_user, created = User.objects.get_or_create(
        username="existing_user", defaults={"email": "existing_user@example.com"}
    )

    assert not created
    assert same_user.groups.filter(name=STANDARD_USER_GROUP).count() == 1


@pytest.mark.django_db
def test_standard_user_group_creation_is_idempotent():
    group_a, _ = Group.objects.get_or_create(name=STANDARD_USER_GROUP)
    group_b, _ = Group.objects.get_or_create(name=STANDARD_USER_GROUP)

    assert group_a.id == group_b.id
    assert Group.objects.filter(name=STANDARD_USER_GROUP).count() == 1
