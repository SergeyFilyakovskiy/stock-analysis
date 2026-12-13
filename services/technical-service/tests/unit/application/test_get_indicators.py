import pytest
import pandas as pd

from app.indicators.pipeline import IndicatorPipeline
from app.indicators.rsi import RSIIndicator
from app.indicators.macd import MACDIndicator


@pytest.fixture
def ohlcv_df():
    closes = [100.0 + i * 0.5 for i in range(100)]
    return pd.DataFrame({
        "time":   pd.date_range("2024-01-01", periods=100, freq="1D"),
        "close":  closes, "open": closes,
        "high":   [c + 1 for c in closes],
        "low":    [c - 1 for c in closes],
        "volume": [1_000_000] * 100,
    })

def test_pipeline_applies_all(ohlcv_df):
    result = IndicatorPipeline([RSIIndicator(14), MACDIndicator()]).calculate(ohlcv_df)
    assert "rsi"  in result.columns
    assert "macd" in result.columns

def test_pipeline_does_not_mutate(ohlcv_df):
    IndicatorPipeline([RSIIndicator(14)]).calculate(ohlcv_df)
    assert "rsi" not in ohlcv_df.columns

def test_pipeline_skips_failed_indicator(ohlcv_df):
    small  = ohlcv_df.iloc[:5].copy()
    result = IndicatorPipeline([RSIIndicator(14), MACDIndicator()]).calculate(small)
    assert isinstance(result, pd.DataFrame)

def test_empty_pipeline(ohlcv_df):
    result = IndicatorPipeline([]).calculate(ohlcv_df)
    pd.testing.assert_frame_equal(result, ohlcv_df)