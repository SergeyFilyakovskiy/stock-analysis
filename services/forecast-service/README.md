# forecast-service

Прогнозирование цен акций на 1–20 торговых дней вперёд по дневным OHLCV-свечам.
Три модели: наивный прогноз (baseline), ARIMA (анализ временных рядов),
градиентный бустинг `HistGradientBoostingRegressor` (ML). Результат — прогнозная
цена на каждый день горизонта и ~90% доверительный интервал.

**Результаты являются аналитической оценкой, не инвестиционной рекомендацией;
заранее заданная точность не гарантируется.**

## Архитектура

- FastAPI (`app/main.py`), порт 8000, маршруты `/api/v1/forecast/*`.
- SQLAlchemy 2 (async, asyncpg) + Alembic, БД `forecast_db`.
- Celery worker (`forecast-worker`, очередь `forecast`) и beat (`forecast-beat`):
  обучение, backtesting, формирование прогнозов, регламентное переобучение.
- OHLCV получает **только через gRPC market-service** (`GetOHLCV`, interval `1d`);
  прямого доступа к `market_db` нет.
- Файлы обученных моделей — в Docker-томе `forecast_models` (`/data/models`),
  метаданные и метрики — в `forecast_db`.
- События `forecast.completed` / `forecast.failed` публикуются в RabbitMQ
  topic exchange `forecast.events`; notification-service доставляет их
  пользователю по WebSocket. Frontend дополнительно polled статус каждые 3 с.
- JWT проверяется тем же секретом, что auth-service (claim `role`, тип `access`);
  Traefik forwardAuth выполняет проверку blacklist до запроса.

Слои: `domain` → `application` (commands/services) → `api/v1` → `infrastructure`
(db, grpc, messaging, ml). Пайплайн обучения (Extract → Validate → Transform →
Train → Evaluate → Register → Activate) реализован обработчиками application-слоя
и не зависит от Celery.

## Данные и модели

- Минимум истории: `FORECAST_MIN_HISTORY=250` дневных баров; меньше →
  типизированная ошибка `INSUFFICIENT_HISTORY`.
- Препроцессинг: сортировка, дедупликация, проверка цен/объёмов, хронологический
  split 70/15/15 (train/validation/test) без перемешивания.
- Признаки ML считаются только по данным ≤ даты наблюдения (без утечки будущего):
  доходности 1/2/3/5/10, лаги цены/доходности, close/SMA и close/EMA (5/10/20/50),
  RSI(14), MACD(12,26,9), ширина Bollinger(20), волатильность 5/10/20/50,
  изменение объёма, относительный объём к SMA(20).
- ARIMA: log(close), сетка {(0,1,1),(1,1,0),(1,1,1),(2,1,1)}, выбор по RMSE
  на validation, multi-step forecast, обратное преобразование, `conf_int(alpha=0.1)`.
- HGB: target — лог-доходность через h дней; direct-модель на каждый h (1..20);
  интервал — квантили 0.05/0.95 лог-ошибок на validation.
- `auto`: выбирается активная модель с наименьшим `validation_score` (RMSE validation).
  Test-метрики в выборе не участвуют.
- Календарь торговых дней: пн–пт без праздников (GAP-11).

## Переобучение

- Beat: еженедельно (`FORECAST_RETRAIN_DAY=sun`, `FORECAST_RETRAIN_HOUR=3` UTC)
  переобучаются все тикеры с активными моделями; ежедневно в 04:00 — проверка
  накопления ≥ `FORECAST_RETRAIN_NEW_BARS=5` новых свечей.
- Ручной запуск: `POST /api/v1/forecast/models/train` (analyst+).
- Идемпотентность: `Idempotency-Key` при создании задания; атомарный перевод
  `PENDING/FAILED → RUNNING`; advisory-блокировка PostgreSQL на обучение тикера.
- Сбой этапа → статус `FAILED` + текст ошибки в БД; повтор безопасен.
- Activate: новая версия активируется при улучшении validation; предыдущие версии
  сохраняются (`TRAINED`/`ARCHIVED`), возможен откат через activate (admin).

## API

Все маршруты под `/api/v1/forecast` (gateway `api.localhost`, JWT обязателен).

