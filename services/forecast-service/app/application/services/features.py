from collections.abc import Sequence

import numpy as np
import pandas as pd

from app.domain.entities import OHLCVBar


def build_features(bars: Sequence[OHLCVBar]) -> pd.DataFrame:
    frame = pd.DataFrame(
        {
            "close": [float(bar.close) for bar in bars],
            "volume": [float(bar.volume) for bar in bars],
        },
        index=pd.Index([bar.timestamp for bar in bars], name="date"),
    )
    close = frame["close"]
    returns = close.pct_change()
    log_close = np.log(close)

    for period in (1, 2, 3, 5, 10):
        frame[f"return_{period}"] = close.pct_change(period)
    for lag in (1, 2, 3, 5, 10):
        frame[f"close_lag_{lag}"] = log_close.shift(lag)
        frame[f"return_lag_{lag}"] = returns.shift(lag)
    for period in (5, 10, 20, 50):
        sma = close.rolling(period).mean()
        ema = close.ewm(span=period, adjust=False).mean()
        frame[f"close_sma_{period}"] = close / sma - 1
        frame[f"close_ema_{period}"] = close / ema - 1
        frame[f"volatility_{period}"] = returns.rolling(period).std()

    delta = close.diff()
    gain = delta.clip(lower=0).rolling(14).mean()
    loss = -delta.clip(upper=0).rolling(14).mean()
    relative_strength = gain / loss.replace(0, np.nan)
    frame["rsi"] = (100 - 100 / (1 + relative_strength)) / 100

    ema_12 = close.ewm(span=12, adjust=False).mean()
    ema_26 = close.ewm(span=26, adjust=False).mean()
    macd = ema_12 - ema_26
    frame["macd"] = macd / close
    frame["macd_signal"] = macd.ewm(span=9, adjust=False).mean() / close

    middle = close.rolling(20).mean()
    deviation = close.rolling(20).std()
    frame["bollinger_width"] = (4 * deviation) / middle
    frame["volume_change"] = frame["volume"].pct_change()
    frame["relative_volume"] = frame["volume"] / frame["volume"].rolling(20).mean() - 1
    return frame.replace([np.inf, -np.inf], np.nan)


def build_target(bars: Sequence[OHLCVBar], horizon: int) -> pd.Series:
    close = pd.Series(
        [float(bar.close) for bar in bars],
        index=pd.Index([bar.timestamp for bar in bars], name="date"),
    )
    return np.log(close.shift(-horizon) / close).rename("target")


def training_frame(bars: Sequence[OHLCVBar], horizon: int) -> pd.DataFrame:
    return build_features(bars).join(build_target(bars, horizon)).dropna()
