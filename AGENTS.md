# Stock Analysis Platform — руководство для AI-агентов

## Обзор проекта

Это микросервисная платформа для анализа фондового рынка: котировки и OHLCV, фундаментальные отчёты и оценка компаний, технические индикаторы, портфели, ценовые алерты и WebSocket-уведомления. Пользовательский интерфейс — React SPA.

Основная документация находится в корневом `README.md` и написана по-русски. Файлы `README.md` внутри сервисов сейчас пустые. README полезен для общего обзора, но часть путей API, переменных окружения и сведений о миграциях устарела: перед изменением сверяйтесь с роутерами, `app/core/config.py`, Dockerfile и `docker-compose.yml`.

## Структура репозитория

```text
stock-analysis/
├── services/
│   ├── auth-service/          # JWT, регистрация, OAuth, blacklist токенов
│   ├── market-service/        # Котировки, OHLCV, дивиденды, gRPC, Celery
│   ├── fundamental-service/   # Отчёты, скринер, DCF/EV-EBITDA/P/E
│   ├── technical-service/     # SMA, EMA, RSI, MACD, Bollinger, сигналы
│   ├── portfolio-service/     # Портфели, транзакции, watchlist, алерты, outbox
│   └── notification-service/  # WebSocket и потребители событий RabbitMQ
├── frontend/
│   ├── client/src/            # React-клиент
│   ├── server/                # Express: Vite в dev и статика в production
│   ├── shared/schema.ts       # TypeScript-интерфейсы ответов backend API
│   └── script/build.ts        # Сборка клиента и Express-сервера
├── traefik/                   # Gateway, middleware и TLS
├── db/init/                   # Создание БД и расширений при инициализации volume
├── prometheus/                # Scrape-конфигурация
├── grafana/provisioning/      # Источник данных и дашборды
└── docker-compose.yml         # Единственная описанная среда развёртывания
```

Корневого Python-пакета или общего lockfile нет. Каждый backend-сервис — независимый проект со своими `pyproject.toml`, `uv.lock`, `.python-version`, виртуальным окружением и Docker-контекстом.

## Технологический стек

- **Backend:** Python `>=3.12` по манифестам; `.python-version` и Docker-образы используют Python 3.14. FastAPI, Pydantic Settings, SQLAlchemy 2 с `asyncpg`, Alembic, `uv`, Uvicorn.
- **Интеграции:** gRPC (`grpcio`), RabbitMQ через `aio-pika`, Redis, Celery, Alpha Vantage и Polygon.io через `httpx`.
- **Frontend:** Node.js 20 в Docker, React 18, TypeScript в strict-режиме, Vite, Express 5, Wouter с hash-навигацией, TanStack Query, Tailwind CSS, shadcn/ui, Lightweight Charts.
- **Инфраструктура:** Docker Compose, Traefik, TimescaleDB HA на PostgreSQL 16, Redis 7, RabbitMQ 3.13, Prometheus, Grafana и exporters.

## Архитектура и ответственность модулей

### Поток запросов

- Traefik публикует порты 80, 443 и 8080. HTTP перенаправляется на HTTPS. Backend и инфраструктура находятся во внутренней Docker-сети и не публикуют свои порты на хосте.
- SPA доступна через `app.localhost`; Express слушает порт 3000 в Docker и 5000 по умолчанию при локальном запуске. `frontend/server/routes.ts` намеренно пустой: собственного backend API у frontend нет.
- API-маршруты на `api.localhost` распределяются по `PathPrefix`. Маршруты market, technical, fundamental и portfolio используют `jwt-auth@file`; auth-service и notification-service этого middleware не имеют.
- Swagger каждого FastAPI-сервиса доступен через Traefik на поддоменах `docs-<service>.localhost`: роутеры `*-docs` пропускают только `/docs` и `/openapi.json` и не содержат `jwt-auth`, поэтому API-пути через эти поддомены недоступны (404). Имена нужно добавить в `/etc/hosts` (список выводит `show_urls.py`).
- Если на контейнере объявлено больше одного Traefik service (например, основной роутер и `*-docs`), каждый роутер обязан иметь лейбл `traefik.http.routers.<name>.service=<name>`: без него Traefik не может автоматически связать роутер и отключает оба.
- Traefik вызывает `GET http://auth-service:8000/api/v1/verify`. Auth-service проверяет подпись и тип JWT, срок действия и JTI в Redis blacklist. В downstream разрешено передавать `X-User-Id` и `X-User-Role`; endpoint также формирует `X-User-Email`, но Traefik его сейчас не пересылает.
- Все FastAPI-приложения экспонируют `/metrics` через `prometheus-fastapi-instrumentator`. Health endpoint обычно `/`, у technical-service — `/health`.

