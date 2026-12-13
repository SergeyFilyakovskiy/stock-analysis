from decimal import Decimal
from uuid import UUID


class FakePnlCache:
    def __init__(self, prices: dict[str, Decimal] | None = None) -> None:
        self._cache: dict[UUID, dict] = {}
        self._prices = prices or {}
        self.invalidated: list[UUID] = []

    async def get(self, portfolio_id: UUID) -> dict | None:
        return self._cache.get(portfolio_id)

    async def set(self, portfolio_id: UUID, data: dict) -> None:
        self._cache[portfolio_id] = data

    async def invalidate(self, portfolio_id: UUID) -> None:
        self._cache.pop(portfolio_id, None)
        self.invalidated.append(portfolio_id)

    async def get_price(self, ticker: str) -> Decimal | None:
        return self._prices.get(ticker.upper())

    async def get_prices_batch(self, tickers: list[str]) -> dict[str, Decimal]:
        return {t.upper(): self._prices[t.upper()] for t in tickers if t.upper() in self._prices}