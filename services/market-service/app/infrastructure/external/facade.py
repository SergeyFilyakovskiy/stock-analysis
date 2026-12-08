from datetime import datetime
from decimal import Decimal
from typing import Optional

from app.domain.entities import PriceBar
from app.domain.exceptions import ProviderUnavailableError
from app.infrastructure.cache.price_cache import PriceCache
from app.infrastructure.external.base import BaseMarketDataProvider


_INDEX_SYMBOLS = {
    "SPX": "I:SPX",
    "NDX": "I:NDX",
    "DJI": "I:DJI",
    "VIX": "I:VIX",
}


def build_providers() -> tuple[BaseMarketDataProvider, BaseMarketDataProvider]:
    """Primary/fallback провайдеры; при MOCK_DATA_PROVIDERS=1 — только mock."""
    from app.core.config import settings

    if settings.MOCK_DATA_PROVIDERS:
        from app.infrastructure.external.mock import MockMarketDataProvider

        mock = MockMarketDataProvider()
        return mock, mock

    from app.infrastructure.external.alpha_vantage import AlphaVantageProvider
    from app.infrastructure.external.massive import MassiveProvider

    # Massive первичный: дневная квота AV (25 запросов/день) нужна
    # fundamental-service для импорта отчётов, а не для живых цен
    primary = MassiveProvider(api_key=settings.MASSIVE_KEY.get_secret_value())
    fallback = AlphaVantageProvider(api_key=settings.ALPHA_VANTAGE_KEY.get_secret_value())
    return primary, fallback


class MarketDataFacade:
    """
    Стратегия: cache → primary → fallback.
    Скрывает два провайдера за единым интерфейсом.
    """

    def __init__(
        self,
        cache:    PriceCache,
        primary:  BaseMarketDataProvider,
        fallback: BaseMarketDataProvider,
    ) -> None:
        self._cache    = cache
        self._primary  = primary
        self._fallback = fallback

    async def get_last_price(self, ticker: str) -> Decimal:
        # 1. Смотрим кэш
        cached = await self._cache.get(ticker)
        if cached is not None:
            return cached

        # 2. Пробуем primary
        try:
            price = await self._primary.get_last_price(ticker)
        except ProviderUnavailableError:
            # 3. Fallback
            price = await self._fallback.get_last_price(ticker)

        # 4. Кладём в кэш
        await self._cache.set(ticker, price, ttl=60)
        return price

    async def get_index_price(self, index_code: str) -> Decimal:
        code = index_code.upper()
        return await self.get_last_price(_INDEX_SYMBOLS.get(code, code))

    async def get_historical_bars(
        self,
        ticker: str,
        from_dt: datetime,
        to_dt: datetime,
        interval: str,
    ) -> list[PriceBar]:
        try:
            return await self._primary.get_historical_bars(
                ticker, from_dt, to_dt, interval
            )
        except ProviderUnavailableError:
            return await self._fallback.get_historical_bars(
                ticker, from_dt, to_dt, interval
            )