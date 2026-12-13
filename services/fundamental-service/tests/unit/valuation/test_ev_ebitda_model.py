import pytest
from decimal import Decimal

from app.valuation.ev_ebitda import EVEBITDAModel
from app.domain.exceptions import InsufficientDataError


@pytest.fixture
def ev_model():
    return EVEBITDAModel()


@pytest.fixture
def ev_model_custom():
    return EVEBITDAModel(target_multiple=10.0)


@pytest.mark.asyncio
async def test_ev_ebitda_returns_positive_value(ev_model, apple_report, apple_metrics):
    result = await ev_model.estimate(
        ticker="AAPL",
        reports=[apple_report],
        metrics=apple_metrics,
        current_price=Decimal("195.00"),
    )
    assert result.estimated_value > Decimal("0")


@pytest.mark.asyncio
async def test_ev_ebitda_model_name(ev_model, apple_report, apple_metrics):
    result = await ev_model.estimate(
        ticker="AAPL",
        reports=[apple_report],
        metrics=apple_metrics,
        current_price=Decimal("195.00"),
    )
    assert result.model_name == "EV_EBITDA"


@pytest.mark.asyncio
async def test_ev_ebitda_confidence_in_range(ev_model, apple_report, apple_metrics):
    result = await ev_model.estimate(
        ticker="AAPL",
        reports=[apple_report],
        metrics=apple_metrics,
        current_price=Decimal("195.00"),
    )
    assert 0.0 <= result.confidence_score <= 1.0


@pytest.mark.asyncio
async def test_ev_ebitda_custom_multiple(ev_model_custom, apple_report, apple_metrics):
    """Кастомный multiple должен использоваться вместо метрик."""
    result = await ev_model_custom.estimate(
        ticker="AAPL",
        reports=[apple_report],
        metrics=apple_metrics,
        current_price=Decimal("195.00"),
    )
    assert result.estimated_value > Decimal("0")


@pytest.mark.asyncio
async def test_ev_ebitda_zero_ebitda_raises(ev_model, apple_report, apple_metrics):
    apple_report.ebitda = Decimal("0")
    # Убираем ebitda из всех отчётов чтобы TTM вернул 0
    apple_report.ebitda = None
    with pytest.raises(InsufficientDataError):
        await ev_model.estimate(
            ticker="AAPL",
            reports=[apple_report],
            metrics=apple_metrics,
            current_price=Decimal("195.00"),
        )


@pytest.mark.asyncio
async def test_ev_ebitda_no_multiple_raises(ev_model, apple_report, apple_metrics):
    """Если нет ни target_multiple ни ev_ebitda в метриках."""
    apple_metrics.ev_ebitda = None
    with pytest.raises(InsufficientDataError):
        await ev_model.estimate(
            ticker="AAPL",
            reports=[apple_report],
            metrics=apple_metrics,
            current_price=Decimal("195.00"),
        )