### Backend-сервисы

| Сервис | HTTP API | Данные и взаимодействия |
|---|---|---|
| `auth-service` | `/api/v1/auth`, `/api/v1/oauth`, `/api/v1/verify` | `auth_db`, Redis DB из `REDIS_AUTH_DB`; JWT, bcrypt, Google/GitHub OAuth |
| `market-service` | `/api/v1/market`, включая `/ws/stream/{ticker}` | `market_db`; Redis-кэш и pub/sub; gRPC на 50051; RabbitMQ `market.events`; Celery worker и beat |
| `fundamental-service` | `/api/v1/fundamental` | `analysis_db`; Redis; gRPC-клиент market-service; Celery-код для ночного импорта |
| `technical-service` | `/api/v1/technical` | Redis-кэш; gRPC-клиент market-service; pandas для индикаторов |
| `portfolio-service` | `/api/v1/portfolio` | `portfolio_db`; Redis market/portfolio; gRPC-клиент; `market.events` и `portfolio.events`; transactional outbox |
| `notification-service` | `/ws/{user_id}` | Потребители RabbitMQ для алертов и отчётов; in-memory WebSocket ConnectionManager |

В `auth`, `market`, `fundamental`, `technical` и `portfolio` преобладает слоистая структура:

- `app/domain/` — entities, value objects, исключения и интерфейсы репозиториев/сервисов;
- `app/application/` — DTO и CQRS-обработчики в `commands/` и `queries/`;
- `app/api/v1/` — FastAPI routers, endpoints и Pydantic-схемы;
- `app/infrastructure/` — SQLAlchemy ORM и репозитории, Redis, RabbitMQ, внешние API;
- `app/core/` — настройки и FastAPI dependency injection;
- `app/workers/` — Celery или фоновые задачи;
- `app/main.py` — сборка приложения и управление ресурсами через `lifespan`.

Notification-service организован проще: `api/ws.py`, `websocket/` и `infrastructure/messaging/`.

Market-service запускает gRPC-сервер в том же процессе, что и FastAPI. Получение последней цены использует последовательность Redis → Massive → Alpha Vantage → close последнего бара в БД (AV — только fallback: его дневная квота 25 запросов/день нужна fundamental-service для импорта отчётов; БД спасает при 429/квотах). Portfolio-service запускает consumer и outbox relay как задачи `asyncio` в `lifespan`. В Compose отдельно запущены Celery worker/beat и market-service, и fundamental-service.

### Сообщения и gRPC

- Market публикует JSON-события `price.updated` в topic exchange `market.events` с routing key `price.updated.{TICKER}`.
- Portfolio подписан на `price.updated.#`, проверяет алерты и публикует события через `portfolio.events`; outbox хранится в PostgreSQL.
- Notification слушает `alert.triggered` и события отчётов, после чего отправляет JSON конкретному `user_id` по WebSocket.
- Дедупликация потребителей выполняется в памяти процесса и не сохраняется между перезапусками.

