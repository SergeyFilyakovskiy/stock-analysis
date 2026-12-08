from datetime import date, timedelta
from decimal import Decimal

from app.core.config import settings
from app.domain.entities import OHLCVBar
from app.domain.exceptions import InsufficientHistoryError, InvalidOHLCVError


def prepare_history(bars: list[OHLCVBar], min_length: int | None = None) -> list[OHLCVBar]:
    unique: dict[date, OHLCVBar] = {}
    for bar in bars:
        prices = (bar.open, bar.high, bar.low, bar.close)
        if any(not price.is_finite() or price <= 0 for price in prices):
            raise InvalidOHLCVError(f"Invalid price at {bar.timestamp}")
        if bar.volume < 0:
            raise InvalidOHLCVError(f"Invalid volume at {bar.timestamp}")
        if bar.high < max(bar.open, bar.close, bar.low) or bar.low > min(bar.open, bar.close, bar.high):
            raise InvalidOHLCVError(f"Inconsistent OHLCV bar at {bar.timestamp}")
        unique[bar.timestamp] = bar

    result = sorted(unique.values(), key=lambda item: item.timestamp)
    required = min_length or settings.MIN_HISTORY_LENGTH
    if len(result) < required:
        raise InsufficientHistoryError(len(result), required)
    return result


def chronological_split(bars: list[OHLCVBar]) -> tuple[list[OHLCVBar], list[OHLCVBar], list[OHLCVBar]]:
    train_end = int(len(bars) * 0.7)
    validation_end = int(len(bars) * 0.85)
    if min(train_end, validation_end - train_end, len(bars) - validation_end) < settings.MAX_HORIZON:
        raise InsufficientHistoryError(len(bars), settings.MIN_HISTORY_LENGTH)
    return bars[:train_end], bars[train_end:validation_end], bars[validation_end:]


def future_trading_days(last_date: date, horizon: int) -> list[date]:
    dates: list[date] = []
    current = last_date
    while len(dates) < horizon:
        current += timedelta(days=1)
        if current.weekday() < 5:
            dates.append(current)
    return dates
