import pytest
from decimal import Decimal
from datetime import date

from app.domain.entities import Company, FinancialReport, FinancialMetrics


def test_company_creation(apple_company):
    assert apple_company.ticker == "AAPL"
    assert apple_company.sector == "Technology"
    assert apple_company.market_cap == Decimal("3000000000000")


def test_company_ticker_is_string():
    c = Company(
        ticker="msft",
        name="Microsoft",
        sector="Technology",
        industry="Software",
        market_cap=None,
        country="US",
        description=None,
    )
    assert isinstance(c.ticker, str)


def test_financial_report_free_cash_flow(apple_report):
    expected = apple_report.operating_cash_flow - apple_report.capital_expenditures
    assert apple_report.free_cash_flow == expected


def test_financial_metrics_optional_fields(apple_metrics):
    assert apple_metrics.current_ratio is None
    assert apple_metrics.interest_coverage is None
    assert apple_metrics.pe == Decimal("29.5")


def test_financial_report_quarterly():
    report = FinancialReport(
        ticker="AAPL",
        period="2024Q1",
        period_type="quarterly",
        fiscal_year=2024,
        fiscal_quarter=1,
        revenue=Decimal("119575000000"),
        gross_profit=None,
        operating_income=None,
        net_income=Decimal("23636000000"),
        ebitda=None,
        eps=None,
        eps_diluted=Decimal("1.53"),
        total_assets=None,
        total_liabilities=None,
        total_equity=None,
        total_debt=None,
        cash_and_equivalents=None,
        operating_cash_flow=None,
        capital_expenditures=None,
        free_cash_flow=None,
        report_date=date(2024, 2, 1),
        source="polygon",
    )
    assert report.fiscal_quarter == 1
    assert report.period_type == "quarterly"