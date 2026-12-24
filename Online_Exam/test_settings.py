"""Isolated test database, mail and storage."""

import os

os.environ.setdefault("DJANGO_SECRET_KEY", "local-tests-only")
os.environ["MEDIA_S3_ENABLED"] = "False"
os.environ["DJANGO_DEBUG"] = "True"
os.environ["SENTRY_DSN"] = ""
os.environ["ALCPT_AUDIT_ENABLED"] = "True"
os.environ["ALCPT_AXES_ENABLED"] = "True"
from .settings import *  # noqa: E402,F403

DATABASES = {"default": {"ENGINE": "django.db.backends.sqlite3", "NAME": ":memory:"}}
PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]
GMAIL_API_ENABLED = False
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.InMemoryStorage"},
    "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
}
