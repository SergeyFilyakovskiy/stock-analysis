"""
Детерминированный mock-провайдер рыночных данных для проверки всей системы
без внешних API и их лимитов. Включается через MOCK_DATA_PROVIDERS=1.

Серия цен — детерминированная функция от (ticker, timestamp): одинаковые
бары возвращаются при любом диапазоне запроса, дневные и внутридневные
данные согласованы между собой. Торговые часы имитируются как в США:
пн–пт, 13:30–20:00 UTC (09:30–16:00 ET); дневные бары — только будни.
"""

from datetime import datetime, time, timedelta, timezone
from decimal import Decimal
from math import sin, cos
from zlib import crc32

from app.domain.entities import PriceBar
from app.infrastructure.external.base import BaseMarketDataProvider

_INTERVALS = {
    "1m":  timedelta(minutes=1),
    "5m":  timedelta(minutes=5),
    "15m": timedelta(minutes=15),
    "30m": timedelta(minutes=30),
    "1h":  timedelta(hours=1),
    "4h":  timedelta(hours=4),
    "1d":  timedelta(days=1),
}

_MAX_BARS = 5000

_MARKET_OPEN = time(13, 30)
_MARKET_CLOSE = time(20, 0)


def _base_price(ticker: str) -> float:
    return 30.0 + crc32(ticker.upper().encode()) % 470


def _phase(ticker: str) -> float:
    return (crc32(ticker.upper().encode()) % 360) / 57.0


def mock_close(ticker: str, ts: datetime) -> float:
    """Детерминированная «цена» тикера в момент времени."""
    t = ts.timestamp() / 86400.0
    phase = _phase(ticker)
    wave = 1 + 0.25 * sin(t / 9 + phase) + 0.08 * sin(t / 2.7 + phase * 2) + 0.03 * cos(t / 1.3)
    return round(_base_price(ticker) * wave, 4)


def _is_trading_time(ts: datetime) -> bool:
    if ts.weekday() >= 5:
        return False
    return _MARKET_OPEN <= ts.time() < _MARKET_CLOSE


class MockMarketDataProvider(BaseMarketDataProvider):

    @property
    def name(self) -> str:
        return "mock"

    async def get_last_price(self, ticker: str) -> Decimal:
        now = datetime.now(timezone.utc)
        return Decimal(str(mock_close(ticker, now)))

    async def get_historical_bars(
        self,
        ticker: str,
        from_dt: datetime,
        to_dt: datetime,
        interval: str,
    ) -> list[PriceBar]:
        step = _INTERVALS.get(interval)
        if step is None:
            return []
        if from_dt.tzinfo is None:
            from_dt = from_dt.replace(tzinfo=timezone.utc)
        if to_dt.tzinfo is None:
            to_dt = to_dt.replace(tzinfo=timezone.utc)

        bars: list[PriceBar] = []
        if interval == "1d":
            day = from_dt.date()
            while day <= to_dt.date() and len(bars) < _MAX_BARS:
                ts = datetime.combine(day, time(0, 0), tzinfo=timezone.utc)
                if ts.weekday() < 5:
                    bars.append(self._make_bar(ticker, ts, step, interval))
                day += timedelta(days=1)
        else:
            ts = from_dt.replace(second=0, microsecond=0)
            while ts <= to_dt and len(bars) < _MAX_BARS:
                if _is_trading_time(ts):
                    bars.append(self._make_bar(ticker, ts, step, interval))
                ts += step

        return bars

    @staticmethod
    def _make_bar(ticker: str, ts: datetime, step: timedelta, interval: str) -> PriceBar:
        open_ = mock_close(ticker, ts - step)
        close = mock_close(ticker, ts)
        high = max(open_, close) * 1.004
        low = min(open_, close) * 0.996

        seed = crc32(f"{ticker}:{interval}:{ts.isoformat()}".encode())
        day_fraction = step / timedelta(days=1)
        volume = int((1_000_000 + seed % 20_000_000) * max(day_fraction, 1 / 390))

        return PriceBar(
            time=ts,
            ticker=ticker.upper(),
            open=Decimal(str(open_)),
            high=Decimal(str(round(high, 4))),
            low=Decimal(str(round(low, 4))),
            close=Decimal(str(close)),
            volume=volume,
            source="mock",
        )
