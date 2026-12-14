"""
`Widget` is a throwaway test model (created/dropped only during tests via
`schema_editor`, never actually migrated) used to exercise the abstract
`TenantOwnedModel` and `AuditMixin` mixins with a concrete case.
"""

import pytest
from django.db import connection, models

from apps.accounts.audit import AuditMixin
from apps.accounts.tenancy import TenantOwnedModel


class Widget(AuditMixin, TenantOwnedModel):
    name = models.CharField(max_length=100)

    class Meta:
        app_label = "accounts"


@pytest.fixture
def widget_table(django_db_blocker):
    with django_db_blocker.unblock():
        with connection.schema_editor() as editor:
            editor.create_model(Widget)
        yield
        with connection.schema_editor() as editor:
            editor.delete_model(Widget)


@pytest.fixture(autouse=True)
def _clear_cache():
    """Keep one test's throttle state from leaking into the next (shared Redis cache)."""
    from django.core.cache import cache

    cache.clear()
    yield
    cache.clear()
