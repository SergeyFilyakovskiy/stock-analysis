import pytest
from decimal import Decimal

from app.domain.value_objects import ValuationResult


def test_valuation_is_undervalued():
    v = ValuationResult(
        ticker="AAPL",
        model_name="DCF",
        estimated_value=Decimal("200.00"),
        current_price=Decimal("150.00"),
        confidence_score=0.85,
    )
    assert v.is_undervalued is True
    assert v.upside == pytest.approx(Decimal("33.33"), rel=Decimal("0.01"))


def test_valuation_is_overvalued():
    v = ValuationResult(
        ticker="AAPL",
        model_name="PE",
        estimated_value=Decimal("100.00"),
        current_price=Decimal("150.00"),
        confidence_score=0.7,
    )
    assert v.is_undervalued is False
    assert v.upside < 0


def test_valuation_at_fair_value():
    v = ValuationResult(
        ticker="AAPL",
        model_name="EV/EBITDA",
        estimated_value=Decimal("150.00"),
        current_price=Decimal("150.00"),
        confidence_score=0.9,
    )
    assert v.is_undervalued is False
    assert v.upside == Decimal("0")


def test_valuation_confidence_bounds():
    with pytest.raises((ValueError, Exception)):
        ValuationResult(
            ticker="AAPL",
            model_name="DCF",
            estimated_value=Decimal("100"),
            current_price=Decimal("80"),
            confidence_score=1.5,
        )