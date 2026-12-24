"""
Детерминированный mock-провайдер финансовых данных для проверки всей системы
без внешних API и их лимитов. Включается через MOCK_DATA_PROVIDERS=1.

Отчёты содержат в том числе баланс (assets/equity/debt/cash), которого нет
в бесплатном Alpha Vantage INCOME_STATEMENT, поэтому в mock-режиме работают
все метрики screener/compare: ROE, ROA, Debt/Equity, P/E, P/S, маржи.
Все значения вычисляются из хэша тикера и периода — повторные вызовы
возвращают те же данные.
"""

from datetime import date, datetime, timezone
from decimal import Decimal
from math import sin, cos
from zlib import crc32

from app.domain.entities import FinancialReport
from app.infrastructure.external.base import BaseFinancialProvider

_D = Decimal

_COMPANIES = {
    "AAPL":  ("Apple Inc.", "Technology", "Consumer Electronics"),
    "MSFT":  ("Microsoft Corporation", "Technology", "Software—Infrastructure"),
    "NVDA":  ("NVIDIA Corporation", "Technology", "Semiconductors"),
    "AMD":   ("Advanced Micro Devices, Inc.", "Technology", "Semiconductors"),
    "INTC":  ("Intel Corporation", "Technology", "Semiconductors"),
    "GOOGL": ("Alphabet Inc.", "Communication Services", "Internet Content & Information"),
    "META":  ("Meta Platforms, Inc.", "Communication Services", "Internet Content & Information"),
    "NFLX":  ("Netflix, Inc.", "Communication Services", "Entertainment"),
    "DIS":   ("The Walt Disney Company", "Communication Services", "Entertainment"),
    "AMZN":  ("Amazon.com, Inc.", "Consumer Cyclical", "Internet Retail"),
    "TSLA":  ("Tesla, Inc.", "Consumer Cyclical", "Auto Manufacturers"),
    "BA":    ("The Boeing Company", "Industrials", "Aerospace & Defense"),
    "JNJ":   ("Johnson & Johnson", "Healthcare", "Drug Manufacturers"),
    "PFE":   ("Pfizer Inc.", "Healthcare", "Drug Manufacturers"),
    "JPM":   ("JPMorgan Chase & Co.", "Financial Services", "Banks—Diversified"),
    "MA":    ("Mastercard Incorporated", "Financial Services", "Credit Services"),
    "V":     ("Visa Inc.", "Financial Services", "Credit Services"),
    "KO":    ("The Coca-Cola Company", "Consumer Defensive", "Beverages—Non-Alcoholic"),
    "PEP":   ("PepsiCo, Inc.", "Consumer Defensive", "Beverages—Non-Alcoholic"),
    "XOM":   ("Exxon Mobil Corporation", "Energy", "Oil & Gas Integrated"),
}


def _seed(ticker: str) -> int:
    return crc32(ticker.upper().encode())


def _shares(ticker: str) -> Decimal:
    return _D(1_000_000_000 + (_seed(ticker) >> 5) % 15 * 1_000_000_000)


def mock_close(ticker: str, ts: datetime) -> float:
    """Та же ценовая модель, что в market-service mock — для market_cap."""
    base = 30.0 + _seed(ticker) % 470
    phase = (_seed(ticker) % 360) / 57.0
    t = ts.timestamp() / 86400.0
    wave = 1 + 0.25 * sin(t / 9 + phase) + 0.08 * sin(t / 2.7 + phase * 2) + 0.03 * cos(t / 1.3)
    return round(base * wave, 4)


def _margins(ticker: str) -> tuple[Decimal, Decimal]:
    seed = _seed(ticker)
    gross = _D("0.35") + _D((seed >> 3) % 40) / 100
    net = _D("0.08") + _D((seed >> 7) % 25) / 100
    return gross, net


def _annual_revenue(ticker: str, year: int) -> Decimal:
    base = _D(5_000_000_000 + _seed(ticker) % 45 * 10_000_000_000)
    growth = _D("1.08") + _D(crc32(f"{ticker}:{year}".encode()) % 7) / 100
    current_year = date.today().year
    years_back = current_year - 1 - year
    revenue = base
    for _ in range(max(years_back, 0)):
        revenue /= growth
    for _ in range(max(-years_back, 0)):
        revenue *= growth
    return revenue.quantize(_D("1"))


def _quarter_end(year: int, quarter: int) -> date:
    return date(year, quarter * 3 + 1, 1) - date.resolution if quarter < 4 else date(year, 12, 31)


