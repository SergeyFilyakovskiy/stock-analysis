"""
Модели прогнозирования: наивный прогноз, ARIMA, градиентный бустинг.

Каждая модель возвращает ForecastResult — массив прогнозных цен по шагам 1..H
и доверительный интервал. Интервалы строятся на исторических ошибках/квантилях,
гарантия покрытия не даётся (результат — аналитическая оценка).
"""
from __future__ import annotations

import warnings
from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from app.domain.exceptions import ModelTrainingError


@dataclass
class ForecastResult:
    prices: list[float]                  # длина = horizon
    lower: list[float]
    upper: list[float]
    model_type: str
    params: dict = field(default_factory=dict)


# ── Наивный прогноз ───────────────────────────────────────────────────────────

def naive_forecast(closes: np.ndarray, horizon: int) -> ForecastResult:
    """Базовая точка сравнения: будущая цена равна последней известной."""
    last = float(closes[-1])
    prices = [last] * horizon

    # интервал из эмпирической волатильности дневных доходностей (sqrt(h)-scaling)
    rets = np.diff(np.log(closes.astype(float)))
    sigma = float(np.std(rets[-60:], ddof=1)) if len(rets) >= 10 else 0.02
    z = 1.282  # ~80% интервал
    lower, upper = [], []
    for h in range(1, horizon + 1):
        width = last * z * sigma * np.sqrt(h)
        lower.append(max(last - width, 0.0))
        upper.append(last + width)

    return ForecastResult(prices=prices, lower=lower, upper=upper, model_type="naive")


# ── ARIMA ─────────────────────────────────────────────────────────────────────

# небольшой фиксированный набор конфигураций (p, d, q)
ARIMA_GRID: list[tuple[int, int, int]] = [
    (1, 1, 0),
    (2, 1, 0),
    (1, 1, 1),
    (2, 1, 1),
    (3, 1, 1),
    (2, 1, 2),
]


def fit_arima(train_log_close: np.ndarray, horizon: int,
              grid: list[tuple[int, int, int]] | None = None) -> tuple:
    """
    Подбор конфигурации по ошибке на последних `horizon` наблюдениях train-выборки.
    Возвращает (fitted_best, best_order, holdout_rmse).
    """
    from statsmodels.tsa.arima.model import ARIMA

    grid = grid or ARIMA_GRID
    series = pd.Series(train_log_close)

    if len(series) <= horizon + max(sum(o) for o in grid) + 30:
        raise ModelTrainingError("arima", f"train series too short: {len(series)}")

    holdout = series.iloc[-horizon:]
    fit_part = series.iloc[:-horizon]

    best = None
    best_rmse = np.inf
    for order in grid:
        try:
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                m = ARIMA(
                    fit_part, order=order,
                    enforce_stationarity=False,
                    enforce_invertibility=False,
                ).fit(method_kwargs={"warn_convergence": False})
            fc = m.forecast(steps=horizon)
            rmse = float(np.sqrt(np.mean((np.asarray(fc) - holdout.to_numpy()) ** 2)))
            if np.isfinite(rmse) and rmse < best_rmse:
                best_rmse, best = rmse, order
        except Exception:
            continue

    if best is None:
        raise ModelTrainingError("arima", "no configuration converged")

    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        final = ARIMA(
            series, order=best,
            enforce_stationarity=False,
            enforce_invertibility=False,
        ).fit(method_kwargs={"warn_convergence": False})
    return final, best, best_rmse


def arima_forecast(fitted, horizon: int) -> ForecastResult:
    """Многошаговый прогноз в лог-шкале с обратным преобразованием и CI из forecast()."""
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        ci = fitted.get_forecast(steps=horizon).conf_int(alpha=0.2)
        mean_log = np.asarray(fitted.predict(start=len(fitted.endog),
                                             end=len(fitted.endog) + horizon - 1))
    prices = np.exp(mean_log).tolist()
    lower = np.exp(np.asarray(ci.iloc[:, 0])).tolist()
    upper = np.exp(np.asarray(ci.iloc[:, 1])).tolist()
    return ForecastResult(
        prices=[float(p) for p in prices],
        lower=[float(x) for x in lower],
        upper=[float(x) for x in upper],
        model_type="arima",
        params={"order": list(fitted.order)},
    )


# ── Градиентный бустинг (прямой многошаговый подход) ─────────────────────────

GBM_PARAMS = {
    "max_iter": 300,
    "learning_rate": 0.05,
    "max_depth": 4,
    "min_samples_leaf": 20,
    "l2_regularization": 1.0,
    "early_stopping": True,
    "random_state": 42,
}


def fit_gbm(X_train: pd.DataFrame, y_train: pd.Series,
            X_val: pd.DataFrame, y_val: pd.Series):
    from sklearn.ensemble import HistGradientBoostingRegressor

    model = HistGradientBoostingRegressor(**GBM_PARAMS)
    try:
        model.fit(X_train, y_train)
    except Exception as e:  # noqa: BLE001
        raise ModelTrainingError("gbm", str(e)) from e
    return model


def gbm_residual_bounds(model, X_val: pd.DataFrame, y_val: pd.Series,
                        horizon: int) -> tuple[list[float], list[float]]:
    """Квантили абсолютных ошибок на валидации => границы интервала для шага horizon."""
    err = np.abs(model.predict(X_val) - y_val.to_numpy())
    err = err[np.isfinite(err)]
    if err.size == 0:
        q_lo = q_hi = 0.05
    else:
        q_lo = float(np.quantile(err, 0.1))
        q_hi = float(np.quantile(err, 0.9))
    scale = np.sqrt(horizon)
    return q_lo * scale, q_hi * scale


def predict_gbm(models_by_horizon: dict[int, object], features_last: pd.DataFrame,
                log_last_close: float, closes: np.ndarray, horizon: int) -> ForecastResult:
    """Прямой подход: отдельная модель на каждый горизонт; цель — лог-доходность."""
    from app.infrastructure.ml.preprocessing import build_features

    rets = np.diff(np.log(closes.astype(float)))
    sigma = float(np.std(rets[-60:], ddof=1)) if len(rets) >= 10 else 0.02

    prices, lower, upper = [], [], []
    for h in range(1, horizon + 1):
        m = models_by_horizon.get(h)
        if m is None:
            # нет модели для горизонта — fallback наивного шага
            p = math_exp(log_last_close)
        else:
            r = float(m.predict(features_last)[0])
            p = math_exp(log_last_close + r)
        prices.append(p)
        w = p * 1.282 * sigma * np.sqrt(h)
        lower.append(max(p - w, 0.0))
        upper.append(p + w)

    return ForecastResult(prices=prices, lower=lower, upper=upper, model_type="gbm")


def math_exp(x: float) -> float:
    return float(np.exp(x))
