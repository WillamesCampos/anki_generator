"""
Automatically adds every new user to the `standard_user` group.

A single `post_save` on `User` instead of one hook per creation flow (Google,
e-mail/password, seed): any path that creates a `User` (including
`User.objects.get_or_create`, used by the seed) triggers `save()` and thus
this signal, with no duplicated assignment in each view/command.
"""

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.db.models.signals import post_save
from django.dispatch import receiver

from .groups import STANDARD_USER_GROUP

User = get_user_model()


@receiver(post_save, sender=User)
def assign_standard_user_group(sender, instance, created, **kwargs):
    if not created:
        return

    group, _ = Group.objects.get_or_create(name=STANDARD_USER_GROUP)
    instance.groups.add(group)
