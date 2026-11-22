ifneq (,$(wildcard .env))
    include .env
    export
endif

UVR=uv run
DJANGO=python manage.py
PORT ?= 8001

.PHONY: help start stop ps clean webshell dbshell run seed crawl test lint format migrate makemigrations

help:
	@echo "Hurlingham.xyz — Comandos disponibles:"
	@echo "  Docker & PostgreSQL (Arquitectura cacrespo.xyz):"
	@echo "    make start           -- Inicia el stack completo con Docker y PostgreSQL"
	@echo "    make stop            -- Detiene el stack de Docker"
	@echo "    make ps              -- Muestra el estado de los contenedores"
	@echo "    make clean           -- Detiene y remueve contenedores y volúmenes"
	@echo "    make webshell        -- Abre una terminal interactiva en el contenedor web"
	@echo "    make dbshell         -- Abre una sesión psql en el contenedor de PostgreSQL"
	@echo ""
	@echo "  Desarrollo Local:"
	@echo "    make run             -- Inicia el servidor local en http://127.0.0.1:$(PORT)"
	@echo "    make seed            -- Carga datos iniciales reales de Hurlingham"
	@echo "    make crawl           -- Ejecuta el crawler de noticias locales"
	@echo "    make test            -- Ejecuta la suite de pruebas unitarias con pytest"
	@echo "    make lint            -- Verifica el código con ruff"
	@echo "    make format          -- Formatea el código automáticamente"
	@echo "    make migrate         -- Aplica las migraciones de base de datos"
	@echo "    make makemigrations  -- Genera nuevas migraciones"

# Docker commands (mirroring cacrespo.xyz)
start:
	TARGET=development docker compose up --build

stop:
	docker compose stop

ps:
	docker compose ps

clean: stop
	docker compose rm --force -v

webshell:
	docker compose run --rm web bash

dbshell:
	docker compose exec db psql -U postgres -d hurlingham_db

# Local development commands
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
