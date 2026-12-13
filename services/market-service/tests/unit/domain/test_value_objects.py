import pytest
from decimal import Decimal

from app.domain.value_objects import Ticker, Price, OHLCVInterval
from app.domain.exceptions import InvalidIntervalError


def test_ticker_uppercased():
    t = Ticker("aapl")
    assert t.value == "AAPL"


def test_ticker_invalid():
    with pytest.raises(ValueError):
        Ticker("123")


def test_ticker_empty():
    with pytest.raises(ValueError):
        Ticker("")


def test_price_valid():
    p = Price(Decimal("42.50"))
    assert p.amount == Decimal("42.50")


def test_price_negative():
    with pytest.raises(ValueError):
        Price(Decimal("-1.00"))


def test_interval_valid():
    i = OHLCVInterval("1h")
    assert str(i) == "1h"


def test_interval_invalid():
    with pytest.raises(InvalidIntervalError):
        OHLCVInterval("3h")