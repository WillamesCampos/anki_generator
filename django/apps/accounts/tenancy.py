"""
Multi-tenant isolation = per-user isolation (there is no separate
Tenant/Organization entity in this project).

Any Django model that belongs to a user and must never leak to another one
MUST inherit from `TenantOwnedModel` instead of re-implementing the per-user
filter.
"""

from django.conf import settings
from django.db import models


class TenantOwnedQuerySet(models.QuerySet):
    def for_user(self, user) -> "TenantOwnedQuerySet":
        """Restrict the queryset to records owned by `user`."""
        return self.filter(owner=user)


class TenantOwnedManager(models.Manager.from_queryset(TenantOwnedQuerySet)):
    pass


class TenantOwnedModel(models.Model):
    """
    Abstract mixin: any model inheriting from it gets an `owner` FK to the
    owning user and a reusable `for_user()` on its manager — no per-view
    filtering logic to duplicate.
    """

    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="+",
    )

    objects = TenantOwnedManager()

    class Meta:
        abstract = True
