"""Middleware SEO para consolidar el dominio canónico (www -> apex)."""

from urllib.parse import urlsplit

from django.conf import settings
from django.http import HttpResponsePermanentRedirect


class CanonicalHostRedirectMiddleware:
    """Redirige con 301 desde ``www.<dominio-canonico>`` al origen canónico.

    Solo intercepta el alias ``www.`` para no afectar healthchecks locales
    ni peticiones a ``localhost`` / ``127.0.0.1``.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if getattr(settings, "CANONICAL_HOST_REDIRECT", False):
            canonical_origin = getattr(settings, "CANONICAL_ORIGIN", "").rstrip("/")
            canonical_host = (urlsplit(canonical_origin).hostname or "").lower()
            request_host = (request.get_host().split(":", 1)[0] or "").lower()

            if canonical_host and request_host == f"www.{canonical_host}":
                return HttpResponsePermanentRedirect(
                    f"{canonical_origin}{request.get_full_path()}"
                )

        return self.get_response(request)
