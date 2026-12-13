from __future__ import annotations

from datetime import datetime, timezone, timedelta
from decimal import Decimal
from typing import Any

from app.grpc.client import MarketServiceClient, OHLCVDto, PriceBarDto


def _make_bars(ticker: str, n: int = 100) -> tuple[PriceBarDto, ...]:
    now   = datetime.now(timezone.utc)
    price = Decimal("150.00")
    bars  = []
    for i in range(n):
        close = price + Decimal(str(i * 0.1))
        bars.append(PriceBarDto(
            time   = now - timedelta(days=n - i),
            ticker = ticker,
            open   = close - Decimal("0.5"),
            high   = close + Decimal("1.0"),
            low    = close - Decimal("1.0"),
            close  = close,
            volume = 1_000_000 + i * 1000,
        ))
    return tuple(bars)


class FakeMarketServiceClient:
    def __init__(self, ticker: str = "AAPL", n_bars: int = 100) -> None:
        self._bars   = _make_bars(ticker, n_bars)
        self._ticker = ticker

    async def __aenter__(self) -> "FakeMarketServiceClient":
        return self

    async def __aexit__(self, *_: Any) -> None:
        pass

    async def get_ohlcv(self, ticker: str, interval: str, *args, **kwargs) -> OHLCVDto:
        return OHLCVDto(ticker=ticker, interval=interval, bars=self._bars)

    async def get_last_price(self, ticker: str) -> Decimal:
        return self._bars[-1].close