class MockFinancialProvider(BaseFinancialProvider):

    @property
    def provider_name(self) -> str:
        return "mock"

    async def get_financials(
        self,
        ticker: str,
        limit: int = 8,
        period_type: str = "annual",
        statement_type: str = "INCOME_STATEMENT",
    ) -> list[FinancialReport]:
        if period_type == "annual":
            current = date.today().year - 1
            return [
                self._annual_report(ticker, current - i) for i in range(limit)
            ]

        reports = []
        year, quarter = self._last_quarter()
        for _ in range(limit):
            reports.append(self._quarterly_report(ticker, year, quarter))
            quarter -= 1
            if quarter == 0:
                year, quarter = year - 1, 4
        return reports

    async def get_company_details(self, ticker: str) -> dict:
        ticker = ticker.upper()
        name, sector, industry = _COMPANIES.get(
            ticker, (f"{ticker} Inc.", "Technology", "Software")
        )
        price = _D(str(mock_close(ticker, datetime.now(timezone.utc))))
        shares = _shares(ticker)
        market_cap = (shares * price).quantize(_D("0.01"))
        return {
            "name": name,
            "sector": sector,
            "industry": industry,
            # import handler читает sector/industry из sic_description
            "sic_description": sector,
            "locale": "us",
            "description": f"{name} — mock-данные для тестирования ({industry}).",
            "weighted_shares_outstanding": int(shares),
            "market_cap": float(market_cap),
        }

    @staticmethod
    def _last_quarter() -> tuple[int, int]:
        today = date.today()
        quarter = (today.month - 1) // 3
        if quarter == 0:
            return today.year - 1, 4
        return today.year, quarter

    def _annual_report(self, ticker: str, year: int) -> FinancialReport:
        revenue = _annual_revenue(ticker, year)
        return self._build_report(
            ticker=ticker,
            period=f"{year}FY",
            period_type="annual",
            fiscal_year=year,
            fiscal_quarter=None,
            revenue=revenue,
            report_date=date(year, 12, 31),
        )

    def _quarterly_report(self, ticker: str, year: int, quarter: int) -> FinancialReport:
        annual = _annual_revenue(ticker, year)
        weight = _D("0.22") + _D("0.02") * quarter
        revenue = (annual * weight).quantize(_D("1"))
        return self._build_report(
            ticker=ticker,
            period=f"{year}Q{quarter}",
            period_type="quarterly",
            fiscal_year=year,
            fiscal_quarter=quarter,
            revenue=revenue,
            report_date=_quarter_end(year, quarter),
        )

    def _build_report(
        self,
        ticker: str,
        period: str,
        period_type: str,
        fiscal_year: int,
        fiscal_quarter: int | None,
        revenue: Decimal,
        report_date: date,
    ) -> FinancialReport:
        gross_margin, net_margin = _margins(ticker)
        gross_profit = (revenue * gross_margin).quantize(_D("1"))
        net_income = (revenue * net_margin).quantize(_D("1"))
        operating_income = (revenue * (net_margin + _D("0.06"))).quantize(_D("1"))
        ebitda = (revenue * (net_margin + _D("0.12"))).quantize(_D("1"))

        total_assets = (revenue * _D("2.2")).quantize(_D("1"))
        total_equity = (total_assets * _D("0.45")).quantize(_D("1"))
        total_liabilities = total_assets - total_equity
        total_debt = (total_equity * _D("0.55")).quantize(_D("1"))
        cash = (total_assets * _D("0.12")).quantize(_D("1"))

        ocf = (net_income * _D("1.25")).quantize(_D("1"))
        capex = (revenue * _D("0.06")).quantize(_D("1"))
        shares = _shares(ticker)
        eps = (net_income / shares).quantize(_D("0.0001"))

        return FinancialReport(
            ticker=ticker.upper(),
            period=period,
            period_type=period_type,
            fiscal_year=fiscal_year,
            fiscal_quarter=fiscal_quarter,
            revenue=revenue,
            gross_profit=gross_profit,
            operating_income=operating_income,
            net_income=net_income,
            ebitda=ebitda,
            eps=eps,
            eps_diluted=(eps * _D("0.98")).quantize(_D("0.0001")),
            total_assets=total_assets,
            total_liabilities=total_liabilities,
            total_equity=total_equity,
            total_debt=total_debt,
            cash_and_equivalents=cash,
            operating_cash_flow=ocf,
            capital_expenditures=capex,
            free_cash_flow=ocf - capex,
            report_date=report_date,
            source="mock",
        )
