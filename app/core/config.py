"""Compose reads the root .env and passes only relevant values to each service."""

import os
from pathlib import Path
from urllib.parse import urlsplit

APP_DIR = Path(__file__).resolve().parents[1]
ROLES = "web market news research gateway portfolio risk execution scheduler watchdog".split()
PUBLIC_ORIGIN = os.getenv("PUBLIC_ORIGIN", "").strip().rstrip("/")
if PUBLIC_ORIGIN:
    url = urlsplit(PUBLIC_ORIGIN)
    if (
        url.scheme != "https"
        or not url.hostname
        or url.path
        or url.query
        or url.fragment
        or url.username
        or url.password
    ):
        raise ValueError("PUBLIC_ORIGIN muss eine HTTPS-Adresse ohne Pfad sein.")
LOCAL_HOSTS = {"127.0.0.1", "localhost", "::1"}


def local_setup(request):
    return (
        os.getenv("APP_HOST", "127.0.0.1") in LOCAL_HOSTS
        and request.url.hostname in LOCAL_HOSTS
        and not any(h == "forwarded" or h.startswith("x-forwarded-") for h in request.headers)
    )


def secure_cookie(request):
    return request.url.scheme == "https" or request.url.hostname not in LOCAL_HOSTS
