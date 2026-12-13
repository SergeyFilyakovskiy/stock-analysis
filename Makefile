# Makefile платформы stock-analysis.
# Тесты и отладка backend-сервисов, frontend, Docker-окружение.
# Примеры:
#   make test                  — pytest всех сервисов
#   make test-forecast         — pytest одного сервиса (auth/market/fundamental/technical/portfolio/notification/forecast)
#   make test-forecast ARGS="-k rbac -x"
#   make run-forecast          — uvicorn с --reload для отладки (порт FORECAST_PORT)
#   make logs SVC=forecast-service
#   make backfill YEARS=4

SERVICES := auth-service market-service fundamental-service technical-service portfolio-service notification-service forecast-service

# uv может быть не в PATH (например, ~/.local/bin/uv)
UV ?= $(shell command -v uv 2>/dev/null || echo $(HOME)/.local/bin/uv)

# Порты для локальной отладки (вне Docker)
AUTH_PORT          ?= 8001
MARKET_PORT        ?= 8002
FUNDAMENTAL_PORT   ?= 8003
TECHNICAL_PORT     ?= 8004
PORTFOLIO_PORT     ?= 8005
NOTIFICATION_PORT  ?= 8006
FORECAST_PORT      ?= 8007

YEARS ?= 4

.DEFAULT_GOAL := help
.PHONY: help sync test test-all \
        test-auth test-market test-fundamental test-technical test-portfolio test-notification test-forecast \
        run-auth run-market run-fundamental run-technical run-portfolio run-notification run-forecast \
        worker-market beat-market worker-forecast beat-forecast \
        migrate-auth migrate-market migrate-fundamental migrate-portfolio migrate-forecast migrate-all \
        frontend-install frontend-check frontend-build frontend-dev frontend-check-docker frontend-build-docker \
        up down ps build logs restart exec backfill urls clean-cache

