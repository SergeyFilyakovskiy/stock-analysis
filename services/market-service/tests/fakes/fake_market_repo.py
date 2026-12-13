from datetime import datetime
from decimal import Decimal
from typing import Optional

from app.domain.entities import Security, PriceBar, Dividend, MarketIndex
from app.domain.interfaces import IMarketRepository


class FakeMarketRepository(IMarketRepository):

    def __init__(self) -> None:
        self.securities:    dict[str, Security]    = {}
        self.price_bars:    list[PriceBar]         = []
        self.dividends:     list[Dividend]         = []
        self.market_indices: list[MarketIndex]     = []

    async def get_security(self, ticker: str) -> Optional[Security]:
        return self.securities.get(ticker.upper())

    async def search_securities(self, query: str) -> list[Security]:
        return [
            s for s in self.securities.values()
            if query.lower() in s.name.lower() or query.upper() == s.ticker
        ]

    async def get_price_history(
        self,
        ticker: str,
        from_dt: datetime,
        to_dt: datetime,
    ) -> list[PriceBar]:
        return [
            b for b in self.price_bars
            if b.ticker == ticker.upper()
            and from_dt <= b.time <= to_dt
        ]

    async def get_ohlcv(
        self,
        ticker: str,
        from_dt: datetime,
        to_dt: datetime,
        interval: str,
    ) -> list[PriceBar]:
        return await self.get_price_history(ticker, from_dt, to_dt)

    async def get_last_price(self, ticker: str) -> Optional[Decimal]:
        bars = [b for b in self.price_bars if b.ticker == ticker.upper()]
        return bars[-1].close if bars else None

    async def save_price_bars(self, bars: list[PriceBar]) -> None:
        self.price_bars.extend(bars)

    async def get_dividends(
        self,
        ticker: str,
        from_date: Optional[str] = None,
        to_date: Optional[str] = None,
    ) -> list[Dividend]:
        result = [d for d in self.dividends if d.ticker == ticker.upper()]
        if from_date:
            result = [d for d in result if str(d.ex_date) >= from_date]
        if to_date:
            result = [d for d in result if str(d.ex_date) <= to_date]
        return result

    async def get_market_indices(self) -> list[MarketIndex]:
        return self.market_indices