import pytest
from app.domain.value_objects import SignalType, IndicatorType

def test_signal_type_values():
    assert SignalType.BUY.value == "BUY"
    assert SignalType.SELL.value == "SELL"
    assert SignalType.NEUTRAL.value == "NEUTRAL"

def test_indicator_type_values():
    assert IndicatorType.RSI.value == "rsi"
    assert IndicatorType.MACD.value == "macd"

def test_signal_type_is_str():
    assert SignalType.BUY == "BUY"

def test_indicator_type_from_value():
    assert IndicatorType("rsi") == IndicatorType.RSI
    with pytest.raises(ValueError):
        IndicatorType("unknown")