import pytest
from decimal import Decimal

from app.application.queries.get_company_metrics import (
    GetCompanyMetricsHandler,
    GetCompanyMetricsQuery,
)
from app.domain.exceptions import CompanyNotFoundError, MetricsNotFoundError
from tests.fakes.fake_company_repo import FakeCompanyRepo
from tests.fakes.fake_financial_repo import FakeFinancialRepo
from tests.fakes.fake_market_client import FakeMarketClient


@pytest.fixture
def handler(apple_company, apple_metrics):
    return GetCompanyMetricsHandler(
        company_repo=FakeCompanyRepo([apple_company]),
        financial_repo=FakeFinancialRepo(metrics=[apple_metrics]),
        market_client=FakeMarketClient(prices={"AAPL": Decimal("195.00")}),
    )


@pytest.mark.asyncio
async def test_returns_metrics(handler):
    result = await handler.handle(GetCompanyMetricsQuery(ticker="AAPL"))
    assert result.company.ticker == "AAPL"
    assert result.metrics.pe == Decimal("29.5")
    assert result.current_price == Decimal("195.00")


@pytest.mark.asyncio
async def test_ticker_uppercased(handler):
    result = await handler.handle(GetCompanyMetricsQuery(ticker="aapl"))
    assert result.company.ticker == "AAPL"


@pytest.mark.asyncio
async def test_company_not_found(apple_metrics):
    handler = GetCompanyMetricsHandler(
        company_repo=FakeCompanyRepo([]),
        financial_repo=FakeFinancialRepo(metrics=[apple_metrics]),
        market_client=FakeMarketClient(),
    )
    with pytest.raises(CompanyNotFoundError):
        await handler.handle(GetCompanyMetricsQuery(ticker="UNKNOWN"))


@pytest.mark.asyncio
async def test_metrics_not_found(apple_company):
    handler = GetCompanyMetricsHandler(
        company_repo=FakeCompanyRepo([apple_company]),
        financial_repo=FakeFinancialRepo(metrics=[]),
        market_client=FakeMarketClient(),
    )
    with pytest.raises(MetricsNotFoundError):
        await handler.handle(GetCompanyMetricsQuery(ticker="AAPL"))


@pytest.mark.asyncio
async def test_market_error_returns_zero_price(apple_company, apple_metrics):
    """Если market-service недоступен — цена 0, но ответ всё равно приходит."""
    from app.domain.exceptions import MarketServiceError

    class BrokenMarketClient(FakeMarketClient):
        async def get_last_price(self, symbol):
            raise MarketServiceError("GetLastPrice", "connection refused")

    handler = GetCompanyMetricsHandler(
        company_repo=FakeCompanyRepo([apple_company]),
        financial_repo=FakeFinancialRepo(metrics=[apple_metrics]),
        market_client=BrokenMarketClient(),
    )
    result = await handler.handle(GetCompanyMetricsQuery(ticker="AAPL"))
    assert result.current_price == Decimal("0")