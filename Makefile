ARGS ?=

.PHONY: help install install-dev lint format test test-cov run docker-build docker-run compose-up compose-down clean demo fast scrape scrape-ai compose

help: ## Show this help (auto-generated from ## comments)
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | \
		awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-15s\033[0m %s\n", $$1, $$2}'

install: ## Install production dependencies
	pip install -r requirements.txt

install-dev: ## Install dev dependencies and pre-commit hooks
	pip install -r requirements-dev.txt && pre-commit install

lint: ## Run ruff linter
	ruff check src/ tests/

format: ## Format code and auto-fix lint issues
	ruff format src/ tests/ && ruff check --fix src/ tests/

test: ## Run test suite
	pytest

test-cov: ## Run tests with HTML coverage report
	pytest --cov-report=html

run: ## Run the scraper
	python -m src

docker-build: ## Build Docker image
	docker build -t books-scraper:latest .

docker-run: ## Run scraper in Docker
	docker run --rm -v $(PWD)/output:/app/output books-scraper:latest

compose-up: ## Start services with Docker Compose
	docker compose up

compose-down: ## Stop and remove Docker Compose volumes
	docker compose down -v

clean: ## Remove generated artifacts
	rm -rf .venv output/* __pycache__ .pytest_cache .ruff_cache .cache htmlcov coverage.xml

demo: ## Quick smoke test: 5 books, no AI, no details
	python -m src --limit 5 --no-ai --no-details

fast: ## 20 books with details, no AI
	python -m src --limit 20 --no-ai

scrape: ## Full scrape, no AI. Pass ARGS="..." for extra flags
	python -m src --no-ai $(ARGS)

scrape-ai: ## Full scrape WITH AI enrichment. Requires ANTHROPIC_API_KEY
	python -m src $(ARGS)

compose: ## Run via docker-compose
	docker-compose up --build
