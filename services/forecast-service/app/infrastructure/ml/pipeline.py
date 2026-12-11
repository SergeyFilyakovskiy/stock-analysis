"""
Ядро ETL/ML-пайплайна: Extract → Validate → Transform → Train → Evaluate →
Register → Activate. Реализовано как чистые функции, независимые от Celery,
чтобы пайплайн можно было перенести в другой оркестратор без изменения алгоритмов.

Синхронные (блокирующие) — вызываются из Celery-worker'а.
"""
from __future__ import annotations

import asyncio
import logging
import uuid
from datetime import date, datetime, timezone

import numpy as np
import pandas as pd
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.core.config import settings
from app.domain.exceptions import ModelTrainingError
from app.domain.value_objects import ModelStatus, ModelType
from app.infrastructure.db.models import (
    BacktestRunORM,
    ForecastJobORM,
    ForecastModelORM,
    ForecastORM,
    ForecastPointORM,
    ModelMetricsORM,
)
from app.infrastructure.grpc_client.market_client import MarketServiceClient
from app.infrastructure.ml import metrics as mtr
from app.infrastructure.ml import models as mdl
from app.infrastructure.ml.preprocessing import (
    build_features,
    candles_to_frame,
    chronological_split,
    next_trading_dates,
    validate_ohlcv,
)
from app.infrastructure.ml.registry import (
    artifact_path,
    next_version_sync,
    save_artifact,
)

logger = logging.getLogger(__name__)

SYNC_URL = settings.db_sync_url


def _sync_session() -> Session:
    engine = create_engine(SYNC_URL)
    return Session(engine)


# ── Extract / Validate ────────────────────────────────────────────────────────

def extract_ohlcv(ticker: str, limit: int = 504) -> pd.DataFrame:
    """Extract: дневные OHLCV через gRPC market-service (без прямого доступа к market_db)."""
    client = MarketServiceClient()
    candles = asyncio.run(client.get_daily_ohlcv(ticker, limit=limit))
    df = candles_to_frame(candles)
    return validate_ohlcv(df, settings.MIN_HISTORY_OBSERVATIONS)


# ── Train ─────────────────────────────────────────────────────────────────────

def train_models(df: pd.DataFrame, horizons: list[int]) -> dict[str, dict]:
    """
    Обучение кандидатов для каждого типа модели.
    Возвращает {model_type: {"metrics": Metrics, "artifact": bundle|None, "params": dict}}.
    """
    split = chronological_split(df, max(horizons))
    result: dict[str, dict] = {}

    # naive — не обучается, метрики на валидации по правилу "цена = последняя"
    result[ModelType.NAIVE] = _eval_naive(split, horizons)

    try:
        result[ModelType.ARIMA] = _train_arima(split, horizons)
    except ModelTrainingError as e:
        logger.warning("ARIMA training failed: %s", e)

    try:
        result[ModelType.GBM] = _train_gbm(split, horizons)
    except ModelTrainingError as e:
        logger.warning("GBM training failed: %s", e)

    return result


def _forecast_prices_from_train(train: pd.DataFrame, val: pd.DataFrame,
                                h: int, forecaster) -> tuple[np.ndarray, np.ndarray]:
    """Walk-forward на валидации: для каждой даты origins <= len(val)-h предсказываем h шагов."""
    closes_all = pd.concat([train, val], ignore_index=True)
    n_train = len(train)
    preds, actuals, bases = [], [], []
    for i in range(n_train, n_train + len(val) - h + 1):
        window = closes_all.iloc[: i + 1]
        fc = forecaster(window, h)
        preds.append(fc[-1])
        bases.append(float(window["close"].iloc[-1]))
        actuals.append(float(closes_all["close"].iloc[i + h]))
    return np.array(preds), np.array(actuals), np.array(bases)


def _eval_naive(split, horizons: list[int]) -> dict:
    per_h = []
    for h in horizons:
        def f(window, hh, ):
            last = float(window["close"].iloc[-1])
            return [last] * hh
        preds, actuals, bases = _forecast_prices_from_train(
            split.train, split.validation, h, f
        )
        per_h.append(mtr.evaluate(actuals, preds, bases))
    return {
        "metrics": mtr.mean_metrics(per_h),
        "per_horizon": {h: m.as_dict() for h, m in zip(horizons, per_h)},
        "artifact": None,
        "params": {},
    }


def _train_arima(split, horizons: list[int]) -> dict:
    train_log = np.log(split.train["close"].to_numpy(dtype=float))
    fitted, order, _ = mdl.fit_arima(train_log, max(horizons))

    def arima_forecaster(window: pd.DataFrame, h: int) -> list[float]:
        lg = np.log(window["close"].to_numpy(dtype=float))
        f, _, _ = mdl.fit_arima(lg, h, grid=[order])  # фиксированная выбранная конфигурация
        return mdl.arima_forecast(f, h).prices

    per_h, per_h_raw = [], {}
    for h in horizons:
        preds, actuals, bases = _forecast_prices_from_train(
            split.train, split.validation, h, arima_forecaster
        )
        m = mtr.evaluate(actuals, preds, bases)
        per_h.append(m)
        per_h_raw[h] = m.as_dict()

    last_date = split.validation["date"].iloc[-1].date()
    return {
        "metrics": mtr.mean_metrics(per_h),
        "per_horizon": {h: v for h, v in per_h_raw.items()},
        "artifact": {"kind": "arima-order"},
        "params": {"order": list(order), "validation_last_date": last_date.isoformat()},
    }