Proto-файлы и сгенерированные `*_pb2.py`/`*_pb2_grpc.py` лежат отдельно в каждом сервисе. Не редактируйте generated-файлы вручную. Копии контрактов сейчас не одинаковы: server proto market-service поддерживает `GetOHLCV` и `GetLastPrice`, portfolio-client объявляет `GetLastPriceBatch`, а fundamental-client использует другие поля сообщений. Перед изменением интеграции проверьте фактическую совместимость всех копий; отдельного скрипта генерации в репозитории нет.

### Frontend

- `client/src/pages/` — страницы; `layouts/` — защищённый dashboard layout; `components/` — прикладные и shadcn/ui-компоненты; `lib/` — API, auth context и query client.
- `shared/schema.ts` содержит только TypeScript-интерфейсы API. При изменении backend response model синхронизируйте эти типы и `client/src/lib/api.ts`.
- `lib/queryClient.ts` выполняет `fetch` и хранит access/refresh токены только в module-level переменных, не в `localStorage`. Поэтому перезагрузка страницы сбрасывает клиентскую сессию.
- API base можно переопределить через `window.__PORT_5000__`; по умолчанию для `app.<домен>` используется `<протокол>://api.<домен>`, а в остальных случаях — `https://api.localhost`. Express не проксирует `/api`, поэтому backend-запросы должны уходить на API host, а не на frontend host. `apiRequest` отклоняет успешные не-JSON ответы, чтобы ошибки маршрутизации не маскировались под `JSON.parse`.
- `server/storage.ts`, `drizzle.config.ts` и SQLite-зависимости относятся к неподключённому legacy-коду: активные routes их не используют, а текущий `shared/schema.ts` не экспортирует ожидаемые ими `users`, `User` и `InsertUser`. Не считайте SQLite основной БД приложения.

## Настройка и запуск

### Полная среда через Docker Compose

Требуются Docker с Compose v2, заполненный `.env` и TLS-сертификаты.

```bash
cp .env.example .env
# Заполните секреты и параметры в .env.

mkdir -p traefik/certs
openssl req -x509 -nodes -newkey rsa:2048 \
  -keyout traefik/certs/key.pem \
  -out traefik/certs/cert.pem \
  -days 365 \
  -subj "/CN=localhost" \
  -addext "subjectAltName=DNS:localhost,DNS:*.localhost,DNS:app.localhost,DNS:api.localhost,DNS:grafana.localhost,DNS:prometheus.localhost,DNS:rabbitmq.localhost"

docker compose up -d --build
docker compose ps
docker compose logs -f market-service
docker compose down
```

Добавьте в `/etc/hosts`:

```text
127.0.0.1 api.localhost app.localhost grafana.localhost prometheus.localhost rabbitmq.localhost
127.0.0.1 docs-auth.localhost docs-market.localhost docs-fundamental.localhost
127.0.0.1 docs-technical.localhost docs-portfolio.localhost docs-notification.localhost
```

Prometheus защищён Traefik basic-auth; сгенерируйте новую строку через `htpasswd -nB admin` и замените пользователя в `traefik/dynamic/middlewares.yml`. Grafana использует `GRAFANA_ADMIN_PASSWORD`. Не удаляйте named volumes при обычной остановке: в них находятся PostgreSQL, Redis, RabbitMQ, Prometheus и Grafana.

`db/init/01_create_databases.sql` создаёт `auth_db`, `market_db`, `analysis_db`, `portfolio_db` и расширения только при инициализации нового PostgreSQL data volume; изменение скрипта не обновляет уже существующий volume.

### Важные настройки текущего Compose

