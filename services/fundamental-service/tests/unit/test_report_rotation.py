from datetime import date, timedelta
from decimal import Decimal

from app.infrastructure.external.alpha_vantage import AlphaVantageProvider
from app.workers.report_importer import rotation_statement_type


def test_rotation_covers_three_statements():
    days = [date(2026, 12, 24) + timedelta(days=i) for i in range(3)]
    types = [rotation_statement_type(day) for day in days]
    assert set(types) == {"INCOME_STATEMENT", "BALANCE_SHEET", "CASH_FLOW"}


def test_rotation_is_deterministic():
    day = date(2026, 12, 24)
    assert rotation_statement_type(day) == rotation_statement_type(day)


def test_parse_balance_sheet_fields():
    raw = {
        "fiscalDateEnding": "2025-12-31",
        "totalAssets": "350000000000",
        "totalLiabilities": "290000000000",
        "totalShareholderEquity": "60000000000",
        "shortLongTermDebtTotal": "100000000000",
        "cashAndCashEquivalentsAtCarryingValue": "30000000000",
    }
    report = AlphaVantageProvider._parse_report("AAPL", raw, "annual", 0)
    assert report.total_assets == Decimal("350000000000")
    assert report.total_liabilities == Decimal("290000000000")
    assert report.total_equity == Decimal("60000000000")
    assert report.total_debt == Decimal("100000000000")
    assert report.cash_and_equivalents == Decimal("30000000000")
    assert report.revenue is None


def test_parse_income_does_not_invent_balance():
    raw = {"fiscalDateEnding": "2025-12-31", "totalRevenue": "400000000000"}
    report = AlphaVantageProvider._parse_report("AAPL", raw, "annual", 0)
    assert report.revenue == Decimal("400000000000")
    assert report.total_equity is None
