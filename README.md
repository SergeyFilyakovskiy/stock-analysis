# Stock Analysis Platform

Микросервисная платформа для анализа фондового рынка. Предоставляет котировки в реальном времени, исторические OHLCV-данные, фундаментальный и технический анализ, прогнозирование цен (naive / ARIMA / градиентный бустинг), управление портфелем и уведомления через WebSocket.

## Архитектура

```
                            ┌────────────────────────────────┐
                            │       Traefik v3 (gateway)      │
                            │  api.localhost · app.localhost  │
                            └───────────────┬────────────────┘
                                            │ JWT forwardAuth → auth-service
      ┌──────────┬──────────┬───────────────┼──────────────┬───────────┐
      │          │          │               │              │           │
 ┌────▼───┐ ┌────▼────┐ ┌───▼───────┐  ┌────▼──────┐  ┌────▼─────┐  ┌───▼──────┐
 │  auth  │ │ market  │ │fundamental│  │ technical │  │portfolio │  │ forecast │
 │service │ │ service │ │  service  │  │  service  │  │ service  │  │ service  │
 └────────┘ └────┬────┘ └───┬───────┘  └────┬──────┘  └────┬─────┘  └───┬──────┘
                 │          │               │              │            │
                 │◄─────────┴───────────────┴──────────────┴────────────
                 │  gRPC :50051 (клиенты: fundamental, technical,
                 │               portfolio, forecast)
                 │
          Celery worker + beat (market · fundamental · forecast)
                 │
   ┌─────────────┼──────────────────────────┐
   │             │                          │
TimescaleDB   Redis 7                 RabbitMQ 3.13
(pg16)        (кэш · JWT blacklist ·  (market.events ·
 market_db ·   pub/sub)                portfolio.events ·
 auth_db ·                             forecast.events)
 analysis_db ·                              │
 portfolio_db ·                      ┌──────▼───────────┐
 forecast_db                         │notification-     │
                                     │service /ws/{uid} │
                                     └──────────────────┘
```

Артефакты обученных моделей forecast-service хранятся в Docker-томе
`forecast_models` (`/data/models`), метаданные и метрики — в `forecast_db`.

### Сервисы

| Сервис | Порт (внутренний) | Описание |
|---|---|---|
| `auth-service` | 8000 | Регистрация, JWT-аутентификация, OAuth (Google, GitHub) |
| `market-service` | 8000 / 50051 | Котировки, OHLCV, дивиденды, индексы; gRPC-сервер |
| `fundamental-service` | 8000 | Финансовые отчёты, оценка (DCF, EV/EBITDA, P/E), скринер |
| `technical-service` | 8000 | Индикаторы (SMA, EMA, RSI, MACD, Bollinger), паттерны |
| `portfolio-service` | 8000 | Портфели, транзакции, вотчлисты, ценовые алерты |
| `forecast-service` | 8000 | Наивный прогноз, ARIMA, градиентный бустинг, backtesting |
| `notification-service` | 8000 | WebSocket-доставка событий: алерты, отчёты, forecast.completed/failed |

### Инфраструктура

| Компонент | Назначение |
|---|---|
| Traefik v3 | API Gateway, TLS, rate-limit, CORS, JWT forwardAuth |
| TimescaleDB (pg16) | Хранение OHLCV, финансовых отчётов, портфелей |
| Redis 7 | Кэш цен, JWT-блэклист, pub/sub для WebSocket |
| RabbitMQ 3.13 | Асинхронные события между сервисами |
| Celery + Beat | Периодическая загрузка рыночных данных (market), импорт отчётов (fundamental), переобучение моделей (forecast) |
| Том `forecast_models` | Файлы обученных моделей forecast-service |
| Prometheus + Grafana | Мониторинг и дашборды |

---

## Быстрый старт

### Требования

- Docker ≥ 25 и Docker Compose v2
- TLS-сертификаты для Traefik (самоподписанные для dev)

### 1. Клонировать репозиторий

```bash
git clone https://github.com/SergeyFilyakovskiy/stock-analysis.git
cd stock-analysis
```

### 2. Настроить переменные окружения

```bash
cp .env.example .env
```