help: ## Показать список команд
	@grep -hE '^[a-zA-Z_-]+:.*?## ' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-22s\033[0m %s\n", $$1, $$2}'

# ─── Зависимости ────────────────────────────────────────────

sync: ## uv sync --frozen во всех сервисах
	@for s in $(SERVICES); do echo "=== $$s"; (cd services/$$s && $(UV) sync --frozen) || exit 1; done

# ─── Тесты ──────────────────────────────────────────────────

test: ## pytest всех backend-сервисов (ARGS — доп. аргументы pytest)
	@for s in $(SERVICES); do echo "=== $$s"; (cd services/$$s && $(UV) run --frozen pytest -q $(ARGS)) || exit 1; done

test-auth: ## pytest auth-service
	cd services/auth-service && $(UV) run --frozen pytest -q $(ARGS)

test-market: ## pytest market-service
	cd services/market-service && $(UV) run --frozen pytest -q $(ARGS)

test-fundamental: ## pytest fundamental-service
	cd services/fundamental-service && $(UV) run --frozen pytest -q $(ARGS)

test-technical: ## pytest technical-service
	cd services/technical-service && $(UV) run --frozen pytest -q $(ARGS)

test-portfolio: ## pytest portfolio-service
	cd services/portfolio-service && $(UV) run --frozen pytest -q $(ARGS)

test-notification: ## pytest notification-service
	cd services/notification-service && $(UV) run --frozen pytest -q $(ARGS)

test-forecast: ## pytest forecast-service
	cd services/forecast-service && $(UV) run --frozen pytest -q $(ARGS)

# ─── Отладочный запуск (локально, вне Docker) ───────────────
# Нужны доступные с хоста PostgreSQL/Redis/RabbitMQ и соответствующие host/port в .env.

run-auth: ## uvicorn auth-service --reload (порт AUTH_PORT=8001)
	cd services/auth-service && $(UV) run uvicorn app.main:app --reload --port $(AUTH_PORT)

run-market: ## uvicorn market-service --reload (порт MARKET_PORT=8002)
	cd services/market-service && $(UV) run uvicorn app.main:app --reload --port $(MARKET_PORT)

run-fundamental: ## uvicorn fundamental-service --reload (порт FUNDAMENTAL_PORT=8003)
	cd services/fundamental-service && $(UV) run uvicorn app.main:app --reload --port $(FUNDAMENTAL_PORT)

run-technical: ## uvicorn technical-service --reload (порт TECHNICAL_PORT=8004)
	cd services/technical-service && $(UV) run uvicorn app.main:app --reload --port $(TECHNICAL_PORT)

run-portfolio: ## uvicorn portfolio-service --reload (порт PORTFOLIO_PORT=8005)
	cd services/portfolio-service && $(UV) run uvicorn app.main:app --reload --port $(PORTFOLIO_PORT)

run-notification: ## uvicorn notification-service --reload (порт NOTIFICATION_PORT=8006)
	cd services/notification-service && $(UV) run uvicorn app.main:app --reload --port $(NOTIFICATION_PORT)

run-forecast: ## uvicorn forecast-service --reload (порт FORECAST_PORT=8007)
	cd services/forecast-service && $(UV) run uvicorn app.main:app --reload --port $(FORECAST_PORT)

worker-market: ## Celery worker market-service
	cd services/market-service && $(UV) run celery -A app.workers.celery_app worker --loglevel=info

beat-market: ## Celery beat market-service
	cd services/market-service && $(UV) run celery -A app.workers.celery_app beat --loglevel=info

worker-forecast: ## Celery worker forecast-service (concurrency=1)
	cd services/forecast-service && $(UV) run celery -A app.workers.celery_app worker --loglevel=info --concurrency=1

beat-forecast: ## Celery beat forecast-service
	cd services/forecast-service && $(UV) run celery -A app.workers.celery_app beat --loglevel=info

# ─── Миграции (локально; в Docker применяются entrypoint'ом) ─

migrate-auth: ## alembic upgrade head auth-service
	cd services/auth-service && $(UV) run alembic upgrade head

migrate-market: ## alembic upgrade head market-service
	cd services/market-service && $(UV) run alembic upgrade head

migrate-fundamental: ## alembic upgrade head fundamental-service
	cd services/fundamental-service && $(UV) run alembic upgrade head

migrate-portfolio: ## alembic upgrade head portfolio-service
	cd services/portfolio-service && $(UV) run alembic upgrade head

migrate-forecast: ## alembic upgrade head forecast-service
	cd services/forecast-service && $(UV) run alembic upgrade head

migrate-all: ## alembic upgrade head во всех сервисах с БД
	@for s in auth-service market-service fundamental-service portfolio-service forecast-service; do \
		echo "=== $$s"; (cd services/$$s && $(UV) run alembic upgrade head) || exit 1; \
	done

# ─── Frontend (нужен Node 20; host npm 9.x не поддерживает alias-зависимости) ─

frontend-install: ## npm ci во frontend
	cd frontend && npm ci

frontend-check: ## tsc --noEmit (npm run check)
	cd frontend && npm run check

frontend-build: ## production-сборка (npm run build)
	cd frontend && npm run build

frontend-dev: ## Express + Vite dev-сервер (порт 5000)
	cd frontend && npm run dev

frontend-check-docker: ## tsc в Node 20 через Docker (без загрязнения host node_modules)
	docker build --target builder -t stock-frontend-check ./frontend
	docker run --rm stock-frontend-check npm run check

frontend-build-docker: ## production-сборка frontend-образа (Node 20)
	docker compose build frontend

# ─── Docker-окружение ───────────────────────────────────────

up: ## docker compose up -d --build
	docker compose up -d --build

down: ## docker compose down (тома сохраняются)
	docker compose down

ps: ## docker compose ps
	docker compose ps

build: ## пересобрать образ сервиса: make build SVC=forecast-service
	docker compose build $(SVC)

logs: ## логи сервиса: make logs SVC=forecast-service
	docker compose logs -f $(SVC)

restart: ## перезапуск сервиса: make restart SVC=forecast-worker
	docker compose restart $(SVC)

exec: ## shell в контейнере: make exec SVC=forecast-service
	docker compose exec $(SVC) sh

backfill: ## загрузка дневной истории за YEARS лет (mock/live): make backfill YEARS=4
	docker compose exec -T market-worker celery -A app.workers.celery_app call workers.backfill_daily_bars --kwargs '{"years": $(YEARS)}'

urls: ## список URL платформы (show_urls.py)
	python3 show_urls.py

clean-cache: ## удалить __pycache__ и .pytest_cache вне .venv/node_modules
	find services -type d \( -name __pycache__ -o -name .pytest_cache \) -not -path '*/.venv/*' -prune -exec rm -rf {} +
