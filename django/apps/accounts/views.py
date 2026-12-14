import os

from allauth.socialaccount.providers.google.views import GoogleOAuth2Adapter
from allauth.socialaccount.providers.oauth2.client import OAuth2Client
from dj_rest_auth.registration.views import SocialLoginView
from rest_framework import exceptions
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.serializers import TokenRefreshSerializer
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.views import TokenRefreshView

from .tokens import is_refresh_token_revoked, revoke_refresh_token


class GoogleLoginView(SocialLoginView):
    """
    Social-login REST endpoint: the SPA completes Google consent on its side
    and posts the resulting access_token here. This view validates it with
    Google through allauth's `GoogleOAuth2Adapter` and, if valid, returns a
    simplejwt-issued JWT (via `dj-rest-auth` with `USE_JWT=True`).
    """

    adapter_class = GoogleOAuth2Adapter
    client_class = OAuth2Client
    callback_url = os.environ.get(
        "GOOGLE_OAUTH_CALLBACK_URL",
        "http://localhost:8000/api/v1/auth/google/callback/",
    )


class BlocklistAwareTokenRefreshSerializer(TokenRefreshSerializer):
    """Reject refresh tokens that were already revoked (see apps/accounts/tokens.py)."""

    def validate(self, attrs):
        refresh = RefreshToken(attrs["refresh"])
        if is_refresh_token_revoked(refresh["jti"]):
            raise exceptions.AuthenticationFailed("Refresh token has been revoked.")
        return super().validate(attrs)


class TokenRefreshWithBlocklistView(TokenRefreshView):
    serializer_class = BlocklistAwareTokenRefreshSerializer


class LogoutView(APIView):
    """Revoke the refresh token in Redis — logout takes effect immediately."""

    permission_classes = [IsAuthenticated]

    def post(self, request):
        refresh = request.data.get("refresh")
        if not refresh:
            return Response({"detail": "refresh is required."}, status=400)

        revoke_refresh_token(refresh)
        return Response({"detail": "Logged out."}, status=200)
