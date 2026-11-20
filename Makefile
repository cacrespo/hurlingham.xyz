UVR=uv run
DJANGO=python manage.py

.PHONY: help run seed crawl test lint format migrate makemigrations

PORT ?= 8001

help:
	@echo "Hurlingham.xyz — Comandos disponibles:"
	@echo "  make run             -- Inicia el servidor de desarrollo en http://127.0.0.1:$(PORT)"
	@echo "  make seed            -- Carga datos iniciales reales y detallados de Hurlingham"
	@echo "  make crawl           -- Ejecuta el crawler de noticias locales"
	@echo "  make test            -- Ejecuta la suite de pruebas unitarias con pytest"
	@echo "  make lint            -- Verifica el código con ruff"
	@echo "  make format          -- Formatea el código automáticamente"
	@echo "  make migrate         -- Aplica las migraciones de base de datos"
	@echo "  make makemigrations  -- Genera nuevas migraciones"

run:
	$(UVR) $(DJANGO) runserver 0.0.0.0:$(PORT)

seed:
	$(UVR) $(DJANGO) seed_hurlingham_data

crawl:
	$(UVR) $(DJANGO) crawl_news

test:
	$(UVR) pytest

lint:
	$(UVR) ruff check .

format:
	$(UVR) ruff format .

migrate:
	$(UVR) $(DJANGO) migrate

makemigrations:
	$(UVR) $(DJANGO) makemigrations
