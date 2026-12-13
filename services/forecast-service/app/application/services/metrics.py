from dataclasses import dataclass

import numpy as np


@dataclass(frozen=True)
class MetricValue:
    split: str
    horizon: int
    mae: float
    rmse: float
    mape: float
    direction_accuracy: float


def calculate_metric(split: str, horizon: int, actual, predicted, baseline) -> MetricValue:
    actual_values = np.asarray(actual, dtype=float)
    predicted_values = np.asarray(predicted, dtype=float)
    baseline_values = np.asarray(baseline, dtype=float)
    errors = predicted_values - actual_values
    nonzero = np.abs(actual_values) > 1e-12
    mape = np.mean(np.abs(errors[nonzero] / actual_values[nonzero])) * 100 if nonzero.any() else 0.0
    actual_direction = np.sign(actual_values - baseline_values)
    predicted_direction = np.sign(predicted_values - baseline_values)
    return MetricValue(
        split=split,
        horizon=horizon,
        mae=float(np.mean(np.abs(errors))),
        rmse=float(np.sqrt(np.mean(errors**2))),
        mape=float(mape),
        direction_accuracy=float(np.mean(actual_direction == predicted_direction)),
    )


def average_metrics(metrics: list[MetricValue], split: str) -> MetricValue:
    selected = [item for item in metrics if item.split == split and item.horizon > 0]
    return MetricValue(
        split=split,
        horizon=0,
        mae=float(np.mean([item.mae for item in selected])),
        rmse=float(np.mean([item.rmse for item in selected])),
        mape=float(np.mean([item.mape for item in selected])),
        direction_accuracy=float(np.mean([item.direction_accuracy for item in selected])),
    )
