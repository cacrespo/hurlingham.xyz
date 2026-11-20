def site_settings(request):
    """Global context processor providing site-wide metadata."""
    return {
        "SITE_NAME": "Hurlingham.xyz",
        "SITE_TAGLINE": "El portal y mapa comunitario de Hurlingham, Villa Tesei y William Morris",
    }
