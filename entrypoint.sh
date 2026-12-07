#!/usr/bin/env bash
set -euo pipefail

# Aplicar migraciones pendientes antes de levantar Gunicorn
# (permite actualizaciones desatendidas vía Watchtower)
uv run python manage.py migrate --noinput

exec "$@"
