"""
Audit model/mixin: `created_at`/`created_by`/`updated_at`/`updated_by`.
Optional at the database level, but always filled in by serializers from the
authenticated request — never accepted as client input.
"""

from django.conf import settings
from django.db import models
from rest_framework import serializers


class AuditMixin(models.Model):
    created_at = models.DateTimeField(auto_now_add=True, null=True, blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
    )
    updated_at = models.DateTimeField(auto_now=True, null=True, blank=True)
    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
    )

    class Meta:
        abstract = True


class AuditSerializerMixin(serializers.Serializer):
    """
    Both fields are `read_only`: DRF never accepts `created_by`/`updated_by`
    from the client, in any operation — enforced by the framework's own
    validation, not by a manual `pop()`.

    We do NOT use `HiddenField(default=CurrentUserDefault())`: it looks like
    the obvious fix, but with `partial=True` (partial PATCH) DRF silently
    skips any field missing from the payload — including fields with a
    `default`. On a PATCH, `updated_by` would never reach `validated_data`
    and `update()` would never set it. So the values are filled explicitly
    in `create()`/`update()`.
    """

    created_by = serializers.PrimaryKeyRelatedField(read_only=True)
    updated_by = serializers.PrimaryKeyRelatedField(read_only=True)

    def create(self, validated_data):
        user = self.context["request"].user
        validated_data["created_by"] = user
        validated_data["updated_by"] = user
        return super().create(validated_data)

    def update(self, instance, validated_data):
        validated_data["updated_by"] = self.context["request"].user
        return super().update(instance, validated_data)
