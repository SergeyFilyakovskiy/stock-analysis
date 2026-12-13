"""
Метрики качества прогнозов и утилиты сравнения моделей.

Все метрики считаются в ценовой шкале (не лог-доходностей), чтобы их можно
было сравнивать между наивной моделью, ARIMA и GBM.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass

import numpy as np


@dataclass(frozen=True)
class Metrics:
    mae: float | None = None
    rmse: float | None = None
    mape: float | None = None
    direction_accuracy: float | None = None

    def as_dict(self) -> dict:
        return {k: v for k, v in asdict(self).items() if v is not None}


def evaluate(y_true: np.ndarray, y_pred: np.ndarray,
             base_price: np.ndarray | None = None) -> Metrics:
    """
    y_true / y_pred — фактические и прогнозные цены; base_price — цена, от которой
    считался прогноз (для direction accuracy). Массивы равной длины.
    """
    y_true = np.asarray(y_true, dtype=float)
    y_pred = np.asarray(y_pred, dtype=float)
    mask = np.isfinite(y_true) & np.isfinite(y_pred)
    y_true, y_pred = y_true[mask], y_pred[mask]
    if y_true.size == 0:
        return Metrics()

    err = y_pred - y_true
    mae = float(np.mean(np.abs(err)))
    rmse = float(np.sqrt(np.mean(err ** 2)))
    nz = y_true != 0
    mape = float(np.mean(np.abs(err[nz] / y_true[nz])) * 100) if nz.any() else None

    direction = None
    if base_price is not None:
        base = np.asarray(base_price, dtype=float)[mask]
        actual_up = y_true > base
        pred_up = y_pred > base
        direction = float(np.mean(actual_up == pred_up)) if base.size else None

    return Metrics(mae=mae, rmse=rmse, mape=mape, direction_accuracy=direction)


def mean_metrics(per_horizon: list[Metrics]) -> Metrics:
    valid = [m for m in per_horizon if m.rmse is not None]
    if not valid:
        return Metrics()
    return Metrics(
        mae=float(np.mean([m.mae for m in valid])),
        rmse=float(np.mean([m.rmse for m in valid])),
        mape=float(np.mean([m.mape for m in valid if m.mape is not None]))
        if any(m.mape is not None for m in valid) else None,
        direction_accuracy=float(
            np.mean([m.direction_accuracy for m in valid if m.direction_accuracy is not None])
        ) if any(m.direction_accuracy is not None for m in valid) else None,
    )


def pick_best(candidates: dict[str, Metrics]) -> str:
    """Выбор модели с наименьшей RMSE на валидации (критерий режима auto)."""
    scored = {name: m for name, m in candidates.items() if m.rmse is not None}
    if not scored:
        raise ValueError("no candidates with metrics")
    return min(scored, key=lambda k: scored[k].rmse)
