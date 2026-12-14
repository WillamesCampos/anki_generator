"""
Fix the `Site` (django.contrib.sites, `SITE_ID=1`), which was left at Django's
default "example.com" and showed up literally in the password-reset e-mail.

`update_or_create` (not `filter().update()`) on purpose: the default `Site`
row is not created by a migration but by the `post_migrate` signal
(`create_default_site`), which runs only AFTER all migrations finish. During
this migration the `pk=1` row may not exist yet, so `filter(pk=1).update()`
would be a silent no-op and the signal would then create "example.com".
`update_or_create` ensures the row exists with the right values first; the
signal then skips creating the default (it checks
`if not Site.objects.exists()`).

`domain` stays "localhost:8000" until a real domain exists. The custom
`url_generator` (apps/accounts/serializers.py) does not use this field for
the reset link — only allauth's template footer does.
"""

from django.db import migrations

OLD_DOMAIN = "example.com"
OLD_NAME = "example.com"
NEW_DOMAIN = "localhost:8000"
NEW_NAME = "Anki Generator"


def set_site_name(apps, schema_editor):
    Site = apps.get_model("sites", "Site")
    Site.objects.update_or_create(
        pk=1, defaults={"domain": NEW_DOMAIN, "name": NEW_NAME}
    )


def revert_site_name(apps, schema_editor):
    Site = apps.get_model("sites", "Site")
    Site.objects.filter(pk=1).update(domain=OLD_DOMAIN, name=OLD_NAME)


class Migration(migrations.Migration):

    dependencies = [
        ("accounts", "0002_standard_user_group"),
        ("sites", "0002_alter_domain_unique"),
    ]

    operations = [
        migrations.RunPython(set_site_name, revert_site_name),
    ]
