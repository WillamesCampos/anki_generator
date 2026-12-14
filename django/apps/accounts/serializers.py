"""
Password-reset serializer — points the link in the dj-rest-auth e-mail at the
frontend (SPA). Subject and text/HTML bodies are native allauth overrides in
`django/templates/account/email/password_reset_key_*`, kept separate from the
serializer so each layer keeps its own responsibility.

Because `django-allauth` is installed, `dj-rest-auth` delegates sending to
`AllAuthPasswordResetForm` (`dj_rest_auth.forms`), not to the plain
`django.contrib.auth.forms.PasswordResetForm`. That changes where the link is
built: `AllAuthPasswordResetForm.save()` reads an optional `url_generator`
kwarg (whose default calls `reverse("password_reset_confirm")`, a classic
Django URL that does not exist here). We override that `url_generator`.

The `token` in the link is signed (HMAC), not encrypted: tampering is
detectable without the secret key, but the content (user pk + current
password hash + timestamp) is not hidden. It is produced by
`allauth.account.forms.default_token_generator` and invalidates itself when
the password or the user's e-mail changes.
"""

from allauth.account.utils import user_pk_to_url_str
from django.conf import settings
from django.utils.http import urlencode
from dj_rest_auth.serializers import PasswordResetSerializer


def frontend_password_reset_url_generator(request, user, temp_key):
    uid = user_pk_to_url_str(user)
    query = urlencode({"uid": uid, "token": temp_key})
    return f"{settings.FRONTEND_URL}/reset-password?{query}"


class CustomPasswordResetSerializer(PasswordResetSerializer):
    def get_email_options(self):
        return {"url_generator": frontend_password_reset_url_generator}
