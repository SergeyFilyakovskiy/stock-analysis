import pytest
from decimal import Decimal

from app.application.queries.run_screener import RunScreenerHandler, ScreenerQuery
from tests.fakes.fake_financial_repo import FakeFinancialRepo


@pytest.fixture
def repo_with_data(apple_metrics):
    from app.domain.entities import FinancialMetrics
    from datetime import date

    cheap = FinancialMetrics(
        ticker="CHEAP",
        calculated_at=date(2024, 12, 31),
        pe=Decimal("10.0"),
        pb=None, ps=None,
        ev_ebitda=Decimal("8.0"),
        roe=Decimal("0.20"),
        roa=None, roic=None,
        gross_margin=None, net_margin=None, ebitda_margin=None,
        debt_equity=Decimal("0.5"),
        current_ratio=None, interest_coverage=None,
        fcf_yield=None, fcf_per_share=None,
        dividend_yield=None, payout_ratio=None,
    )
    return FakeFinancialRepo(metrics=[apple_metrics, cheap])


@pytest.mark.asyncio
async def test_screener_pe_max_filter(repo_with_data):
    handler = RunScreenerHandler(repo_with_data)
    result = await handler.handle(ScreenerQuery(pe_max=20.0))
    assert all(m.pe <= Decimal("20.0") for m in result.items)
    assert any(m.ticker == "CHEAP" for m in result.items)
    assert all(m.ticker != "AAPL" for m in result.items)


@pytest.mark.asyncio
async def test_screener_roe_min_filter(repo_with_data):
    handler = RunScreenerHandler(repo_with_data)
    result = await handler.handle(ScreenerQuery(roe_min=1.0))
    assert all(m.roe >= Decimal("1.0") for m in result.items)


@pytest.mark.asyncio
async def test_screener_no_filters_returns_all(repo_with_data):
    handler = RunScreenerHandler(repo_with_data)
    result = await handler.handle(ScreenerQuery())
    assert result.total == 2


@pytest.mark.asyncio
async def test_screener_pagination(repo_with_data):
    handler = RunScreenerHandler(repo_with_data)
    page1 = await handler.handle(ScreenerQuery(limit=1, offset=0))
    page2 = await handler.handle(ScreenerQuery(limit=1, offset=1))
    assert len(page1.items) == 1
    assert len(page2.items) == 1
    assert page1.items[0].ticker != page2.items[0].ticker


@pytest.mark.asyncio
async def test_screener_combined_filters(repo_with_data):
    handler = RunScreenerHandler(repo_with_data)
    result = await handler.handle(ScreenerQuery(pe_max=15.0, ev_ebitda_max=10.0))
    assert all(m.pe <= Decimal("15.0") for m in result.items)
    assert all(m.ev_ebitda <= Decimal("10.0") for m in result.items)