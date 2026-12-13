from decimal import Decimal


class FakeMarketClient:
    def __init__(self, prices: dict[str, Decimal] | None = None) -> None:
        self._prices = prices or {}

    async def get_last_price_batch(self, tickers: list[str]) -> dict[str, Decimal]:
        return {t.upper(): self._prices[t.upper()] for t in tickers if t.upper() in self._prices}