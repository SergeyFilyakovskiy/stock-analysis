import pytest

from app.application.queries.get_financial_reports import (
    GetFinancialReportsHandler,
    GetFinancialReportsQuery,
)
from app.domain.exceptions import CompanyNotFoundError
from tests.fakes.fake_company_repo import FakeCompanyRepo
from tests.fakes.fake_financial_repo import FakeFinancialRepo


@pytest.mark.asyncio
async def test_returns_reports(apple_company, apple_report):
    handler = GetFinancialReportsHandler(
        company_repo=FakeCompanyRepo([apple_company]),
        financial_repo=FakeFinancialRepo(reports=[apple_report]),
    )
    result = await handler.handle(GetFinancialReportsQuery(ticker="AAPL"))
    assert len(result) == 1
    assert result[0].period == "2024"


@pytest.mark.asyncio
async def test_filter_by_period_type(apple_company, apple_report):
    from app.domain.entities import FinancialReport
    from decimal import Decimal
    from datetime import date

    quarterly = FinancialReport(
        ticker="AAPL", period="2024Q1", period_type="quarterly",
        fiscal_year=2024, fiscal_quarter=1,
        revenue=Decimal("119575000000"),
        gross_profit=None, operating_income=None,
        net_income=Decimal("23636000000"), ebitda=None,
        eps=None, eps_diluted=Decimal("1.53"),
        total_assets=None, total_liabilities=None,
        total_equity=None, total_debt=None,
        cash_and_equivalents=None, operating_cash_flow=None,
        capital_expenditures=None, free_cash_flow=None,
        report_date=date(2024, 2, 1), source="polygon",
    )
    handler = GetFinancialReportsHandler(
        company_repo=FakeCompanyRepo([apple_company]),
        financial_repo=FakeFinancialRepo(reports=[apple_report, quarterly]),
    )
    result = await handler.handle(
        GetFinancialReportsQuery(ticker="AAPL", period_type="quarterly")
    )
    assert all(r.period_type == "quarterly" for r in result)
    assert len(result) == 1


@pytest.mark.asyncio
async def test_company_not_found():
    handler = GetFinancialReportsHandler(
        company_repo=FakeCompanyRepo([]),
        financial_repo=FakeFinancialRepo(),
    )
    with pytest.raises(CompanyNotFoundError):
        await handler.handle(GetFinancialReportsQuery(ticker="UNKNOWN"))


@pytest.mark.asyncio
async def test_limit_respected(apple_company):
    from app.domain.entities import FinancialReport
    from decimal import Decimal
    from datetime import date

    reports = [
        FinancialReport(
            ticker="AAPL", period=f"202{i}", period_type="annual",
            fiscal_year=2020 + i, fiscal_quarter=None,
            revenue=Decimal("100000000000"), gross_profit=None,
            operating_income=None, net_income=Decimal("20000000000"),
            ebitda=None, eps=None, eps_diluted=Decimal("1.0"),
            total_assets=None, total_liabilities=None,
            total_equity=None, total_debt=None,
            cash_and_equivalents=None, operating_cash_flow=None,
            capital_expenditures=None, free_cash_flow=None,
            report_date=date(2020 + i, 11, 1), source="polygon",
        )
        for i in range(5)
    ]
    handler = GetFinancialReportsHandler(
        company_repo=FakeCompanyRepo([apple_company]),
        financial_repo=FakeFinancialRepo(reports=reports),
    )
    result = await handler.handle(GetFinancialReportsQuery(ticker="AAPL", limit=3))
    assert len(result) == 3