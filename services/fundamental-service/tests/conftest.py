import pytest
from decimal import Decimal
from datetime import date

from app.domain.entities import (
    Company, FinancialReport, FinancialMetrics, AnalystRating
)
from app.domain.value_objects import ValuationResult


@pytest.fixture
def apple_company() -> Company:
    return Company(
        ticker="AAPL",
        name="Apple Inc.",
        sector="Technology",
        industry="Consumer Electronics",
        market_cap=Decimal("3000000000000"),
        country="US",
        description="Makes iPhones",
    )


@pytest.fixture
def apple_metrics() -> FinancialMetrics:
    return FinancialMetrics(
        ticker="AAPL",
        calculated_at=date(2024, 12, 31),
        pe=Decimal("29.5"),
        pb=Decimal("45.2"),
        ps=Decimal("7.8"),
        ev_ebitda=Decimal("22.1"),
        roe=Decimal("1.47"),
        roa=Decimal("0.28"),
        roic=Decimal("0.55"),
        gross_margin=Decimal("0.46"),
        net_margin=Decimal("0.25"),
        ebitda_margin=Decimal("0.33"),
        debt_equity=Decimal("1.77"),
        current_ratio=None,
        interest_coverage=None,
        fcf_yield=Decimal("0.034"),
        fcf_per_share=Decimal("6.43"),
        dividend_yield=Decimal("0.005"),
        payout_ratio=Decimal("0.15"),
    )


@pytest.fixture
def apple_report() -> FinancialReport:
    return FinancialReport(
        ticker="AAPL",
        period="2024",
        period_type="annual",
        fiscal_year=2024,
        fiscal_quarter=None,
        revenue=Decimal("391035000000"),
        gross_profit=Decimal("180683000000"),
        operating_income=Decimal("123216000000"),
        net_income=Decimal("93736000000"),
        ebitda=Decimal("134661000000"),
        eps=Decimal("6.11"),
        eps_diluted=Decimal("6.08"),
        total_assets=Decimal("364980000000"),
        total_liabilities=Decimal("308030000000"),
        total_equity=Decimal("56950000000"),
        total_debt=Decimal("104590000000"),
        cash_and_equivalents=Decimal("29965000000"),
        operating_cash_flow=Decimal("118254000000"),
        capital_expenditures=Decimal("9447000000"),
        free_cash_flow=Decimal("108807000000"),
        report_date=date(2024, 11, 1),
        source="polygon",
    )


@pytest.fixture
def apple_rating() -> AnalystRating:
    return AnalystRating(
        ticker="AAPL",
        analyst_firm="Goldman Sachs",
        rating="buy",
        target_price=Decimal("240.00"),
        rating_date=date(2024, 10, 15),
        previous_rating="neutral",
        previous_target=Decimal("210.00"),
    )