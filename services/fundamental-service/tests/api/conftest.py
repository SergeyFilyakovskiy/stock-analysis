import pytest
import pytest_asyncio
from decimal import Decimal
from datetime import date
from unittest.mock import AsyncMock
from httpx import AsyncClient, ASGITransport

from app.main import app
from app.domain.entities import Company, FinancialMetrics, FinancialReport
from tests.fakes.fake_company_repo import FakeCompanyRepo
from tests.fakes.fake_financial_repo import FakeFinancialRepo


class FakeMarketClient:
    """Инлайн-фейк, чтобы не зависеть от отдельного файла."""
    async def get_last_price(self, ticker: str) -> Decimal | None:
        return {"AAPL": Decimal("195.00")}.get(ticker)

    async def get_current_price(self, ticker: str) -> Decimal | None:
        return await self.get_last_price(ticker)


@pytest.fixture
def apple_company():
    return Company(
        ticker="AAPL", name="Apple Inc.", sector="Technology",
        industry="Consumer Electronics",
        market_cap=Decimal("3000000000000"), country="US",
    )


@pytest.fixture
def apple_metrics():
    return FinancialMetrics(
        ticker="AAPL", calculated_at=date(2024, 12, 31),
        pe=Decimal("29.5"), pb=Decimal("45.2"), ps=Decimal("7.8"),
        ev_ebitda=Decimal("24.1"), roe=Decimal("1.47"), roa=Decimal("0.28"),
        roic=Decimal("0.54"), gross_margin=Decimal("0.46"),
        net_margin=Decimal("0.25"), ebitda_margin=Decimal("0.33"),
        debt_equity=Decimal("1.8"), dividend_yield=Decimal("0.005"),
    )


@pytest.fixture
def apple_report():
    return FinancialReport(
        ticker="AAPL", period="2024", period_type="annual",
        fiscal_year=2024, fiscal_quarter=None,
        revenue=Decimal("391035000000"), net_income=Decimal("93736000000"),
        ebitda=Decimal("130000000000"), total_debt=Decimal("104590000000"),
        cash_and_equivalents=Decimal("29965000000"),
        eps=Decimal("6.08"), eps_diluted=Decimal("6.11"),
        free_cash_flow=Decimal("108807000000"),
        report_date=date(2024, 11, 1), source="polygon",
    )


@pytest.fixture
def fake_market_client():
    return FakeMarketClient()


@pytest.fixture
def fake_repos(apple_company, apple_metrics, apple_report, fake_market_client):
    return {
        "company_repo": FakeCompanyRepo([apple_company]),
        "financial_repo": FakeFinancialRepo(
            reports=[apple_report],
            metrics=[apple_metrics],
        ),
        "market_client": fake_market_client,
    }


@pytest_asyncio.fixture
async def client(fake_repos):
    from app.core.dependencies import (
        get_company_metrics_handler,
        get_financial_reports_handler,
        get_screener_handler,
        get_compare_handler,
    )
    from app.application.queries.get_company_metrics import GetCompanyMetricsHandler
    from app.application.queries.get_financial_reports import GetFinancialReportsHandler
    from app.application.queries.run_screener import RunScreenerHandler
    from app.application.queries.compare_companies import CompareCompaniesHandler

    app.dependency_overrides[get_company_metrics_handler] = lambda: GetCompanyMetricsHandler(
        company_repo=fake_repos["company_repo"],
        financial_repo=fake_repos["financial_repo"],
        market_client=fake_repos["market_client"],
    )
    app.dependency_overrides[get_financial_reports_handler] = lambda: GetFinancialReportsHandler(
        company_repo=fake_repos["company_repo"],
        financial_repo=fake_repos["financial_repo"],
    )
    app.dependency_overrides[get_screener_handler] = lambda: RunScreenerHandler(
        financial_repo=fake_repos["financial_repo"],
    )
    app.dependency_overrides[get_compare_handler] = lambda: CompareCompaniesHandler(
        company_repo=fake_repos["company_repo"],
        financial_repo=fake_repos["financial_repo"],
        market_client=fake_repos["market_client"],
    )

    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as ac:
        yield ac

    app.dependency_overrides.clear()