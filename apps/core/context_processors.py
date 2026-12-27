from django.conf import settings


def site_settings(request):
    """Global context processor providing site-wide metadata."""
    return {
        "SITE_NAME": "Hurlingham.xyz",
        "SITE_TAGLINE": "El portal y mapa comunitario de Hurlingham, Villa Tesei y W. C. Morris",
        "CANONICAL_ORIGIN": settings.CANONICAL_ORIGIN,
    }
