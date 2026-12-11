from __future__ import annotations

import logging
from datetime import date, datetime, timezone

import numpy as np
import pandas as pd
from sqlalchemy import select

from app.domain.exceptions import ModelNotFoundError
from app.domain.value_objects import ModelStatus
from app.infrastructure.db.models import (
    BacktestRunORM,
    ForecastModelORM,
    ModelMetricsORM,
)
from app.infrastructure.ml import metrics as mtr
from app.infrastructure.ml import models as mdl
from app.infrastructure.ml.preprocessing import build_features, next_trading_dates

logger = logging.getLogger(__name__)


def run_backtest(session, df: pd.DataFrame, model_type: str, horizon_days: int,
                 n_origins: int = 10, params: dict | None = None) -> dict:
    """
    Backtesting: модель проверяется на нескольких исторических датах-origins,
    прогнозы сравниваются с фактическими значениями. Метрики сохраняются в
    backtest_runs + model_metrics(split='backtest').
    """
    closes_all = df["close"].to_numpy(dtype=float)
    dates = df["date"]
    n = len(df)
    min_window = max(250, horizon_days * 5)

    # origins: равномерно по хвосту истории, всегда с достаточным окном обучения
    last_origin = n - horizon_days - 1
    first_origin = min_window + horizon_days
    if last_origin <= first_origin:
        raise ModelNotFoundError("backtest", f"history {n} too short")
    step = max((last_origin - first_origin) // max(n_origins - 1, 1), 1)
    origins = list(range(first_origin, last_origin + 1, step))[-n_origins:]

    preds, actuals, bases = [], [], []
    for origin in origins:
        window = closes_all[: origin + 1]
        if model_type == "naive":
            fc = mdl.naive_forecast(window, horizon_days).prices
        elif model_type == "arima":
            order = tuple(params.get("order", (1, 1, 0))) if params else (1, 1, 0)
            fitted, _, _ = mdl.fit_arima(np.log(window), horizon_days, grid=[order])
            fc = mdl.arima_forecast(fitted, horizon_days).prices
        elif model_type == "gbm":
            fc = _gbm_backtest_forecast(df.iloc[: origin + 1], horizon_days)
        else:
            raise ValueError(f"unknown model_type {model_type}")
        preds.append(fc[-1])
        bases.append(float(window[-1]))
        actuals.append(float(closes_all[origin + horizon_days]))

    overall = mtr.evaluate(np.array(actuals), np.array(preds), np.array(bases))

    run = BacktestRunORM(
        model_id=None,
        ticker=params.get("ticker", "") if params else "",
        start_date=dates.iloc[origins[0]].date(),
        end_date=dates.iloc[origins[-1]].date(),
        n_origins=len(origins),
        horizon_days=horizon_days,
        params={"model_type": model_type, **(params or {})},
        finished_at=datetime.now(timezone.utc),
    )
    session.add(run)
    session.flush()

    return {"run_id": run.id, "metrics": overall, "n_origins": len(origins)}


def _gbm_backtest_forecast(train_df: pd.DataFrame, horizon: int) -> list[float]:
    """Обучение GBM только на данных до origin (no leakage) и прогноз шага horizon."""
    X = build_features(train_df)
    mask = X.notna().all(axis=1)
    X = X[mask].reset_index(drop=True)
    close = train_df["close"].to_numpy(dtype=float)[mask.to_numpy()]
    log_close = pd.Series(np.log(close))
    y = log_close.shift(-horizon) - log_close
    fit_idx = np.arange(len(X) - horizon)
    Xt = X.iloc[fit_idx][y.iloc[fit_idx].notna()]
    yt = y.iloc[fit_idx][y.iloc[fit_idx].notna()]
    model = mdl.fit_gbm(Xt, yt, Xt.tail(30), yt.tail(30))
    last_row = X.iloc[[-1]]
    r = float(model.predict(last_row)[0])
    price = float(np.exp(np.log(close[-1]) + r))
    return [price] * horizon