Заполнить `.env` (обязательные поля описаны в разделе [Переменные окружения](#переменные-окружения)).

### 3. Сгенерировать TLS-сертификаты

```bash
mkdir -p traefik/certs
openssl req -x509 -newkey rsa:4096 -keyout traefik/certs/key.pem \
  -out traefik/certs/cert.pem -days 365 -nodes \
  -subj "/CN=localhost"
```

### 4. Настроить basic-auth для Prometheus

```bash
# Установить htpasswd (apache2-utils / httpd-tools)
htpasswd -nB admin
# Вставить полученную строку в traefik/dynamic/middlewares.yml → basic-auth.users
```

### 5. Добавить локальные хосты

```bash
# /etc/hosts
127.0.0.1  api.localhost app.localhost grafana.localhost prometheus.localhost rabbitmq.localhost
127.0.0.1  docs-auth.localhost docs-market.localhost docs-fundamental.localhost
127.0.0.1  docs-technical.localhost docs-portfolio.localhost docs-notification.localhost
```

### 6. Запустить

```bash
docker compose up -d
```

Миграции БД запускаются автоматически через `entrypoint.sh` при старте auth-service, market-service, fundamental-service, portfolio-service и forecast-service. Для market и forecast worker/beat повторное применение миграций отключено (`SKIP_MIGRATIONS=1`).

`db/init/01_create_databases.sql` создаёт `forecast_db` только при инициализации **нового** тома PostgreSQL. Для существующего тома:

```bash
docker exec -it stock-analysis-timescaledb-1 psql -U postgres -c "CREATE DATABASE forecast_db;"
docker exec -it stock-analysis-timescaledb-1 psql -U postgres -d forecast_db \
  -c 'CREATE EXTENSION IF NOT EXISTS "uuid-ossp";'
docker compose up -d forecast-service forecast-worker forecast-beat
```

Для прогнозирования нужно ≥ 250 дневных баров на тикер. Варианты наполнения истории:

```bash
# Реальные дневные OHLCV за 4 года из публичного Yahoo Finance (без ключей).
# Требует MOCK_DATA_PROVIDERS=0, иначе beat перезапишет бары моками.
python3 yahoo_bootstrap.py | \
  docker exec -i stock-analysis-timescaledb-1 psql -U postgres -d market_db -v ON_ERROR_STOP=1

# Либо через провайдеры проекта (mock-режим или live с квотами Massive/AV):
docker compose exec -T market-worker celery -A app.workers.celery_app \
  call workers.backfill_daily_bars --kwargs '{"years": 4}'
```

Текущее состояние данных: реальные дневные OHLCV Yahoo Finance по 20 тикерам
и индексам SPX/DJI/VIX/NDX (`yahoo_bootstrap.py indices`), intraday-бары
(`yahoo_bootstrap.py intraday`: 1m — 7 дней, 5m — 60 дней, 1h — 730 дней,
окна не пересекаются с дневными). `MOCK_DATA_PROVIDERS=0`; mock-генератор
оставлен для offline-проверок. Финансовые отчёты fundamental пока
mock-происхождения: реальные упираются в квоту Alpha Vantage 25 запросов/день.
Оценка качества моделей на внешнем Kaggle-датасете — `evaluate_forecast.py`
(результаты в `reports/`).

---

## Переменные окружения

| Переменная | Описание | Пример |
|---|---|---|
| `POSTGRES_USER` | Пользователь PostgreSQL | `postgres` |
| `POSTGRES_PASSWORD` | Пароль PostgreSQL | — |
| `REDIS_PASSWORD` | Пароль Redis | — |
| `RABBITMQ_PASSWORD` | Пароль RabbitMQ | — |
| `JWT_SECRET` | Секрет для подписи JWT | случайная строка ≥ 32 символа |
| `JWT_ALGORITHM` | Алгоритм JWT | `HS256` |
| `JWT_ACCESS_EXPIRE` | TTL access-токена (секунды) | `900` |
| `JWT_REFRESH_EXPIRE` | TTL refresh-токена (секунды) | `2592000` |
| `GOOGLE_CLIENT_ID` | Google OAuth client ID | — |
| `GOOGLE_CLIENT_SECRET` | Google OAuth client secret | — |
| `GITHUB_CLIENT_ID` | GitHub OAuth client ID | — |
| `GITHUB_CLIENT_SECRET` | GitHub OAuth client secret | — |
| `ALPHA_VANTAGE_API_KEY` | Ключ Alpha Vantage | — |
| `POLYGON_API_KEY` | Ключ Polygon.io | — |
| `GRAFANA_ADMIN_PASSWORD` | Пароль admin в Grafana | — |
| `PRICE_FETCH_INTERVAL_SECONDS` | Интервал опроса цен Celery | `60` |
| `MARKET_SERVICE_HOST` | Хост gRPC market-service | `market-service` |
| `MARKET_SERVICE_PORT` | Порт gRPC market-service | `50051` |
| `POSTGRES_FORECAST_DB` | БД forecast-service | `forecast_db` |
| `REDIS_FORECAST_DB` | Redis DB forecast (Celery backend) | `5` |
| `FORECAST_MIN_HISTORY` | Минимум дневных баров для обучения | `250` |
| `FORECAST_MAX_HORIZON` | Максимальный горизонт прогноза | `20` |
| `FORECAST_HISTORY_YEARS` | Окно загружаемой истории, лет | `4` |
| `FORECAST_RETRAIN_NEW_BARS` | Порог новых свечей для переобучения | `5` |
| `FORECAST_RETRAIN_DAY` / `FORECAST_RETRAIN_HOUR` | Еженедельное переобучение | `sun` / `3` |
| `MODEL_STORAGE_PATH` | Каталог файлов моделей (Docker-том) | `/data/models` |

---

## API

Все запросы идут через `https://api.localhost`. Защищённые эндпоинты требуют заголовка:

```
Authorization: Bearer <access_token>
```

### Auth — `/api/v1/auth`

| Метод | Путь | Описание | Авторизация |
|---|---|---|---|
| `POST` | `/register` | Регистрация | — |
| `POST` | `/login` | Вход, возвращает access + refresh токены | — |
| `POST` | `/logout` | Выход (инвалидирует токены) | ✓ |
| `POST` | `/refresh` | Обновление access-токена | — |
| `GET` | `/profile` | Профиль текущего пользователя | ✓ |
| `GET` | `/verify` | Верификация токена (используется Traefik forwardAuth) | ✓ |
| `GET` | `/oauth/google` | Редирект на Google OAuth | — |
| `GET` | `/oauth/google/callback` | Callback Google OAuth | — |
| `GET` | `/oauth/github` | Редирект на GitHub OAuth | — |
| `GET` | `/oauth/github/callback` | Callback GitHub OAuth | — |

### Market — `/api/v1/market`

| Метод | Путь | Описание |
|---|---|---|
| `GET` | `/securities` | Список бумаг (поиск по тикеру и названию) |
| `GET` | `/securities/{ticker}` | Детали бумаги |
| `GET` | `/securities/{ticker}/history` | OHLCV история (`interval`: `1m`, `5m`, `15m`, `30m`, `1h`, `4h`, `1d`, `1w`) |
| `GET` | `/securities/{ticker}/last-price` | Последняя цена |
| `GET` | `/dividends/{ticker}` | Дивиденды |
| `GET` | `/indices` | Индексы |
| `GET` | `/overview` | Обзор рынка |
| `WS` | `wss://api.localhost/ws/stream/{ticker}?token=<jwt>` | Стрим цены в реальном времени |

### Fundamental — `/api/v1/fundamental`

| Метод | Путь | Описание |
|---|---|---|
| `GET` | `/companies/{ticker}` | Метрики компании |
| `GET` | `/companies/{ticker}/reports` | Финансовые отчёты |
| `GET` | `/screener` | Скринер по фундаментальным показателям |
| `GET` | `/compare` | Сравнение нескольких компаний |

### Technical — `/api/v1/technical`

| Метод | Путь | Описание |
|---|---|---|
| `GET` | `/indicators/{ticker}` | Технические индикаторы (SMA, EMA, RSI, MACD, Bollinger) |
| `GET` | `/patterns/{ticker}` | Свечные паттерны |
| `GET` | `/signals/{ticker}` | Торговые сигналы |

### Portfolio — `/api/v1/portfolio`

| Метод | Путь | Описание |
|---|---|---|
| `GET/POST` | `/portfolios` | Список / создание портфеля |
| `GET/DELETE` | `/portfolios/{id}` | Детали / удаление |
| `GET/POST` | `/portfolios/{id}/transactions` | Транзакции |
| `GET` | `/portfolios/{id}/analytics` | Аналитика (P&L, состав) |
| `GET/POST/DELETE` | `/watchlists` | Вотчлисты |
| `GET/POST/DELETE` | `/alerts` | Ценовые алерты |

### Forecast — `/api/v1/forecast`

Прогноз цен на 1–20 торговых дней: наивная модель, ARIMA, градиентный бустинг;
доверительный интервал, метрики, backtesting, переобучение. Роли: `user` ⊂ `analyst` ⊂ `admin`.
Подробно: `services/forecast-service/README.md`.

| Метод | Путь | Описание | Доступ |
|---|---|---|---|
| `POST` | `/jobs` | Задание на прогноз (`Idempotency-Key`) | user+ |
| `GET` | `/jobs/{id}` | Статус задания | владелец/admin |
| `GET` | `/jobs` | Все задания | admin |
| `GET` | `/results/{id}` | Прогноз: точки, интервал, изменение цены | владелец/admin |
| `GET` | `/results/{id}/export` | Экспорт CSV | владелец/admin |
| `GET` | `/history` | История с фильтрами/сортировкой/пагинацией | user+ |
| `GET` | `/models` | Модели и версии | user+ |
| `GET` | `/compare` | Сравнение активных моделей | analyst+ |
| `POST` | `/models/train` | Обучение / переобучение | analyst+ |
| `POST` | `/models/{id}/activate` | Активация версии | admin |
| `POST` | `/models/{id}/archive` | Архивирование версии | admin |
| `POST` | `/backtests` | Историческая проверка | analyst+ |
| `GET` | `/backtests/{id}` | Результат backtesting | analyst+ |
| `GET` | `/roles/me` | Текущая роль | user+ |
| `PUT/DELETE` | `/roles/{user_id}` | Локальное переопределение роли | admin |

---

## OAuth — настройка

### Google

1. [Google Cloud Console](https://console.cloud.google.com) → Credentials → OAuth 2.0 Client IDs
2. Authorized redirect URIs:
   ```
   https://api.localhost/api/v1/auth/oauth/google/callback
   ```
3. Вставить `GOOGLE_CLIENT_ID` и `GOOGLE_CLIENT_SECRET` в `.env`

### GitHub

1. GitHub → Settings → Developer settings → OAuth Apps → New OAuth App
2. Authorization callback URL:
   ```
   https://api.localhost/api/v1/auth/oauth/github/callback
   ```
3. Вставить `GITHUB_CLIENT_ID` и `GITHUB_CLIENT_SECRET` в `.env`

---

## Прогнозирование — руководство пользователя

Страница **«Forecast»** в SPA (`https://app.localhost`, пункт меню Forecast):

1. Выберите инструмент поиском или введите тикер (например, `AAPL`).
2. Выберите модель: `Auto` (лучшая по validation), `Naive`, `ARIMA` или
   `Gradient boosting`; горизонт — 1–20 торговых дней.
3. Нажмите **Run forecast**. Статус задания обновляется каждые 3 секунды;
   о готовности приходит WebSocket-уведомление.
4. Результат: график истории и прогноза с доверительным интервалом (~90%),
   ожидаемая цена на конец горизонта, абсолютное и процентное изменение,
   таблица сравнения моделей с метриками (validation/test отдельно),
   период обучения. Кнопка **CSV** выгружает прогноз.
5. Внизу — история прогнозов с фильтром по модели и пагинацией; **Open**
   открывает сохранённый результат.

Если активной модели ещё нет, она обучается автоматически при первом запуске
(нужно ≥ 250 дневных баров истории). При нехватке данных или недоступности
market-service задание получает статус `FAILED` с текстом ошибки; повтор безопасен.

**Аналитик** дополнительно видит секцию **Backtesting** на странице Forecast
(модель, горизонт, число исторических отсечений, таблица метрик out-of-sample),
кнопку **Train models** и страницу **Compare**. **Администратор** — секцию
**All forecast jobs**, активацию/архивирование версий моделей и страницу
**Admin** (`/#/admin`): управление платформенными ролями пользователей и
forecast-переопределениями ролей.

Сессия переживает перезагрузку страницы (Ctrl+R): refresh-токен хранится
в sessionStorage вкладки, access-токен — только в памяти; при истечении
access-токена запросы автоматически обновляют пару токенов.

Тёмная/светлая тема переключается кнопкой в сайдбаре (блок **Theme**) и на
странице входа; выбор сохраняется в localStorage и применяется до первой
отрисовки. Графики перерисовываются под активную тему.

**Личный кабинет** — страница **Profile** (`/#/profile`): аватар, имя, bio,
URL аватара (сохранение через `PATCH /api/v1/auth/me/profile`), смена пароля
с проверкой текущего (`POST /api/v1/auth/me/password`), роль и статус
верификации, выход из сессии.

**Уведомления**: SPA подписана на WebSocket notification-service
(`/ws/{user_id}`) и показывает тосты о срабатывании ценовых алертов,
публикации отчётов и готовности/сбое прогнозов; при обрыве соединения
переподключение с экспоненциальной задержкой. Статус заданий прогноза
дополнительно polled каждые 3 секунды.

Модели переобучаются по расписанию (еженедельно и при накоплении новых свечей);
лучшая по validation версия активируется автоматически, предыдущие сохраняются
для сравнения и отката.

> Прогнозы — аналитическая оценка на исторических данных, не инвестиционная
> рекомендация. Точность не гарантируется; результаты экспериментов —
> в `reports/experiments.md`.

---

## Мониторинг

| Интерфейс | URL |
|---|---|
| Traefik Dashboard | http://localhost:8080 |
| Prometheus | http://prometheus.localhost (basic-auth) |
| Grafana | http://grafana.localhost (admin / `GRAFANA_ADMIN_PASSWORD`) |
| RabbitMQ Management | http://rabbitmq.localhost |

Список публичных URL, состояние контейнеров, API-префиксы и адреса Swagger можно вывести командой:

```bash
python3 show_urls.py
```

---

## Структура репозитория

```
stock-analysis/
├── services/
│   ├── auth-service/        # Аутентификация и авторизация
│   ├── market-service/      # Рыночные данные + Celery workers
│   ├── fundamental-service/ # Фундаментальный анализ
│   ├── technical-service/   # Технический анализ
│   ├── portfolio-service/   # Портфели и алерты
│   ├── forecast-service/    # Прогнозы: naive / ARIMA / градиентный бустинг
│   └── notification-service/# WebSocket уведомления
├── frontend/                # React + TypeScript SPA
├── traefik/
│   ├── traefik.yml          # Основная конфигурация Traefik
│   ├── dynamic/
│   │   ├── middlewares.yml  # Rate-limit, CORS, JWT, basic-auth
│   │   └── tsl.yml          # TLS-сертификаты
│   └── certs/               # cert.pem + key.pem (gitignored)
├── db/
│   └── init/                # SQL-скрипт создания баз данных
├── prometheus/
│   └── prometheus.yml       # Конфигурация сбора метрик
├── grafana/
│   └── provisioning/        # Дашборды и источники данных
├── docker-compose.yml
├── Makefile                 # тесты, отладочный запуск, Docker-команды
├── yahoo_bootstrap.py       # загрузка реальных OHLCV Yahoo (daily/indices/intraday)
├── evaluate_forecast.py     # walk-forward оценка моделей на Kaggle-датасете
├── mock_bootstrap.py        # наполнение mock-данными (offline-проверки)
├── show_urls.py             # список URL платформы
└── .env.example
```

---

## Разработка

### Makefile — тесты и отладка

```bash
make help                 # список всех команд
make test                 # pytest всех backend-сервисов
make test-forecast        # один сервис: auth/market/fundamental/technical/portfolio/notification/forecast
make test-forecast ARGS="-k rbac -x"
make run-forecast         # uvicorn --reload для отладки (порты 8001–8007, см. Makefile)
make worker-forecast      # Celery worker локально (также beat-forecast, worker-market, beat-market)
make migrate-forecast     # alembic upgrade head (также migrate-all)
make logs SVC=forecast-service   # логи; также restart, exec, build, up, down, ps
make backfill YEARS=4     # загрузка дневной истории для прогнозов
make frontend-check-docker       # tsc в Node 20 (host npm 9.x не поддерживает alias-зависимости)
```

### Запуск отдельного сервиса локально

```bash
cd services/auth-service
uv sync
uv run uvicorn app.main:app --reload --port 8000
```

### Миграции

```bash
cd services/market-service
uv run alembic upgrade head
```

### Celery worker (market-service)

```bash
uv run celery -A app.workers.celery_app worker --loglevel=info
uv run celery -A app.workers.celery_app beat --loglevel=info
```

---

## Технологический стек

**Backend:** Python 3.12+, FastAPI, SQLAlchemy 2, Alembic, python-jose, authlib, Celery, gRPC;
forecast-service: statsmodels (ARIMA), scikit-learn (HistGradientBoostingRegressor), joblib  
**Frontend:** React 18, TypeScript, Vite, Tailwind CSS, shadcn/ui, lightweight-charts  
**Инфраструктура:** Docker Compose, Traefik v3, TimescaleDB (pg16), Redis 7, RabbitMQ 3.13  
**Мониторинг:** Prometheus, Grafana, postgres-exporter, redis-exporter
