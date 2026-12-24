import logging

from app.domain.entities import FinancialReport
from app.domain.exceptions import ExternalAPIError
from app.infrastructure.external.alpha_vantage import AlphaVantageProvider
from app.infrastructure.external.polygon import PolygonProvider

logger = logging.getLogger(__name__)


class FinancialDataFacade:
    """
    Facade: сначала пробует Polygon, при ошибке — fallback на Alpha Vantage.
    Вызывающий код не знает, какой провайдер ответил.
    """

    def __init__(self) -> None:
        from app.core.config import settings

        if settings.MOCK_DATA_PROVIDERS:
            from app.infrastructure.external.mock import MockFinancialProvider

            self._polygon = MockFinancialProvider()
            self._alpha_vantage = MockFinancialProvider()
            return

        self._polygon = PolygonProvider()
        self._alpha_vantage = AlphaVantageProvider()

    async def get_financials(
        self,
        ticker: str,
        limit: int = 8,
        period_type: str = "annual",
        statement_type: str = "INCOME_STATEMENT",
    ) -> list[FinancialReport]:
        try:
            reports = await self._polygon.get_financials(ticker, limit, period_type, statement_type)
            if reports:
                return reports
            logger.warning("[Polygon] Empty response for %s, trying Alpha Vantage", ticker)
        except ExternalAPIError as e:
            logger.warning("[Polygon] Failed for %s: %s — trying Alpha Vantage", ticker, e)

        return await self._alpha_vantage.get_financials(ticker, limit, period_type, statement_type)

    async def get_company_details(self, ticker: str) -> dict:
        try:
            details = await self._polygon.get_company_details(ticker)
            if details:
                return details
        except ExternalAPIError as e:
            logger.warning("[Polygon] get_company_details failed: %s", e)
        return await self._alpha_vantage.get_company_details(ticker)
