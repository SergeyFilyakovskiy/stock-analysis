from datetime import date, timedelta
from decimal import Decimal
import random

from app.domain.entities import OHLCVBar
from app.domain.exceptions import MarketServiceError


def make_bars(
    n: int = 300,
    end: date = date(2026, 12, 11),
    seed: int = 42,
    start_price: float = 100.0,
) -> list[OHLCVBar]:
    """Детерминированная история дневных свечей (только торговые дни пн–пт)."""
    days: list[date] = []
    current = end
    while len(days) < n:
        if current.weekday() < 5:
            days.append(current)
        current -= timedelta(days=1)
    days.reverse()

    rng = random.Random(seed)
    bars: list[OHLCVBar] = []
    price = start_price
    for day in days:
        open_price = price
        price = max(1.0, price * (1 + rng.gauss(0.0004, 0.015)))
        high = max(open_price, price) * 1.01
        low = min(open_price, price) * 0.99
        bars.append(OHLCVBar(
            timestamp=day,
            open=Decimal(str(round(open_price, 4))),
            high=Decimal(str(round(high, 4))),
            low=Decimal(str(round(low, 4))),
            close=Decimal(str(round(price, 4))),
            volume=rng.randint(1_000_000, 10_000_000),
        ))
    return bars


class FakeMarketClient:
    """Подмена gRPC-клиента market-service для unit-тестов."""

    def __init__(self, bars: list[OHLCVBar] | None = None, error: Exception | None = None) -> None:
        self.bars = bars if bars is not None else make_bars()
        self.error = error
        self.calls: list[tuple[str, int]] = []

    async def get_daily_history(self, ticker: str, years: int = 4) -> list[OHLCVBar]:
        self.calls.append((ticker, years))
        if self.error is not None:
            raise self.error
        return list(self.bars)


class UnavailableMarketClient(FakeMarketClient):
    def __init__(self) -> None:
        super().__init__(error=MarketServiceError("GetOHLCV", "UNAVAILABLE: connection refused"))
