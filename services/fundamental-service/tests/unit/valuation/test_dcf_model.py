import pytest
from decimal import Decimal

from app.valuation.dcf import DCFModel
from app.domain.exceptions import InsufficientDataError

@pytest.fixture
def dcf_model():
    return DCFModel()


@pytest.mark.asyncio
async def test_dcf_returns_positive_value(dcf_model, apple_report, apple_metrics):
    result = await dcf_model.estimate(
        ticker="AAPL",
        reports=[apple_report],
        metrics=apple_metrics,
        current_price=Decimal("195.00"),
    )
    assert result.estimated_value > Decimal("0")


@pytest.mark.asyncio
async def test_dcf_model_name(dcf_model, apple_report, apple_metrics):
    result = await dcf_model.estimate(
        ticker="AAPL",
        reports=[apple_report],
        metrics=apple_metrics,
        current_price=Decimal("195.00"),
    )
    assert result.model_name == "DCF"


@pytest.mark.asyncio
async def test_dcf_confidence_in_range(dcf_model, apple_report, apple_metrics):
    result = await dcf_model.estimate(
        ticker="AAPL",
        reports=[apple_report],
        metrics=apple_metrics,
        current_price=Decimal("195.00"),
    )
    assert 0.0 <= result.confidence_score <= 1.0


@pytest.mark.asyncio
async def test_dcf_zero_fcf_raises_insufficient_data(dcf_model, apple_report, apple_metrics):
    apple_report.free_cash_flow = Decimal("0")
    with pytest.raises(InsufficientDataError):
        await dcf_model.estimate(
            ticker="AAPL",
            reports=[apple_report],
            metrics=apple_metrics,
            current_price=Decimal("195.00"),
        )


@pytest.mark.asyncio
async def test_dcf_negative_fcf(dcf_model, apple_report, apple_metrics):
    apple_report.free_cash_flow = Decimal("-5000000000")
    result = await dcf_model.estimate(
        ticker="AAPL",
        reports=[apple_report],
        metrics=apple_metrics,
        current_price=Decimal("195.00"),
    )
    assert result.is_undervalued is False or result.estimated_value <= Decimal("0")