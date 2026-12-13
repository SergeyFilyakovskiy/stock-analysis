import pytest
from decimal import Decimal
from datetime import date

from app.domain.entities import FinancialReport, FinancialMetrics
from app.domain.exceptions import InsufficientDataError
from app.valuation.pe_relative import PERelativeModel


def make_quarterly(year: int, q: int, eps: str) -> FinancialReport:
    return FinancialReport(
        ticker="AAPL",
        period=f"{year}Q{q}",
        period_type="quarterly",
        fiscal_year=year,
        fiscal_quarter=q,
        eps_diluted=Decimal(eps),
    )


@pytest.mark.asyncio
async def test_pe_relative_with_sector_pe():
    reports = [make_quarterly(2024, q, "1.5") for q in range(1, 5)]
    metrics = FinancialMetrics(ticker="AAPL", calculated_at=date(2024, 1, 1), pe=Decimal("25"))
    model = PERelativeModel(sector_pe=28.0)

    result = await model.estimate("AAPL", reports, metrics, Decimal("170"))
    assert result.estimated_value == Decimal("168.00")  # 4 * 1.5 * 28


@pytest.mark.asyncio
async def test_pe_relative_no_eps_raises():
    reports = []
    metrics = FinancialMetrics(ticker="AAPL", calculated_at=date(2024, 1, 1))
    model = PERelativeModel(sector_pe=25.0)
    with pytest.raises(InsufficientDataError):
        await model.estimate("AAPL", reports, metrics, Decimal("170"))