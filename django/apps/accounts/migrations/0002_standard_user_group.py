"""
Create the `standard_user` Group and backfill every existing `User` into it.
The `post_save` signal (`apps/accounts/signals.py`) only covers users created
from now on; without this backfill, users created before this migration
(e.g. already-seeded dev environments) would lose access to views that
require the group.

Idempotent: the Group `get_or_create` and the M2M `add()` are both safe to
re-run.
"""

from django.db import migrations

from apps.accounts.groups import STANDARD_USER_GROUP


def create_standard_user_group(apps, schema_editor):
    Group = apps.get_model("auth", "Group")
    User = apps.get_model("accounts", "User")

    group, _ = Group.objects.get_or_create(name=STANDARD_USER_GROUP)
    group.user_set.add(*User.objects.all())


def remove_standard_user_group(apps, schema_editor):
    Group = apps.get_model("auth", "Group")
    Group.objects.filter(name=STANDARD_USER_GROUP).delete()


class Migration(migrations.Migration):

    dependencies = [
        ("accounts", "0001_initial"),
        ("auth", "0012_alter_user_first_name_max_length"),
    ]

    operations = [
        migrations.RunPython(create_standard_user_group, remove_standard_user_group),
    ]
