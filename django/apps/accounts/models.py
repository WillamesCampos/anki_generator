from django.contrib.auth.models import AbstractUser
from django.db import models


class User(AbstractUser):
    """
    Project user model — reuses Django's built-in `AbstractUser`, adding
    `email` as the unique authentication key.

    Login is by e-mail (Google OAuth returns an e-mail, not a username), but
    `username` still exists for compatibility with the rest of the framework
    (admin, createsuperuser).
    """

    email = models.EmailField("email address", unique=True)

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = ["username"]

    def __str__(self) -> str:
        return self.email