def _train_gbm(split, horizons: list[int]) -> dict:
    full = pd.concat([split.train, split.validation], ignore_index=True)
    X = build_features(full)
    mask = X.notna().all(axis=1)
    X = X[mask].reset_index(drop=True)
    close_full = full["close"].to_numpy(dtype=float)[mask.to_numpy()]
    dates = full["date"][mask].reset_index(drop=True)

    # границы выборок в пространстве признаков после NaN-фильтра
    train_dates_end = split.train["date"].iloc[-1]
    val_dates_start = split.validation["date"].iloc[0]
    val_dates_end = split.validation["date"].iloc[-1]
    tr_idx = (dates <= train_dates_end).to_numpy()
    va_idx = ((dates >= val_dates_start) & (dates <= val_dates_end)).to_numpy()

    models_by_h = {}
    per_h, per_h_raw = [], {}
    log_close = np.log(close_full)
    for h in horizons:
        y = pd.Series(log_close).shift(-h) - pd.Series(log_close)
        trm = tr_idx & np.arange(len(X)) < (len(X) - h)  # цели не выходят за train-окно
        Xt, yt = X[trm & y.notna()], y[trm & y.notna()]
        Xv_target = X[va_idx & y.notna()].copy()
        yv_target = y[va_idx & y.notna()]
        if len(Xt) < 60 or len(Xv_target) < 5:
            continue
        model = mdl.fit_gbm(Xt, yt, Xv_target, yv_target)
        models_by_h[h] = model
        # метрики: прогноз цены = exp(log_close_t + r_hat)
        pred_price = np.exp(np.asarray(Xv_target["log_close"]) + model.predict(Xv_target))
        base = np.exp(np.asarray(Xv_target["log_close"]))
        act = np.exp(np.asarray(yv_target) + np.asarray(Xv_target["log_close"]))
        m = mtr.evaluate(act, pred_price, base)
        per_h.append(m)
        per_h_raw[h] = m.as_dict()

    if not models_by_h:
        raise ModelTrainingError("gbm", "no horizon produced enough samples")

    return {
        "metrics": mtr.mean_metrics(per_h),
        "per_horizon": {h: v for h, v in per_h_raw.items()},
        "artifact": {"models": models_by_h, "feature_names": list(X.columns)},
        "params": {"horizons": sorted(models_by_h), "params": mdl.GBM_PARAMS},
    }


# ── Register / Activate ───────────────────────────────────────────────────────

def register_model(session: Session, ticker: str, model_type: str,
                   trained: dict, window: tuple[date, date]) -> ForecastModelORM:
    version = next_version_sync(session, ticker, model_type)
    path = artifact_path(ticker, model_type, version)
    if trained.get("artifact"):
        save_artifact(trained["artifact"], path)

    row = ForecastModelORM(
        ticker=ticker,
        model_type=model_type,
        version=version,
        status=ModelStatus.TRAINING,
        params={k: v for k, v in trained.get("params", {}).items()},
        artifact_path=path if trained.get("artifact") else None,
        training_window_start=window[0],
        training_window_end=window[1],
    )
    session.add(row)
    session.flush()

    for h, mv in trained.get("per_horizon", {}).items():
        session.add(ModelMetricsORM(
            model_id=row.id, split="validation", horizon_day=int(h), **mv
        ))
    overall = trained["metrics"].as_dict()
    session.add(ModelMetricsORM(
        model_id=row.id, split="validation", horizon_day=None, **overall
    ))
    return row


def activate_if_better(session: Session, candidate: ForecastModelORM,
                       candidate_metrics: mtr.Metrics) -> bool:
    """Активация новой версии только при улучшении RMSE на валидации vs текущей active."""
    from sqlalchemy import select

    current = session.execute(
        select(ForecastModelORM).where(
            ForecastModelORM.ticker == candidate.ticker,
            ForecastModelORM.model_type == candidate.model_type,
            ForecastModelORM.status == ModelStatus.ACTIVE,
        ).order_by(ForecastModelORM.version.desc()).limit(1)
    ).scalar_one_or_none()

    if current is not None:
        cur_m = session.execute(
            select(ModelMetricsORM).where(
                ModelMetricsORM.model_id == current.id,
                ModelMetricsORM.split == "validation",
                ModelMetricsORM.horizon_day.is_(None),
            )
        ).scalar_one_or_none()
        if cur_m and cur_m.rmse is not None and candidate_metrics.rmse is not None \
                and candidate_metrics.rmse >= cur_m.rmse:
            candidate.status = ModelStatus.ARCHIVED
            return False
        if cur_m:
            current.status = ModelStatus.ARCHIVED

    candidate.status = ModelStatus.ACTIVE
    candidate.activated_at = datetime.now(timezone.utc)
    return True


