import pytest
from decimal import Decimal

from app.domain.value_objects import Ticker, Money, Quantity


def test_ticker_uppercases():
    t = Ticker("aapl")
    assert t.value == "AAPL"


def test_ticker_strips_whitespace():
    t = Ticker("  MSFT  ")
    assert t.value == "MSFT"


def test_ticker_empty_raises():
    with pytest.raises(ValueError):
        Ticker("")


def test_money_negative_raises():
    with pytest.raises(ValueError):
        Money(Decimal("-1"))


def test_money_invalid_currency_raises():
    with pytest.raises(ValueError):
        Money(Decimal("100"), "US")


def test_money_add_same_currency():
    a = Money(Decimal("100"), "USD")
    b = Money(Decimal("50"), "USD")
    assert (a + b).amount == Decimal("150")


def test_money_add_different_currency_raises():
    with pytest.raises(ValueError):
        Money(Decimal("100"), "USD") + Money(Decimal("50"), "EUR")


def test_quantity_negative_raises():
    with pytest.raises(ValueError):
        Quantity(Decimal("-1"))


def test_quantity_sub_goes_below_zero_raises():
    with pytest.raises(ValueError):
        Quantity(Decimal("5")) - Quantity(Decimal("10"))


def test_quantity_is_zero():
    assert Quantity(Decimal("0")).is_zero()
    assert not Quantity(Decimal("1")).is_zero()