from datetime import datetime
from decimal import Decimal

from app.domain.entities import PriceBar
from app.domain.exceptions import ProviderUnavailableError
from app.infrastructure.external.base import BaseMarketDataProvider


class FakeMarketDataProvider(BaseMarketDataProvider):
    """
    Мок-провайдер для тестов.
    Управляй поведением через флаги и словари.
    """

    def __init__(self, name: str = "fake") -> None:
        self._name          = name
        self.prices:  dict[str, Decimal]    = {}
        self.bars:    dict[str, list[PriceBar]] = {}
        self.should_fail: bool = False

    @property
    def name(self) -> str:
        return self._name

    async def get_last_price(self, ticker: str) -> Decimal:
        if self.should_fail:
            raise ProviderUnavailableError(self._name)
        return self.prices.get(ticker.upper(), Decimal("100.00"))

    async def get_historical_bars(
        self,
        ticker: str,
        from_dt: datetime,
        to_dt: datetime,
        interval: str,
    ) -> list[PriceBar]:
        if self.should_fail:
            raise ProviderUnavailableError(self._name)
        return self.bars.get(ticker.upper(), [])