# Official Python base image (matching cacrespo.xyz)
FROM python:3.13 AS base

ARG DJANGO_ALLOWED_HOSTS

# Set environment variables
ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy
ENV DJANGO_ALLOWED_HOSTS=${DJANGO_ALLOWED_HOSTS}
ENV DJANGO_SETTINGS_MODULE=config.settings.base

WORKDIR /usr/src/app

# Install uv binary directly from official image
COPY --from=ghcr.io/astral-sh/uv:latest /uv /uvx /bin/

# Install dependencies in a separate layer to leverage Docker layer caching
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-install-project

# Copy project source code
COPY . .
RUN uv sync --frozen

# ------------------------------
# Development Configuration
# ------------------------------
FROM base AS development
ENV DJANGO_SETTINGS_MODULE=config.settings.dev

RUN uv sync --frozen --all-groups

CMD ["uv", "run", "manage.py", "runserver", "0.0.0.0:8001"]

# ------------------------------
# Production Configuration
# ------------------------------
FROM base AS production
ENV DJANGO_SETTINGS_MODULE=config.settings.prod

# Install postgresql-client for pg_dump and database utilities
RUN apt-get update \
    && apt-get install -y postgresql-client \
    && rm -rf /var/lib/apt/lists/* \
    && useradd --create-home --shell /bin/bash appuser

# Collect static files for WhiteNoise using an ephemeral build-time key
RUN chmod +x /usr/src/app/entrypoint.sh \
    && mkdir -p /usr/src/app/backups /usr/src/app/media \
    && SECRET_KEY="$(python3 -c 'import secrets; print(secrets.token_urlsafe(48))')" \
       uv run python manage.py collectstatic --no-input \
    && chown -R appuser:appuser /usr/src/app

USER appuser

EXPOSE 8000

ENTRYPOINT ["/usr/src/app/entrypoint.sh"]

# Run Gunicorn WSGI server on port 8000 (matching sibling production containers)
CMD ["uv", "run", "gunicorn", "config.wsgi:application", "--bind", "0.0.0.0:8000", "--workers", "3", "--timeout", "60"]
