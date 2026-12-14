"""
Authorization for decks/cards/categories/reviews.

`Deck`/`Card`/`Category`/`CardReview` are not `models.Model` — without a
`ContentType`, Django's automatic `Permission`s do not apply to them.
Authorization here is by `Group` (a coarse capability label), not by
per-action `Permission`: any authenticated user in `AUTHORIZED_GROUPS` can
use these views, still subject to the `owner_id` isolation in every
repository/view. Designed so a future `ai_agent` group only needs to be
added to `AUTHORIZED_GROUPS`, with no change to the mechanism.
"""

from rest_framework.permissions import BasePermission

from apps.accounts.groups import STANDARD_USER_GROUP

AUTHORIZED_GROUPS = {STANDARD_USER_GROUP}


class HasAuthorizedGroup(BasePermission):
    """Deny authenticated users without an authorized group (distinct from 401)."""

    def has_permission(self, request, view):
        user = request.user
        if not (user and user.is_authenticated):
            return False

        return user.groups.filter(name__in=AUTHORIZED_GROUPS).exists()
