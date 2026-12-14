"""
Authorization is built on Django's native `Permission`/`Group` models, with
no parallel system. Since `AUTH_USER_MODEL` is customized, this confirms the
native mechanism still works with the custom user model.
"""

import pytest
from django.contrib.auth.models import Group, Permission

from apps.accounts.models import User


@pytest.mark.django_db
def test_permission_via_group_works_with_custom_user():
    user = User.objects.create_user(username="perm_user", email="perm_user@example.com")
    group = Group.objects.create(name="editors")
    permission = Permission.objects.get(codename="add_group")
    group.permissions.add(permission)
    user.groups.add(group)

    assert user.has_perm("auth.add_group")


@pytest.mark.django_db
def test_user_without_permission_is_denied():
    user = User.objects.create_user(
        username="no_perm_user", email="no_perm_user@example.com"
    )

    assert not user.has_perm("auth.add_group")
