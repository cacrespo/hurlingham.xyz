import os

from .base import *  # noqa: F403

DEBUG = False

# Allowed Hosts from env
_allowed_hosts = os.environ.get(
    "DJANGO_ALLOWED_HOSTS",
    "hurlingham.xyz,www.hurlingham.xyz,localhost,127.0.0.1",
)
ALLOWED_HOSTS = [h.strip() for h in _allowed_hosts.split(",") if h.strip()]

# CSRF Trusted Origins
csrf_trusted = os.environ.get(
    "DJANGO_CSRF_TRUSTED_ORIGINS",
    "https://hurlingham.xyz,https://www.hurlingham.xyz",
)
CSRF_TRUSTED_ORIGINS = [
    origin.strip() for origin in csrf_trusted.split(",") if origin.strip()
]

# Security Hardening (Mirroring cacrespo.xyz production standards)
SECURE_SSL_REDIRECT = os.environ.get("SECURE_SSL_REDIRECT", "true").lower() == "true"
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_HSTS_SECONDS = int(os.environ.get("SECURE_HSTS_SECONDS", "31536000"))
SECURE_HSTS_INCLUDE_SUBDOMAINS = True
SECURE_HSTS_PRELOAD = True
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
X_FRAME_OPTIONS = "DENY"

# Email Configuration (for production alerts / inquiries)
EMAIL_BACKEND = "django.core.mail.backends.smtp.EmailBackend"
EMAIL_HOST = os.environ.get("EMAIL_HOST", "")
EMAIL_PORT = int(os.environ.get("EMAIL_PORT", "587"))
EMAIL_USE_TLS = os.environ.get("EMAIL_USE_TLS", "true").lower() == "true"
EMAIL_HOST_USER = os.environ.get("EMAIL_HOST_USER", "")
EMAIL_HOST_PASSWORD = os.environ.get("EMAIL_HOST_PASSWORD", "")
