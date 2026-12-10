#!/usr/bin/env bash
set -euo pipefail

# Aplicar migraciones pendientes antes de levantar Gunicorn
# (permite actualizaciones desatendidas vía Watchtower)
uv run python manage.py migrate --noinput

# Sincronización automática Zero-SSH (solo si cambió el hash SHA-256 de data/staging,
# respetando ediciones manuales en Admin y fichas owner; fail-safe para no frenar Gunicorn)
uv run python manage.py import_staged_data --sync-if-changed || echo "WARNING: staged sync failed, continuing startup"

exec "$@"