| Метод | Путь | Доступ | Назначение |
|---|---|---|---|
| POST | `/jobs` | user+ | Задание на прогноз (202, `Idempotency-Key`) |
| GET | `/jobs/{id}` | владелец/admin | Статус задания |
| GET | `/jobs` | admin | Все задания (limit/offset) |
| GET | `/results/{id}` | владелец/admin | Прогноз: точки, интервал, цена конца горизонта, абс./% изменение |
| GET | `/results/{id}/export` | владелец/admin | CSV |
| GET | `/history` | user+ | История прогнозов: фильтры ticker/model_type/status, сортировка, пагинация |
| GET | `/models` | user+ | Модели и версии (фильтры ticker/model_type/status) |
| GET | `/compare` | analyst+ | Сравнение активных моделей тикера |
| POST | `/models/train` | analyst+ | Обучение/переобучение (202) |
| POST | `/models/{id}/activate` | admin | Активация версии |
| POST | `/models/{id}/archive` | admin | Архивирование версии |
| POST | `/backtests` | analyst+ | Историческая проверка (202) |
| GET | `/backtests/{id}` | analyst+ (владелец/admin) | Результат backtesting с метриками |
| GET | `/roles/me` | user+ | Текущая роль |
| PUT/DELETE | `/roles/{user_id}` | admin | Локальное переопределение роли (DEC-01=B) |

Роли: `user` ⊂ `analyst` ⊂ `admin`. Базовая роль — из JWT; локальная таблица
`forecast_user_roles` переопределяет её в рамках сервиса (auth-service не изменяется).

OpenAPI: `/api/v1/forecast/docs` (через gateway с JWT). Health: `/health`
и `/api/v1/forecast/health`. Метрики Prometheus: `/metrics`.

## Переменные окружения

| Переменная | Назначение | Default |
|---|---|---|
| `POSTGRES_FORECAST_DB` | Имя БД | `forecast_db` |
| `REDIS_FORECAST_DB` | Redis DB (Celery backend) | `5` |
| `MARKET_SERVICE_HOST` / `MARKET_SERVICE_PORT` | gRPC market-service | `market-service` / `50051` |
| `FORECAST_MIN_HISTORY` | Минимум баров | `250` |
| `FORECAST_MAX_HORIZON` | Максимальный горизонт | `20` |
| `FORECAST_HISTORY_YEARS` | Окно истории, лет | `4` |
| `FORECAST_RETRAIN_NEW_BARS` | Порог новых свечей для переобучения | `5` |
| `FORECAST_RETRAIN_DAY` / `FORECAST_RETRAIN_HOUR` | Еженедельное переобучение | `sun` / `3` |
| `MODEL_STORAGE_PATH` | Каталог файлов моделей (том) | `/data/models` |

Также используются общие `POSTGRES_*`, `REDIS_*`, `RABBITMQ_*`, `JWT_SECRET`,
`JWT_ALGORITHM` (см. корневой `.env.example`).

## Запуск

В составе платформы: `docker compose up -d --build` из корня репозитория.
Миграции применяет `entrypoint.sh` API-контейнера (`alembic upgrade head`),
как в market/fundamental/portfolio; worker/beat запускаются с `SKIP_MIGRATIONS=1`.

Для существующего тома PostgreSQL создайте БД вручную (скрипт `db/init`
работает только при инициализации нового тома):

```bash
docker exec -it stock-analysis-timescaledb-1 psql -U postgres \
  -c "CREATE DATABASE forecast_db;"
docker exec -it stock-analysis-timescaledb-1 psql -U postgres -d forecast_db \
  -c 'CREATE EXTENSION IF NOT EXISTS "uuid-ossp";'
docker compose up -d forecast-service forecast-worker forecast-beat
```

Глубина дневной истории должна быть ≥ 250 баров. Разовая загрузка за 4 года:

```bash
# реальные дневные OHLCV Yahoo Finance (без ключей; нужен MOCK_DATA_PROVIDERS=0)
python3 yahoo_bootstrap.py | \
  docker exec -i stock-analysis-timescaledb-1 psql -U postgres -d market_db -v ON_ERROR_STOP=1

# либо через провайдеры проекта (mock или live с квотами)
docker compose exec -T market-worker celery -A app.workers.celery_app \
  call workers.backfill_daily_bars --kwargs '{"years": 4}'
```

Локально (нужны доступные PostgreSQL/Redis/RabbitMQ и gRPC market-service):

```bash
uv sync --frozen
uv run alembic upgrade head
uv run uvicorn app.main:app --reload --port 8000
uv run celery -A app.workers.celery_app worker --loglevel=info --concurrency=1
uv run celery -A app.workers.celery_app beat --loglevel=info
```

## Тесты

```bash
uv run --frozen pytest -q
```

Unit: препроцессинг, признаки (отсутствие утечки будущего), календарь, метрики,
тренеры и интервалы, реестр моделей, обработчики заданий/backtest, Celery-задачи
(включая сбой этапа). API: RBAC-матрица трёх ролей, идемпотентность, фильтры,
CSV, роли. Интеграционные тесты БД используют in-memory SQLite (aiosqlite),
gRPC/RabbitMQ подменяются fakes — Docker не требуется.
