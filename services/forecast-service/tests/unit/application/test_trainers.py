import numpy as np
import pytest

from app.application.services.prediction import predict_points
from app.application.services.trainers import train_model
from app.domain.exceptions import ModelTrainingError
from tests.fakes.fake_market_client import make_bars

MAX_HORIZON = 3


@pytest.fixture(scope="module")
def bars():
    return make_bars(260)


@pytest.fixture(scope="module")
def naive_result(bars):
    return train_model("naive", bars, MAX_HORIZON)


@pytest.fixture(scope="module")
def arima_result(bars):
    return train_model("arima", bars, MAX_HORIZON)


@pytest.fixture(scope="module")
def hgb_result(bars):
    return train_model("hgb", bars, MAX_HORIZON)


def test_unknown_model_type(bars):
    with pytest.raises(ModelTrainingError):
        train_model("lstm", bars, MAX_HORIZON)


def test_naive_metrics_cover_splits_and_horizons(naive_result):
    splits = {(item.split, item.horizon) for item in naive_result.metrics}
    for split in ("train", "validation", "test"):
        for horizon in range(1, MAX_HORIZON + 1):
            assert (split, horizon) in splits
        assert (split, 0) in splits
    score = next(
        item.rmse for item in naive_result.metrics
        if item.split == "validation" and item.horizon == 0
    )
    assert naive_result.validation_score == score


def test_arima_selects_order_from_grid(arima_result):
    assert arima_result.parameters["order"] in {(0, 1, 1), (1, 1, 0), (1, 1, 1), (2, 1, 1)}
    assert arima_result.parameters["transformation"] == "log_close"
    assert np.isfinite(arima_result.validation_score)
    assert arima_result.artifact["kind"] == "arima"


def test_hgb_direct_model_per_horizon(hgb_result):
    assert set(hgb_result.artifact["models"]) == set(range(1, MAX_HORIZON + 1))
    assert hgb_result.parameters["strategy"] == "direct"
    assert hgb_result.parameters["target"] == "log_return"
    assert len(hgb_result.artifact["lower"]) == MAX_HORIZON
    assert len(hgb_result.artifact["upper"]) == MAX_HORIZON


@pytest.mark.parametrize("kind", ["naive", "arima", "hgb"])
def test_predict_points_coverage_and_interval(kind, bars, naive_result, arima_result, hgb_result):
    result = {"naive": naive_result, "arima": arima_result, "hgb": hgb_result}[kind]
    horizon = MAX_HORIZON
    points = predict_points(result.artifact, bars, horizon)
    assert len(points) == horizon
    assert [point.step for point in points] == list(range(1, horizon + 1))
    dates = [point.target_date for point in points]
    assert dates == sorted(set(dates))
    assert all(day.weekday() < 5 for day in dates)
    assert all(day > bars[-1].timestamp for day in dates)
    for point in points:
        assert point.lower <= point.price <= point.upper
        assert point.price > 0


def test_naive_prediction_is_flat(bars, naive_result):
    points = predict_points(naive_result.artifact, bars, MAX_HORIZON)
    assert all(point.price == points[0].price for point in points)
    assert float(points[0].price) == float(bars[-1].close)


def test_confidence_level_controls_interval_width(bars, monkeypatch):
    from app.core.config import settings

    monkeypatch.setattr(settings, "FORECAST_CONFIDENCE_LEVEL", 0.60)
    narrow = train_model("naive", bars, MAX_HORIZON).artifact
    monkeypatch.setattr(settings, "FORECAST_CONFIDENCE_LEVEL", 0.99)
    wide = train_model("naive", bars, MAX_HORIZON).artifact
    for lo_n, up_n, lo_w, up_w in zip(
        narrow["lower"], narrow["upper"], wide["lower"], wide["upper"]
    ):
        assert (up_w - lo_w) > (up_n - lo_n)
