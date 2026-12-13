import pytest
import pandas as pd

from app.indicators.rsi import RSIIndicator
from app.domain.exceptions import InsufficientDataError


@pytest.fixture
def ohlcv_df():
    closes = [100.0 + i * 0.5 for i in range(100)]
    return pd.DataFrame({
        "time":   pd.date_range("2024-01-01", periods=100, freq="1D"),
        "open":   closes,
        "high":   [c + 1 for c in closes],
        "low":    [c - 1 for c in closes],
        "close":  closes,
        "volume": [1_000_000] * 100,
    })


def test_rsi_adds_column(ohlcv_df):
    result = RSIIndicator(period=14).enrich(ohlcv_df)
    assert "rsi" in result.columns

def test_rsi_does_not_mutate_input(ohlcv_df):
    RSIIndicator(period=14).enrich(ohlcv_df)
    assert "rsi" not in ohlcv_df.columns

def test_rsi_range(ohlcv_df):
    result = RSIIndicator(period=14).enrich(ohlcv_df)
    valid  = result["rsi"].dropna()
    assert (valid >= 0).all() and (valid <= 100).all()

def test_rsi_uptrend_is_high(ohlcv_df):
    import numpy as np
    rng    = np.random.default_rng(0)
    closes = [100.0 + i * 0.5 + rng.normal(0, 0.1) for i in range(100)]
    df = pd.DataFrame({
        "time":   pd.date_range("2024-01-01", periods=100, freq="1D"),
        "open":   closes, "high": [c + 1 for c in closes],
        "low":    [c - 1 for c in closes], "close": closes,
        "volume": [1_000_000] * 100,
    })
    result = RSIIndicator(period=14).enrich(df)
    print(result[["close", "rsi"]].tail(20).to_string())
    assert result["rsi"].iloc[-1] > 50

def test_rsi_insufficient_data():
    with pytest.raises(InsufficientDataError):
        RSIIndicator(period=14).enrich(pd.DataFrame({"close": [100.0] * 5}))

def test_rsi_min_periods():
    assert RSIIndicator(period=14).min_periods == 15