# ── Прогноз (использует активную модель либо обучение на лету) ───────────────

def run_forecast_pipeline(job_id: str) -> None:
    """Полный цикл задания: fetch → prepare → train/select → forecast → persist → notify."""
    with _sync_session() as session:
        job = session.get(ForecastJobORM, uuid.UUID(job_id))
        if job is None or job.status != "pending":
            logger.warning("Job %s not runnable (status=%s)", job_id, getattr(job, "status", None))
            return
        job.status = "running"
        session.commit()

        try:
            df = extract_ohlcv(job.ticker)
            horizons = list(range(1, job.horizon_days + 1))
            trained = train_models(df, horizons)

            # выбор модели (auto — минимальная RMSE на валидации)
            candidates = {mt: t["metrics"] for mt, t in trained.items()}
            chosen = ModelType(job.model_type) if job.model_type != ModelType.AUTO \
                else ModelType(mtr.pick_best(candidates))

            # регистрация и активация выбранной модели (кроме naive)
            model_row = None
            if chosen != ModelType.NAIVE:
                window = (df["date"].iloc[0].date(), df["date"].iloc[-1].date())
                model_row = register_model(session, job.ticker, str(chosen),
                                           trained[str(chosen)], window)
                activate_if_better(session, model_row, trained[str(chosen)]["metrics"])
                session.commit()

            points = _build_forecast_points(df, chosen, trained, job.horizon_days)

            forecast = ForecastORM(
                job_id=job.id,
                user_id=job.user_id,
                ticker=job.ticker,
                model_id=model_row.id if model_row else None,
                model_type=str(chosen),
                model_version=model_row.version if model_row else 0,
                base_price=float(df["close"].iloc[-1]),
                horizon_days=job.horizon_days,
            )
            session.add(forecast)
            session.flush()
            for p in points:
                session.add(ForecastPointORM(forecast_id=forecast.id, **p))

            job.forecast_id = forecast.id
            job.status = "completed"
            session.commit()

            _publish_completed(job, forecast)
        except Exception as e:  # noqa: BLE001
            logger.exception("Job %s failed", job_id)
            session.rollback()
            job = session.get(ForecastJobORM, uuid.UUID(job_id))
            job.status = "failed"
            job.error = str(e)[:2000]
            session.commit()


def _build_forecast_points(df: pd.DataFrame, chosen: str, trained: dict,
                           horizon: int) -> list[dict]:
    closes = df["close"].to_numpy(dtype=float)
    last_date = df["date"].iloc[-1].date()
    future_dates = next_trading_dates(last_date, horizon)

    if chosen == ModelType.NAIVE:
        res = mdl.naive_forecast(closes, horizon)
    elif chosen == ModelType.ARIMA:
        order = tuple(trained[chosen]["params"]["order"])
        fitted, _, _ = mdl.fit_arima(np.log(closes), horizon, grid=[order])
        res = mdl.arima_forecast(fitted, horizon)
    else:  # gbm
        bundle = trained[chosen]["artifact"]
        X = build_features(df)
        last_row = X[X.notna().all(axis=1)].iloc[[-1]][bundle["feature_names"]]
        log_last = float(np.log(closes[-1]))
        res = mdl.predict_gbm(bundle["models"], last_row, log_last, closes, horizon)

    return [
        {"step": i + 1, "point_date": d, "price": res.prices[i],
         "lower": res.lower[i], "upper": res.upper[i]}
        for i, d in enumerate(future_dates)
    ]


def _publish_completed(job: ForecastJobORM, forecast: ForecastORM) -> None:
    """Уведомление через существующий RabbitMQ (аналогично portfolio.events)."""
    import json

    import aio_pika

    async def _pub():
        conn = await aio_pika.connect_robust(settings.rabbitmq_url)
        async with conn:
            channel = await conn.channel()
            exchange = await channel.declare_exchange(
                "forecast.events", aio_pika.ExchangeType.TOPIC, durable=True
            )
            payload = {
                "event_id": str(forecast.id),
                "user_id": str(job.user_id),
                "ticker": job.ticker,
                "model_type": forecast.model_type,
                "horizon_days": job.horizon_days,
                "forecast_id": str(forecast.id),
                "occurred_at": datetime.now(timezone.utc).isoformat(),
            }
            await exchange.publish(
                aio_pika.Message(body=json.dumps(payload).encode(),
                                 message_id=str(forecast.id),
                                 content_type="application/json"),
                routing_key="forecast.completed",
            )

    try:
        asyncio.run(_pub())
    except Exception:  # уведомление — best effort, не валит задание
        logger.exception("Failed to publish forecast.completed for job %s", job.id)

