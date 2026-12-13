from decimal import Decimal

from app.application.services.prediction import predict_points
from tests.fakes.fake_market_client import make_bars


def test_prediction_clamps_inverted_interval():
    bars = make_bars(260)
    artifact = {"kind": "naive", "lower": [0.5, 0.5], "upper": [-0.5, -0.5]}
    points = predict_points(artifact, bars, 2)
    for point in points:
        assert point.lower <= point.price <= point.upper


def test_prediction_prices_are_decimal():
    bars = make_bars(260)
    artifact = {"kind": "naive", "lower": [-0.1], "upper": [0.1]}
    points = predict_points(artifact, bars, 1)
    assert isinstance(points[0].price, Decimal)
    assert isinstance(points[0].lower, Decimal)
    assert isinstance(points[0].upper, Decimal)
