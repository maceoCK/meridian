.PHONY: help install init-db migrate rollback seed test clean

help:
	@echo "Available commands:"
	@echo "  make install    - Install Python dependencies"
	@echo "  make init-db    - Initialize database with schema and optional seed data"
	@echo "  make migrate    - Run database migrations"
	@echo "  make rollback   - Rollback last migration"
	@echo "  make seed       - Create seed data"
	@echo "  make test       - Run tests"
	@echo "  make clean      - Clean up generated files"

install:
	pip install -r requirements.txt

init-db:
	python init_db.py

migrate:
	cd /app && alembic upgrade head

rollback:
	cd /app && alembic downgrade -1

seed:
	CREATE_SEED_DATA=true python init_db.py

test:
	pytest tests/ -v --cov=app --cov-report=term-missing

clean:
	find . -type d -name "__pycache__" -exec rm -rf {} + 2>/dev/null || true
	find . -type f -name "*.pyc" -delete
	find . -type f -name "*.pyo" -delete
	find . -type f -name "*.pyd" -delete
	find . -type f -name ".coverage" -delete
	find . -type d -name "*.egg-info" -exec rm -rf {} + 2>/dev/null || true
	find . -type d -name ".pytest_cache" -exec rm -rf {} + 2>/dev/null || true
	find . -type d -name ".mypy_cache" -exec rm -rf {} + 2>/dev/null || true