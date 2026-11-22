# Official Python base image (matching cacrespo.xyz)
FROM python:3.13 AS base

ARG DATABASE_URL
ARG DJANGO_ALLOWED_HOSTS

# Set environment variables
ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy
ENV DATABASE_URL=${DATABASE_URL}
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
    && rm -rf /var/lib/apt/lists/*

# Collect static files for WhiteNoise
RUN SECRET_KEY="${SECRET_KEY:-dummy-build-key-for-collectstatic}" uv run python manage.py collectstatic --no-input

# Run Gunicorn WSGI server on port 8001
CMD ["uv", "run", "gunicorn", "config.wsgi:application", "--bind", "0.0.0.0:8001"]
