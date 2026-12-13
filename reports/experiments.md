# Эксперименты: naive vs ARIMA vs градиентный бустинг

Дата: 2026-12-13. Данные: **mock-режим** (`MOCK_DATA_PROVIDERS=1`), детерминированные дневные свечи market-service, 1042 бара на тикер (≈4 года, backfill `workers.backfill_daily_bars`). Горизонт backtesting: 10 торговых дней, 3 исторические точки отсечения (origins), окно обучения — вся доступная история до точки отсечения. Метрики в ценовой шкале.

**Точность не гарантируется и не обещается**: цифры ниже относятся к синтетическим mock-данным и характеризуют работу пайплайна, а не ожидаемое качество на реальных котировках. Прогнозы — аналитическая оценка, не инвестиционная рекомендация.

## Backtesting (out-of-sample, несколько исторических дат)

Средние по горизонтам 1–10 (horizon=0 в CSV):

| Тикер | Модель | MAE | RMSE | MAPE, % | Direction accuracy |
|---|---|---|---|---|---|
| AAPL | naive | 10.2532 | 11.7880 | 26.092 | 0.000 |
| AAPL | arima | 10.1371 | 11.1709 | 26.324 | 0.700 |
| AAPL | hgb | 1.4100 | 1.6181 | 3.680 | 0.933 |
| MSFT | naive | 74.5300 | 84.3782 | 20.099 | 0.000 |
| MSFT | arima | 77.8539 | 87.4891 | 20.934 | 0.033 |
| MSFT | hgb | 11.6987 | 14.4154 | 3.112 | 0.933 |
| NVDA | naive | 77.9146 | 90.0269 | 22.780 | 0.000 |
| NVDA | arima | 69.7976 | 80.6860 | 20.810 | 0.767 |
| NVDA | hgb | 14.4437 | 15.6743 | 4.186 | 0.967 |

Полные данные по горизонтам 1–10: `reports/experiments.csv`.

## Метрики обученных версий (validation / test)

Средние по горизонтам (horizon=0), активные и предыдущие версии:

| Тикер | Модель | Версия | Статус | Split | MAE | RMSE | MAPE, % | Dir. acc. |
|---|---|---|---|---|---|---|---|---|
| AAPL | hgb | v2 | ARCHIVED | validation | 15.8597 | 18.4672 | 41.373 | 0.428 |
| AAPL | hgb | v2 | ARCHIVED | test | 15.7824 | 18.3672 | 41.178 | 0.436 |
| AAPL | arima | v2 | TRAINED | validation | 9.7623 | 9.7623 | 29.829 | 0.150 |
| AAPL | arima | v2 | TRAINED | test | 8.4746 | 8.4746 | 23.591 | 0.700 |
| AAPL | naive | v2 | ACTIVE | validation | 9.3186 | 10.7151 | 23.369 | 0.000 |
| AAPL | naive | v2 | ACTIVE | test | 9.2728 | 10.6647 | 23.251 | 0.000 |
| AAPL | hgb | v1 | TRAINED | validation | 15.8597 | 18.4672 | 41.373 | 0.428 |
| AAPL | hgb | v1 | TRAINED | test | 15.7824 | 18.3672 | 41.178 | 0.436 |
| AAPL | arima | v1 | ACTIVE | validation | 9.7623 | 9.7623 | 29.829 | 0.150 |
| AAPL | arima | v1 | ACTIVE | test | 8.4746 | 8.4746 | 23.591 | 0.700 |
| AAPL | naive | v1 | TRAINED | validation | 9.3186 | 10.7151 | 23.369 | 0.000 |
| AAPL | naive | v1 | TRAINED | test | 9.2728 | 10.6647 | 23.251 | 0.000 |
| MSFT | hgb | v2 | ACTIVE | validation | 148.8883 | 171.9305 | 40.539 | 0.435 |
| MSFT | hgb | v2 | ACTIVE | test | 152.5273 | 178.2150 | 41.680 | 0.426 |
| MSFT | arima | v2 | ACTIVE | validation | 84.3792 | 84.3792 | 26.473 | 0.850 |
| MSFT | arima | v2 | ACTIVE | test | 58.3106 | 58.3106 | 15.181 | 0.600 |
| MSFT | naive | v3 | TRAINED | validation | 86.9473 | 99.9194 | 22.838 | 0.000 |
| MSFT | naive | v3 | TRAINED | test | 89.1262 | 102.6274 | 23.453 | 0.000 |
| MSFT | hgb | v1 | TRAINED | validation | 148.8883 | 171.9305 | 40.539 | 0.435 |
| MSFT | hgb | v1 | TRAINED | test | 152.5273 | 178.2150 | 41.680 | 0.426 |
| MSFT | arima | v1 | TRAINED | validation | 84.3792 | 84.3792 | 26.473 | 0.850 |
| MSFT | arima | v1 | TRAINED | test | 58.3106 | 58.3106 | 15.181 | 0.600 |
| MSFT | naive | v2 | TRAINED | validation | 86.9473 | 99.9194 | 22.838 | 0.000 |
| MSFT | naive | v2 | TRAINED | test | 89.1262 | 102.6274 | 23.453 | 0.000 |
| MSFT | naive | v1 | ACTIVE | validation | 86.9473 | 99.9194 | 22.838 | 0.000 |
| MSFT | naive | v1 | ACTIVE | test | 89.1262 | 102.6274 | 23.453 | 0.000 |
| NVDA | hgb | v1 | ACTIVE | validation | 141.0748 | 165.1941 | 41.695 | 0.424 |
| NVDA | hgb | v1 | ACTIVE | test | 140.4611 | 161.6268 | 41.331 | 0.430 |
| NVDA | arima | v1 | ACTIVE | validation | 79.7868 | 79.7868 | 27.645 | 0.100 |
| NVDA | arima | v1 | ACTIVE | test | 85.2446 | 85.2446 | 27.999 | 0.800 |
| NVDA | naive | v1 | ACTIVE | validation | 83.1387 | 95.4140 | 23.569 | 0.000 |
| NVDA | naive | v1 | ACTIVE | test | 81.3959 | 93.9165 | 23.084 | 0.000 |

