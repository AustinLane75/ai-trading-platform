# Shortcuts for common tasks. Run `make help` to list them.
.DEFAULT_GOAL := help

help: ## List available commands
	@grep -E '^[a-z-]+:.*## ' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*## "}; {printf "  make %-10s %s\n", $$1, $$2}'

setup: ## Create .env with a fresh random JWT secret (safe to re-run)
	@if [ -f .env ]; then echo ".env already exists, leaving it alone"; else \
		python3 scripts/make_env.py; fi

up: ## Build and start everything (also picks up new dependencies)
	docker compose up --build -d --renew-anon-volumes
	@echo "Web: http://localhost:5173   API docs: http://localhost:8000/docs"

down: ## Stop everything (data is kept)
	docker compose down

logs: ## Follow logs from all services
	docker compose logs -f

migrate: ## Apply database migrations
	docker compose exec api alembic upgrade head

test: ## Run backend and frontend tests inside the containers
	docker compose exec api pytest
	docker compose exec web npm test

lint: ## Lint and type-check both apps
	docker compose exec api ruff check .
	docker compose exec api ruff format --check .
	docker compose exec web npm run lint
	docker compose exec web npm run typecheck

psql: ## Open a SQL prompt on the database
	docker compose exec db psql -U trading trading

reset-db: ## Stop everything and DELETE all local data
	docker compose down -v

.PHONY: help setup up down logs migrate test lint psql reset-db
