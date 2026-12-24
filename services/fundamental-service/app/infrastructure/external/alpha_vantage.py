from decimal import Decimal
from typing import Any

import asyncio
import time
import weakref

import httpx

from app.core.config import settings
from app.domain.entities import FinancialReport
from app.domain.exceptions import ExternalAPIError
from app.infrastructure.external.base import BaseFinancialProvider


class AlphaVantageProvider(BaseFinancialProvider):
    """
    Fallback-провайдер через Alpha Vantage.
    Используется если Polygon не вернул данные.
    """

    # Бесплатный план AV ограничен 1 запросом в секунду — сериализуем вызовы,
    # иначе параллельные запросы (annual+quarterly) получают отказ.
    # Lock создаётся на каждый event loop: Celery-задачи запускаются
    # через asyncio.run(), и lock от прошлого loop вызывает RuntimeError
    _rate_locks: weakref.WeakKeyDictionary = weakref.WeakKeyDictionary()
    _last_request_ts: float = 0.0

    @classmethod
    async def _throttle(cls) -> None:
        loop = asyncio.get_running_loop()
        lock = cls._rate_locks.get(loop)
        if lock is None:
            lock = asyncio.Lock()
            cls._rate_locks[loop] = lock
        async with lock:
            elapsed = time.monotonic() - cls._last_request_ts
            if elapsed < 1.1:
                await asyncio.sleep(1.1 - elapsed)
            cls._last_request_ts = time.monotonic()

    @property
    def provider_name(self) -> str:
        return "alpha_vantage"

    @staticmethod
    def _check_quota(data: dict) -> None:
        # При исчерпании дневной квоты AV отвечает 200 с сообщением вместо данных
        for key in ("Information", "Note", "Error Message"):
            if key in data:
                raise ExternalAPIError("alpha_vantage", str(data[key])[:200])

    async def get_financials(
        self,
        ticker: str,
        limit: int = 8,
        period_type: str = "annual",
        statement_type: str = "INCOME_STATEMENT",
    ) -> list[FinancialReport]:
        function = statement_type
        await self._throttle()
        async with httpx.AsyncClient(timeout=15.0) as client:
            resp = await client.get(
                f"{settings.ALPHA_VANTAGE_BASE_URL}/query",
                params={
                    "function": function,
                    "symbol": ticker,
                    "apikey": settings.ALPHA_VANTAGE_KEY.get_secret_value(),
                },
            )
            if resp.status_code != 200:
                raise ExternalAPIError("alpha_vantage", f"{resp.status_code}: {resp.text[:200]}")
            data = resp.json()
            self._check_quota(data)

        key = "annualReports" if period_type == "annual" else "quarterlyReports"
        reports_raw = data.get(key, [])[:limit]
        return [
            self._parse_report(ticker, r, period_type, i)
            for i, r in enumerate(reports_raw)
        ]

    async def get_company_details(self, ticker: str) -> dict:
        await self._throttle()
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.get(
                f"{settings.ALPHA_VANTAGE_BASE_URL}/query",
                params={
                    "function": "OVERVIEW",
                    "symbol": ticker,
                    "apikey": settings.ALPHA_VANTAGE_KEY.get_secret_value(),
                },
            )
            if resp.status_code != 200:
                raise ExternalAPIError("alpha_vantage", f"{resp.status_code}")
            data = resp.json()
            self._check_quota(data)
            return data

    @staticmethod
    def _parse_report(
        ticker: str, data: dict[str, Any], period_type: str, index: int
    ) -> FinancialReport:
        def dec(key: str) -> Decimal | None:
            v = data.get(key)
            if v in (None, "None", ""):
                return None
            try:
                return Decimal(str(v))
            except Exception:
                return None

        fiscal_date = data.get("fiscalDateEnding", "")
        year = int(fiscal_date[:4]) if fiscal_date else 2024
        period_str = f"{year}FY" if period_type == "annual" else f"{year}Q{4 - index % 4}"
        quarter = None if period_type == "annual" else (4 - index % 4)

        net_income = dec("netIncome")
        ocf = dec("operatingCashflow")
        capex = dec("capitalExpenditures")
        fcf = (ocf - capex) if ocf and capex else None

        return FinancialReport(
            ticker=ticker,
            period=period_str,
            period_type=period_type,
            fiscal_year=year,
            fiscal_quarter=quarter,
            revenue=dec("totalRevenue"),
            gross_profit=dec("grossProfit"),
            operating_income=dec("operatingIncome"),
            net_income=net_income,
            ebitda=dec("ebitda"),
            eps=dec("reportedEPS"),
            total_assets=dec("totalAssets") if "totalAssets" in data else None,
            total_liabilities=dec("totalLiabilities") if "totalLiabilities" in data else None,
            total_equity=dec("totalShareholderEquity") if "totalShareholderEquity" in data else None,
            total_debt=dec("shortLongTermDebtTotal") if "shortLongTermDebtTotal" in data else None,
            cash_and_equivalents=(
                dec("cashAndCashEquivalentsAtCarryingValue")
                if "cashAndCashEquivalentsAtCarryingValue" in data else None
            ),
            operating_cash_flow=ocf,
            capital_expenditures=capex,
            free_cash_flow=fcf,
            source="alpha_vantage",
        )
