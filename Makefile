# Meridian AI Agent System - Makefile
# Alternative to scripts/dev.sh for those who prefer make commands

.PHONY: help start stop restart logs status health build clean test migrate shell

# Default target
help:
	@echo "Meridian Development Environment - Make Commands"
	@echo ""
	@echo "Basic Operations:"
	@echo "  make start          - Start all services"
	@echo "  make stop           - Stop all services"
	@echo "  make restart        - Restart all services"
	@echo "  make status         - Show container status"
	@echo "  make health         - Check service health"
	@echo ""
	@echo "Logging and Debugging:"
	@echo "  make logs           - View all logs"
	@echo "  make logs-backend   - View backend logs"
	@echo "  make logs-frontend  - View frontend logs"
	@echo "  make shell          - Enter backend shell"
	@echo "  make shell-db       - Enter PostgreSQL shell"
	@echo ""
	@echo "Database Operations:"
	@echo "  make migrate        - Run database migrations"
	@echo "  make migration      - Create new migration"
	@echo "  make reset-db       - Reset database (WARNING: deletes data)"
	@echo ""
	@echo "Testing:"
	@echo "  make test           - Run all tests"
	@echo "  make test-backend   - Run backend tests"
	@echo "  make test-frontend  - Run frontend tests"
	@echo ""
	@echo "Maintenance:"
	@echo "  make build          - Build all Docker images"
	@echo "  make build-backend  - Build backend image"
	@echo "  make pull           - Pull latest base images"
	@echo "  make clean          - Remove all containers and volumes"

# Check if .env exists
check-env:
	@if [ ! -f .env ]; then \
		echo "Creating .env from .env.example..."; \
		cp .env.example .env; \
		echo ".env created. Please update it with your configuration."; \
	fi

# Basic Operations
start: check-env
	@echo "Starting Meridian development environment..."
	@docker-compose up -d
	@echo "All services started!"
	@echo "Backend API: http://localhost:8000"
	@echo "Frontend: http://localhost:3000"
	@echo "MinIO Console: http://localhost:9001"

stop:
	@echo "Stopping all services..."
	@docker-compose down
	@echo "All services stopped."

restart: stop start

status:
	@docker-compose ps

health:
	@echo "Checking service health..."
	@echo ""
	@docker-compose exec -T postgres pg_isready && echo "✓ PostgreSQL: Healthy" || echo "✗ PostgreSQL: Unhealthy"
	@docker-compose exec -T redis redis-cli ping > /dev/null 2>&1 && echo "✓ Redis: Healthy" || echo "✗ Redis: Unhealthy"
	@curl -s http://localhost:9000/minio/health/live > /dev/null && echo "✓ MinIO: Healthy" || echo "✗ MinIO: Unhealthy"
	@curl -s http://localhost:8000/health > /dev/null && echo "✓ Backend: Healthy" || echo "✗ Backend: Unhealthy"
	@curl -s http://localhost:3000 > /dev/null && echo "✓ Frontend: Healthy" || echo "✗ Frontend: Unhealthy"

# Logging
logs:
	@docker-compose logs -f

logs-backend:
	@docker-compose logs -f backend

logs-frontend:
	@docker-compose logs -f frontend

logs-db:
	@docker-compose logs -f postgres

logs-redis:
	@docker-compose logs -f redis

logs-minio:
	@docker-compose logs -f minio

# Shell access
shell:
	@docker-compose exec backend /bin/bash

shell-db:
	@docker-compose exec postgres psql -U meridian -d meridian_db

shell-redis:
	@docker-compose exec redis redis-cli

# Database Operations
migrate:
	@echo "Running database migrations..."
	@docker-compose exec backend alembic upgrade head
	@echo "Migrations completed."

migration:
	@read -p "Enter migration message: " msg; \
	docker-compose exec backend alembic revision --autogenerate -m "$$msg"
	@echo "Migration created."

reset-db:
	@echo "WARNING: This will delete all data in the database."
	@read -p "Are you sure? (y/N): " confirm; \
	if [ "$$confirm" = "y" ] || [ "$$confirm" = "Y" ]; then \
		docker-compose down -v; \
		docker-compose up -d postgres; \
		sleep 5; \
		$(MAKE) migrate; \
		echo "Database reset completed."; \
	else \
		echo "Operation cancelled."; \
	fi

# Testing
test: test-backend test-frontend

test-backend:
	@echo "Running backend tests..."
	@docker-compose exec backend pytest

test-frontend:
	@echo "Running frontend tests..."
	@docker-compose exec frontend npm test

test-integration:
	@echo "Running integration tests..."
	@docker-compose exec backend pytest tests/integration

# Building
build:
	@echo "Building all services..."
	@docker-compose build
	@echo "Build completed."

build-backend:
	@echo "Building backend..."
	@docker-compose build backend

build-frontend:
	@echo "Building frontend..."
	@docker-compose build frontend

pull:
	@echo "Pulling latest images..."
	@docker-compose pull
	@echo "Images updated."

# Cleanup
clean:
	@echo "WARNING: This will remove all containers, volumes, and images."
	@read -p "Are you sure? (y/N): " confirm; \
	if [ "$$confirm" = "y" ] || [ "$$confirm" = "Y" ]; then \
		docker-compose down -v --rmi all; \
		echo "Cleanup completed."; \
	else \
		echo "Operation cancelled."; \
	fi

clean-volumes:
	@docker-compose down -v
	@echo "Volumes removed."

# Development utilities
format:
	@echo "Formatting backend code..."
	@docker-compose exec backend black .
	@docker-compose exec backend isort .

lint:
	@echo "Linting backend code..."
	@docker-compose exec backend flake8
	@docker-compose exec backend mypy .

# Quick development cycle
dev: start logs

# Production-like build
prod-build:
	@docker-compose -f docker-compose.yml -f docker-compose.prod.yml build

# Backup database
backup-db:
	@mkdir -p backups
	@docker-compose exec -T postgres pg_dump -U meridian meridian_db > backups/backup_$(shell date +%Y%m%d_%H%M%S).sql
	@echo "Database backed up to backups/"

# Restore database
restore-db:
	@read -p "Enter backup file path: " backup; \
	docker-compose exec -T postgres psql -U meridian meridian_db < $$backup
	@echo "Database restored."