- Сеть `internal` объявлена с `internal: true` и не имеет выхода в интернет. Сервисы, которым нужны внешние API (market-service/worker/beat, fundamental-service/worker/beat), дополнительно подключены к сети `public`; БД, Redis и RabbitMQ остаются только в `internal`. Новый сервис с внешними HTTP-запросами тоже нужно подключать к `public`.
- Три mount-пути Traefik в `docker-compose.yml` жёстко заданы как `/home/sergey/Projects/stock-analysis/...`. На другой машине замените их на относительные пути из закомментированных строк или на свои абсолютные пути.
- В `.env.example` указано `POSTGRES_HOST=postgres`, но сервис БД в Compose называется `timescaledb`; для контейнеров требуется согласованное имя хоста.
- Backend читает `MASSIVE_KEY` (Massive, бывший Polygon.io; base URL `https://api.massive.com`) и `ALPHA_VANTAGE_KEY`. В market-service провайдер — `MassiveProvider` (`infrastructure/external/massive.py`); в fundamental-service класс ещё называется `PolygonProvider`, но ходит на Massive API, а `source="polygon"` в данных оставлен для совместимости со схемой и тестами.
- Fundamental и portfolio используют `MARKET_SERVICE_HOST`/`MARKET_SERVICE_PORT`; technical — `GRPC_MARKET_TARGET`. Переменные `MARKET_GRPC_HOST`/`MARKET_GRPC_PORT` из примера этими классами настроек не читаются.
- Для локального процесса вне Docker нужны доступные с хоста PostgreSQL/Redis/RabbitMQ и соответствующие host/port в `.env`. Compose сам не публикует порты этих зависимостей.

### Локальный backend

Из каталога конкретного сервиса:

```bash
uv sync --frozen
uv run uvicorn app.main:app --reload --port 8000
```

Для market-service отдельные процессы:

```bash
uv run celery -A app.workers.celery_app worker --loglevel=info
uv run celery -A app.workers.celery_app beat --loglevel=info
```

### Frontend

```bash
cd frontend
npm ci
npm run dev       # Express + Vite, по умолчанию порт 5000
npm run check     # tsc --noEmit через tsconfig
npm run build     # Vite → dist/public, esbuild → dist/index.cjs
npm start         # NODE_ENV=production, dist/index.cjs
```

`npm run db:push` существует для legacy Drizzle/SQLite-конфигурации и не относится к PostgreSQL-миграциям микросервисов.

## Миграции баз данных

