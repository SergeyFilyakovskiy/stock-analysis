import pytest
import pandas as pd

from app.indicators.macd import MACDIndicator
from app.domain.exceptions import InsufficientDataError


@pytest.fixture
def ohlcv_df():
    closes = [100.0 + i * 0.3 for i in range(100)]
    return pd.DataFrame({
        "time":   pd.date_range("2024-01-01", periods=100, freq="1D"),
        "close":  closes, "open": closes,
        "high":   [c + 1 for c in closes],
        "low":    [c - 1 for c in closes],
        "volume": [1_000_000] * 100,
    })

def test_macd_adds_columns(ohlcv_df):
    result = MACDIndicator().enrich(ohlcv_df)
    assert {"macd", "macd_signal", "macd_hist"}.issubset(result.columns)

def test_macd_hist_equals_diff(ohlcv_df):
    result = MACDIndicator().enrich(ohlcv_df)
    diff   = (result["macd"] - result["macd_signal"]).round(4)
    pd.testing.assert_series_equal(diff, result["macd_hist"], check_names=False)

def test_macd_insufficient_data():
    with pytest.raises(InsufficientDataError):
        MACDIndicator().enrich(pd.DataFrame({"close": [100.0] * 10}))