from dataclasses import replace
from datetime import date
from decimal import Decimal

import pytest

from app.application.services.preprocessing import (
    chronological_split,
    future_trading_days,
    prepare_history,
)
from app.domain.exceptions import InsufficientHistoryError, InvalidOHLCVError
from tests.fakes.fake_market_client import make_bars


def test_prepare_history_sorts_and_deduplicates():
    bars = make_bars(260)
    shuffled = list(reversed(bars)) + [bars[10]]
    result = prepare_history(shuffled)
    assert [bar.timestamp for bar in result] == sorted({bar.timestamp for bar in bars})
    assert len(result) == len(bars)


def test_prepare_history_rejects_non_positive_price():
    bars = make_bars(260)
    bars[100] = replace(bars[100], close=Decimal("0"))
    with pytest.raises(InvalidOHLCVError):
        prepare_history(bars)


def test_prepare_history_rejects_negative_volume():
    bars = make_bars(260)
    bars[100] = replace(bars[100], volume=-1)
    with pytest.raises(InvalidOHLCVError):
        prepare_history(bars)


def test_prepare_history_rejects_inconsistent_bar():
    bars = make_bars(260)
    bars[100] = replace(bars[100], high=Decimal("0.01"))
    with pytest.raises(InvalidOHLCVError):
        prepare_history(bars)


def test_prepare_history_insufficient_history():
    bars = make_bars(100)
    with pytest.raises(InsufficientHistoryError) as excinfo:
        prepare_history(bars)
    assert excinfo.value.have == 100
    assert excinfo.value.need == 250
    assert excinfo.value.code == "INSUFFICIENT_HISTORY"


def test_prepare_history_custom_min_length():
    bars = make_bars(100)
    assert len(prepare_history(bars, min_length=50)) == 100


def test_chronological_split_no_time_overlap():
    bars = prepare_history(make_bars(300))
    train, validation, test = chronological_split(bars)
    assert train + validation + test == bars
    assert max(bar.timestamp for bar in train) < min(bar.timestamp for bar in validation)
    assert max(bar.timestamp for bar in validation) < min(bar.timestamp for bar in test)
    assert len(train) == int(len(bars) * 0.7)
    assert len(validation) == int(len(bars) * 0.85) - len(train)


def test_chronological_split_too_short():
    bars = prepare_history(make_bars(260), min_length=260)
    with pytest.raises(InsufficientHistoryError):
        chronological_split(bars[:60])


def test_future_trading_days_skips_weekends():
    friday = date(2026, 12, 11)
    assert friday.weekday() == 4
    dates = future_trading_days(friday, 3)
    assert dates == [date(2026, 12, 14), date(2026, 12, 15), date(2026, 12, 16)]


def test_future_trading_days_horizon_20():
    dates = future_trading_days(date(2026, 12, 11), 20)
    assert len(dates) == 20
    assert all(day.weekday() < 5 for day in dates)
    assert dates == sorted(set(dates))
