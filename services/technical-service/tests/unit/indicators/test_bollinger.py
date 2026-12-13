import pytest
import pandas as pd
import numpy as np

from app.indicators.bollinger import BollingerBandsIndicator
from app.domain.exceptions import InsufficientDataError


@pytest.fixture
def ohlcv_df():
    rng    = np.random.default_rng(42)
    closes = 100 + rng.normal(0, 1, 100).cumsum()
    return pd.DataFrame({
        "time":   pd.date_range("2024-01-01", periods=100, freq="1D"),
        "close":  closes, "open": closes - 0.5,
        "high":   closes + 1, "low": closes - 1,
        "volume": [1_000_000] * 100,
    })

def test_bollinger_adds_columns(ohlcv_df):
    result = BollingerBandsIndicator().enrich(ohlcv_df)
    assert {"bb_upper", "bb_middle", "bb_lower", "bb_width", "bb_%b"}.issubset(result.columns)

def test_upper_above_lower(ohlcv_df):
    result = BollingerBandsIndicator().enrich(ohlcv_df).dropna()
    assert (result["bb_upper"] >= result["bb_lower"]).all()

def test_middle_is_sma(ohlcv_df):
    result   = BollingerBandsIndicator(period=20).enrich(ohlcv_df)
    expected = ohlcv_df["close"].rolling(20).mean().round(4)
    pd.testing.assert_series_equal(result["bb_middle"], expected, check_names=False)

def test_bollinger_insufficient_data():
    with pytest.raises(InsufficientDataError):
        BollingerBandsIndicator(period=20).enrich(pd.DataFrame({"close": [100.0] * 5}))