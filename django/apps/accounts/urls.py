from dj_rest_auth.views import LoginView, PasswordResetConfirmView, PasswordResetView
from django.urls import path

from .views import GoogleLoginView, LogoutView, TokenRefreshWithBlocklistView

app_name = "accounts"

urlpatterns = [
    # E-mail/password login (stock dj-rest-auth — User.USERNAME_FIELD is
    # already "email"). Sign-up and Google account linking are in the PRD
    # backlog.
    path("login/", LoginView.as_view(), name="login"),
    path("google/", GoogleLoginView.as_view(), name="google-login"),
    path(
        "token/refresh/", TokenRefreshWithBlocklistView.as_view(), name="token-refresh"
    ),
    path("logout/", LogoutView.as_view(), name="logout"),
    # Password reset: `password/reset/` takes the e-mail and sends the link
    # (always 200, even for unknown e-mails, so account existence is never
    # revealed); `password/reset/confirm/` takes `uid`/`token` (from the
    # e-mail link) plus the new password.
    path("password/reset/", PasswordResetView.as_view(), name="password-reset"),
    path(
        "password/reset/confirm/",
        PasswordResetConfirmView.as_view(),
        name="password-reset-confirm",
    ),
]
