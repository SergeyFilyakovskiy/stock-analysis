import numpy as np

from app.application.services.metrics import average_metrics, calculate_metric


def test_calculate_metric_known_values():
    metric = calculate_metric(
        "validation", 1,
        actual=[100.0, 110.0],
        predicted=[110.0, 100.0],
        baseline=[90.0, 100.0],
    )
    assert metric.split == "validation"
    assert metric.horizon == 1
    assert metric.mae == 10.0
    assert metric.rmse == 10.0
    expected_mape = (10.0 / 100.0 + 10.0 / 110.0) / 2 * 100
    assert abs(metric.mape - expected_mape) < 1e-9
    assert metric.direction_accuracy == 0.5


def test_calculate_metric_perfect_prediction():
    metric = calculate_metric("test", 2, [100, 120], [100, 120], [90, 110])
    assert metric.mae == 0.0
    assert metric.rmse == 0.0
    assert metric.mape == 0.0
    assert metric.direction_accuracy == 1.0


def test_average_metrics_uses_per_horizon_rows():
    metrics = [
        calculate_metric("validation", 1, [100], [110], [100]),
        calculate_metric("validation", 2, [100], [120], [100]),
        calculate_metric("test", 1, [100], [105], [100]),
    ]
    average = average_metrics(metrics, "validation")
    assert average.horizon == 0
    assert average.mae == 15.0
    assert average.split == "validation"


def test_mape_ignores_zero_actuals():
    metric = calculate_metric("test", 1, [0.0, 100.0], [1.0, 110.0], [0.0, 100.0])
    assert np.isfinite(metric.mape)
    assert abs(metric.mape - 10.0) < 1e-9