- Auth, market, fundamental и portfolio имеют Docker `entrypoint.sh`, который выполняет `alembic upgrade head` перед запуском основной команды. Миграции применяются автоматически при старте API-контейнеров после готовности TimescaleDB.
- Market имеет data-миграцию `0002_seed_securities` со стартовым списком из 20 тикеров (идемпотентна, `ON CONFLICT DO NOTHING`). Без записей в `securities` эндпоинты цен отвечают 404, а beat-задача не загружает ничего.
- Continuous aggregates `ohlcv_1h`/`ohlcv_1d` построены напрямую над `price_history` (не иерархически): иерархические cagg видят только материализованную часть нижележащей вьюхи, поэтому исторические дневные бары в `ohlcv_1d` не появлялись. Данные, загруженные ниже watermark cagg, становятся видны только после явного `refresh_continuous_aggregate` — задача `workers.fetch_daily_bars` делает это сама в конце прогона, но после ручной bulk-загрузки истории refresh нужно выполнить вручную.
- Mock-режим `MOCK_DATA_PROVIDERS=1` в `.env` заменяет внешние провайдеры детерминированными генераторами: `infrastructure/external/mock.py` в market-service (цены/OHLCV всех интервалов 1m–1d, пн–пт 13:30–20:00 UTC для intraday) и в fundamental-service (годовые/квартальные отчёты с балансом, детали компаний с GICS-секторами и market_cap). Данные — функция от (тикер, timestamp/период), поэтому повторные запросы согласованы; баров/отчёты upsert'ятся поверх реальных. Включается в market через `build_providers()` (`infrastructure/external/facade.py`), в fundamental — в конструкторе `FinancialDataFacade`. Троттлинг воркеров в mock отключён. Наполнение после включения: `python3 mock_bootstrap.py` (сидит индексы и дивиденды, запускает fetch_daily_bars/fetch_all_prices/import_all_tickers/calculate_all_metrics и ждёт результата). Возврат к реальным API: `MOCK_DATA_PROVIDERS=0` + пересоздание контейнеров.
- `GetOHLCVHandler` при пустом результате из БД спрашивает провайдеров напрямую (их недоступность → пустой список): так в mock работают любые таймфреймы без инжеста, а в live intraday по-прежнему отдаёт пустой ответ на бесплатных планах.
- Celery beat market-service запускает `fetch_all_prices` каждые `PRICE_FETCH_INTERVAL_SECONDS` (дневные бары за последние 7 дней + refresh `ohlcv_1d`) и `fetch_daily_bars` по crontab `hour=0,6,12,22, minute=35` (дневные бары за 120 дней для графиков). Лимиты бесплатных планов: Alpha Vantage — 25 запросов/день и 1 запрос/секунду, intraday (`TIME_SERIES_INTRADAY`) — премиум; Massive free — 5 запросов/минуту, `/v2/last/trade` и минутные агрегаты недоступны (403 «plan doesn't include this data timeframe»), last price берётся из `/v2/aggs/prev`, `/vX/reference/financials` отвечает 404. Поэтому графики собираются только из дневных баров, а задачи работают с троттлингом 13 с между тикерами и retry. Оба провайдера AV считают ответ 200 с ключом `Information`/`Note`/`Error Message` (сообщение о квоте) ошибкой провайдера, иначе пустые данные молча сохранялись бы как «успех».
- Market и fundamental worker/beat используют тот же образ, но получают `SKIP_MIGRATIONS=1` в Compose: схему применяет только API-контейнер сервиса, без параллельного запуска одних и тех же revisions.
- Fundamental worker (брокер — Redis) обслуживает ночной импорт финотчётов `app.workers.report_importer.import_all_tickers` (crontab, час `CELERY_NIGHTLY_IMPORT_HOUR`, по умолчанию 02:00 UTC). Источники: Massive `/vX/reference/financials` на бесплатном плане недоступен, поэтому реально работает fallback на Alpha Vantage `INCOME_STATEMENT` — с учётом квоты 25 запросов/день все 20 тикеров за одну ночь не импортируются (2 запроса на тикер), остаток добирается следующими ночами: handler пропускает тикеры со свежими отчётами (годовой — период закончился менее 400 дней назад, квартальный — менее 100; пропуск только если свежи оба, `force_refresh=True` игнорирует пропуск). AV-провайдер сериализует вызовы до 1 запроса/секунды (lock создаётся на каждый event loop: задачи работают через `asyncio.run()`, lock от прошлого loop падает с RuntimeError), worker запущен с `--concurrency=1` — иначе AV отвечает сообщением о лимите вместо данных. Engine/сессия в задачах создаются локально на каждый запуск, а не из модульного синглтона `db.session`, глобальный redis-клиент сбрасывается `close_redis()` в конце задачи — по той же причине привязки соединений к закрытому loop.
- После успешного импорта запускается задача `calculate_metrics_for_ticker`, заполняющая `financial_metrics` (без неё screener/compare всегда пустые: расчёта метрик в коде раньше не было). P/E считается как `market_cap/net_income` (market_cap из бесплатного Massive `/v3/reference/tickers`, reportedEPS в годовых отчётах AV пустой), P/S как `market_cap/revenue`, маржи — из годового отчёта; ROE/ROA/debt-equity остаются NULL, т.к. баланса в AV INCOME_STATEMENT нет. Заодно обновляется `companies.market_cap`. Backfill для всех тикеров: `celery -A app.workers.celery_app call app.workers.report_importer.calculate_all_metrics` (13 с между тикерами из-за лимита Massive).
- gRPC-стабы fundamental-service скопированы из market-service (`app/grpc/generated` → `app/grpc_client/generated`, поправлен import в `market_pb2_grpc.py`): раньше сообщения `LastPriceResponse`/`OHLCVRequest` у клиента и сервера различались (price double vs string, symbol vs ticker), поэтому цена через gRPC всегда декодировалась как 0, а свечи — пустыми. При изменении proto на стороне market-service стабы fundamental нужно синхронизировать заново.
- `CompanyReportBuilder.build()` и `CompareCompaniesHandler` выполняют запросы последовательно: репозитории делят один AsyncSession, а он не поддерживает конкурентные операции (asyncio.gather по нескольким repo-вызовам падает с «concurrent operations are not permitted», и compare молча возвращал []).
- Все четыре сервиса имеют `alembic.ini`, revisions и `migrations/env.py`, подключённый к `Base.metadata` и настройкам приложения. URL берётся из `settings.db_async_url`/`settings.db_migrations_url`, а не из placeholder в ini.
- Technical и notification не имеют собственных БД и миграций.

Для ручного запуска из каталога сервиса:

```bash
uv run alembic upgrade head
```

После изменения ORM добавляйте новый revision и проверяйте его фактическое применение через Docker entrypoint. Не считайте `create_all` заменой migrations: такой автоматической инициализации production-приложений в `main.py` нет.

## Тестирование и проверки

### Backend

Корневого test runner нет; запускайте pytest отдельно из каждого каталога:

```bash
cd services/auth-service && uv run --frozen pytest -q
cd ../market-service && uv run --frozen pytest -q
cd ../fundamental-service && uv run --frozen pytest -q
cd ../technical-service && uv run --frozen pytest -q
cd ../portfolio-service && uv run --frozen pytest -q
cd ../notification-service && uv run --frozen pytest -q
```

Если `uv` недоступен, но `.venv` уже существует, эквивалентный локальный запуск — `.venv/bin/python -m pytest -q` из каталога сервиса.

Стратегия тестов:

- `tests/unit/` проверяет domain, application handlers, индикаторы, valuation и инфраструктурные компоненты;
- `tests/api/` использует FastAPI `TestClient` либо `httpx.ASGITransport` и `app.dependency_overrides`;
- `tests/fakes/` подменяет репозитории, кэши, gRPC, publishers и внешние API, поэтому большинство тестов не требует Docker;
- portfolio дополнительно использует in-memory SQLite с `aiosqlite` для SQLAlchemy-тестов;
- websocket-тесты notification используют `MagicMock`/`AsyncMock`.

Большинство сервисов настраивает `asyncio_mode = "auto"`; fundamental использует `strict`. Соблюдайте настройки конкретного `pyproject.toml` и существующие fixtures.

**Важно:** корневой `.gitignore` содержит `tests/`, поэтому все существующие тесты игнорируются Git и не видны в обычном `git status`. Не удаляйте их как «нетреканные» и проверяйте, что новые тесты действительно попадут в изменение; при необходимости сначала скорректируйте ignore-правило. `.dockerignore` сервисов также исключает тесты из образов.

При проверке этого руководства через существующие Python 3.14 virtualenv прошли все **272 теста**: auth 58, market 30, fundamental 72, technical 41, portfolio 60, notification 11. Имелись только deprecation warnings.

### Frontend

Автотестов и отдельных lint/format scripts нет. Минимальная статическая проверка:

```bash
cd frontend
npm ci
npm run check
npm run build
```

Не добавляйте предполагаемые `npm test`, Ruff, Black, mypy или ESLint в инструкции/проверки без их фактической настройки: соответствующих конфигураций в репозитории сейчас нет.

## Стиль кода и правила изменений

- Сохраняйте независимость сервисов: зависимости добавляйте в нужный `pyproject.toml` и обновляйте его `uv.lock` через `uv`, а не вручную. Для frontend используйте `package.json` и `package-lock.json` через npm.
- Python: 4 пробела, `snake_case` для функций/переменных, `PascalCase` для классов, аннотации типов и современные union-типы (`str | None`). Следуйте локальному стилю файла: форматирование между сервисами не полностью унифицировано.
- Для денег, цен и финансовых коэффициентов в backend используется `Decimal`; в БД — `Numeric`. Не переводите такие вычисления на `float` без необходимости.
- Сохраняйте границы слоёв: бизнес-правила в domain/application, ORM и внешние клиенты в infrastructure, транспортные схемы в API. Зависимости передаются через конструкторы handlers и FastAPI dependencies.
- Жизненный цикл Redis, SQLAlchemy engine, gRPC и фоновых задач управляется в `lifespan`; добавляйте освобождение ресурсов при shutdown.
- TypeScript: strict, ESM, функциональные React-компоненты, 2 пробела и точки с запятой. Используйте aliases `@/` для `client/src` и `@shared/` для `shared`.
- Для UI используйте существующие Radix/shadcn-компоненты, Tailwind и CSS variables из `client/src/index.css`; конфигурация shadcn — стиль `new-york`, base color `neutral`.
- Основной язык новой документации и содержательных комментариев backend — русский; frontend-комментарии преимущественно английские. Не добавляйте комментарии, дублирующие очевидный код.
- После изменения API проверьте одновременно router, Pydantic response model, Traefik route/middleware, frontend API helper и `shared/schema.ts`.
- При изменении события проверьте publisher, routing key, Pydantic event schema и всех consumers; не меняйте только одну сторону контракта.

## Безопасность

- `.env`, `*.pem`, SQLite data files и frontend `.env.*` исключены из Git. Не выводите и не коммитьте реальные пароли, JWT/OAuth secrets и API keys; в `.env.example` оставляйте только пустые значения или безопасные примеры.
- Секреты в backend в основном объявлены как `SecretStr`. Не логируйте `get_secret_value()`, Authorization headers, токены или тела auth-запросов.
- Защищённые сервисы доверяют identity headers от Traefik (`trustForwardHeader: true`). Не публикуйте их напрямую без gateway и не принимайте `X-User-*` от непроверенных клиентов.
- JWT logout реализован через Redis blacklist. При изменении token logic сохраняйте проверку типа токена, срока действия, подписи и JTI.
- WebSocket market принимает query-параметр `token`, но не проверяет его; notification идентифицирует клиента только по `user_id` в пути и тоже не аутентифицирует соединение. Не описывайте эти endpoints как защищённые без добавления реальной проверки.
- Самоподписанные сертификаты и `api.insecure: true` у Traefik dashboard предназначены только для dev. Перед внешним развёртыванием замените TLS, basic-auth hash и пересмотрите доступность dashboard.
- Backend Docker images запускаются под отдельным непривилегированным `appuser`. Сохраняйте это свойство при изменении Dockerfile.
- Некоторые FastAPI-приложения дополнительно включают CORS `*`; фактический внешний CORS ограничен Traefik origins `app.localhost`. Не используйте внутреннюю permissive-конфигурацию как основание для публичного доступа.

## Развёртывание и наблюдаемость

Единственный описанный deployment path — multi-stage Docker images и Docker Compose. CI/CD workflows, Kubernetes manifests и отдельные production-конфигурации в репозитории отсутствуют. Backend images устанавливают зависимости через `uv sync --frozen --no-dev`; frontend собирается через `npm run build`, а production-образ запускает `node dist/index.cjs`.

Prometheus собирает метрики сервисов, Traefik, PostgreSQL, Redis и RabbitMQ каждые 15 секунд. Grafana provisioned через `grafana/provisioning/`. Локальные интерфейсы:

- SPA: `https://app.localhost`;
- API: `https://api.localhost`;
- Traefik dashboard: `http://localhost:8080`;
- Prometheus: `http://prometheus.localhost` (basic-auth);
- Grafana: `http://grafana.localhost`;
- RabbitMQ Management: `http://rabbitmq.localhost`.

Образы инфраструктуры часто используют `latest`, а состояние хранится в named volumes. Перед production-изменениями отдельно оценивайте воспроизводимость версий, резервное копирование и миграции схемы.
