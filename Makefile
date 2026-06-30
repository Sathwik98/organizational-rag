.PHONY: help bootstrap bootstrap-deps migrate infra-up infra-down infra-stop infra-ps api worker neo4j-logs mysql-logs redis-logs

VENV := .venv
ACTIVATE := . $(VENV)/bin/activate
BOOTSTRAP := ./scripts/bootstrap-local.sh

help:
	@echo "Available targets:"
	@echo "  make bootstrap       - start infra, create .venv, install Python deps"
	@echo "  make bootstrap-deps  - bootstrap and install macOS system deps via Homebrew"
	@echo "  make migrate         - run alembic migrations"
	@echo "  make infra-up        - start mysql, redis, neo4j"
	@echo "  make infra-stop      - stop mysql, redis, neo4j"
	@echo "  make infra-down      - remove mysql, redis, neo4j containers/network"
	@echo "  make infra-ps        - show infra status"
	@echo "  make api             - run FastAPI locally"
	@echo "  make worker          - run Dramatiq worker locally"
	@echo "  make neo4j-logs      - tail Neo4j logs"
	@echo "  make mysql-logs      - tail MySQL logs"
	@echo "  make redis-logs      - tail Redis logs"

bootstrap:
	chmod +x $(BOOTSTRAP)
	$(BOOTSTRAP)

bootstrap-deps:
	chmod +x $(BOOTSTRAP)
	$(BOOTSTRAP) --install-system-deps

migrate:
	$(ACTIVATE) && alembic upgrade head

infra-up:
	docker compose up -d mysql redis neo4j

infra-stop:
	docker compose stop mysql redis neo4j

infra-down:
	docker compose down

infra-ps:
	docker compose ps mysql redis neo4j

api:
	$(ACTIVATE) && uvicorn organizational_rag.api.main:app --reload --host 0.0.0.0 --port 8000

worker:
	$(ACTIVATE) && dramatiq organizational_rag.workers.actors

neo4j-logs:
	docker compose logs -f neo4j

mysql-logs:
	docker compose logs -f mysql

redis-logs:
	docker compose logs -f redis