Полные данные: `reports/model_metrics.csv`.

## Методика

- Препроцессинг: сортировка/дедупликация, валидация цен и объёмов, минимум 250 наблюдений; хронологический split 70/15/15 без перемешивания.
- Признаки на дату t — только по данным ≤ t (тест отсутствия утечки будущего).
- ARIMA: log(close), сетка {(0,1,1),(1,1,0),(1,1,1),(2,1,1)}, выбор по RMSE validation; интервал — conf_int(alpha=0.1).
- HGB: HistGradientBoostingRegressor, target — лог-доходность через h дней, direct-модель на каждый h; интервал — квантили 0.05/0.95 ошибок validation.
- Наивная модель: цена = последний close; интервал по квантилям исторических лог-ошибок.
- `auto` выбирает модель по validation RMSE; test-метрики в выборе не участвуют.
- Backtesting: для каждой точки отсечения модель обучается на истории до неё и сравнивается с фактически наступившими ценами (horizon 1..10).

## Наблюдения

- AAPL: наименьший backtest RMSE — **hgb** (1.6181).
- MSFT: наименьший backtest RMSE — **hgb** (14.4154).
- NVDA: наименьший backtest RMSE — **hgb** (15.6743).
- Direction accuracy наивной модели = 0 ожидаем: прогноз равен базовой цене,
  предсказанное направление всегда 0 и не совпадает с фактическим движением.
- Преимущество HGB на этих данных объясняется детерминированным mock-генератором
  (устойчивые паттерны, доступные лаговым/техническим признакам). На реальных
  котировках картина может быть иной; naive/ARIMA могут оказаться конкурентоспособнее.
- На синтетических данных с выраженным трендом/шумом наивная модель может оказаться
  конкурентоспособной: это ожидаемо и отражается в метриках без подгонки.

## Воспроизведение

```bash
docker compose exec -T market-worker celery -A app.workers.celery_app \
  call workers.backfill_daily_bars --kwargs '{"years": 4}'
# затем POST /api/v1/forecast/backtests (analyst+) для naive/arima/hgb
# и GET /api/v1/forecast/backtests/{id} — метрики по горизонтам
```
