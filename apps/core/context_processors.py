def site_settings(request):
    """Global context processor providing site-wide metadata and ecosystem subdomains."""
    return {
        "SITE_NAME": "Hurlingham.xyz",
        "SITE_TAGLINE": "El portal y mapa comunitario de Hurlingham, Villa Tesei y William Morris",
        "ECOSYSTEM_SUBDOMAINS": [
            {
                "title": "Facu Juárez Downes",
                "tagline": "Pastelería Artesanal",
                "subdomain": "facu.hurlingham.xyz",
                "url": "https://facu.hurlingham.xyz",
                "icon": "cake",
                "badge": "Operativo",
            },
        ],
    }
