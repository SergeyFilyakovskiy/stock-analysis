from decimal import Decimal
from app.grpc_client.market_client import MarketServiceClient, OHLCVCandle


class FakeMarketClient(MarketServiceClient):

    def __init__(
        self,
        prices: dict[str, Decimal] | None = None,
        candles: dict[str, list[OHLCVCandle]] | None = None,
    ) -> None:
        self._prices = prices or {}
        self._candles = candles or {}

    async def get_last_price(self, symbol: str) -> Decimal:
        return self._prices.get(symbol, Decimal("150.00"))

    async def get_ohlcv(
        self, symbol: str, timeframe: str = "1D", limit: int = 252
    ) -> list[OHLCVCandle]:
        return self._candles.get(symbol, [])
    
    async def get_current_price(self, ticker: str) -> Decimal | None:
        return self._prices.get(ticker)