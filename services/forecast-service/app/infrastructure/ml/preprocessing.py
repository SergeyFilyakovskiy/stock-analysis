"""
Подготовка OHLCV-данных и построение признаков для прогнозирования.

Принципы:
- сортировка по времени, удаление дубликатов;
- проверка корректности цен/объёмов и достаточности истории;
- хронологическое разделение train/validation/test (без перемешивания);
- признаки для даты t считаются только по данным <= t (no lookahead).
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import date

import numpy as np
import pandas as pd

from app.domain.exceptions import InsufficientHistoryError, InvalidCandleDataError


# ── Валидация и нормализация ────────────────────────────────────────────────

def candles_to_frame(candles) -> pd.DataFrame:
    """Список OHLCVCandle -> DataFrame с индексом по дате (уникальные строки, сортировка)."""
    if not candles:
        raise InvalidCandleDataError("empty candle list")

    rows = []
    for c in candles:
        d = c.timestamp.date() if isinstance(c.timestamp, object) and hasattr(c.timestamp, "date") else c.timestamp
        rows.append(
            {
                "date": d,
                "open": float(c.open),
                "high": float(c.high),
                "low": float(c.low),
                "close": float(c.close),
                "volume": float(c.volume),
            }
        )
    df = pd.DataFrame(rows)
    df["date"] = pd.to_datetime(df["date"])
    df = df.drop_duplicates(subset="date", keep="last").sort_values("date")
    df = df.reset_index(drop=True)
    return df


def validate_ohlcv(df: pd.DataFrame, min_history: int) -> pd.DataFrame:
    """Проверяет корректность и достаточность истории; возвращает очищенный DataFrame."""
    if df.empty:
        raise InvalidCandleDataError("no data")

    # цены положительны и конечны
    price_cols = ["open", "high", "low", "close"]
    if not np.isfinite(df[price_cols].to_numpy()).all():
        raise InvalidCandleDataError("non-finite prices")
    if (df[price_cols] <= 0).any().any():
        raise InvalidCandleDataError("non-positive prices")
    if (df["volume"] < 0).any() or not np.isfinite(df["volume"]).all():
        raise InvalidCandleDataError("invalid volume")

    # high >= low, high >= open/close, low <= open/close
    bad_hl = df["high"] < df["low"]
    bad_h = (df["high"] < df[["open", "close"]].max(axis=1)) | (
        df["low"] > df[["open", "close"]].min(axis=1)
    )
    if bad_hl.any() or bad_h.any():
        # такие строки удаляем — одиночные выбросы не должны ломать весь ряд
        df = df[~(bad_hl | bad_h)].reset_index(drop=True)

    if len(df) < min_history:
        raise InsufficientHistoryError(str(df["date"].iloc[0].date()), len(df), min_history)

    return df


# ── Хронологическое разбиение ────────────────────────────────────────────────

@dataclass(frozen=True)
class ChronoSplit:
    train: pd.DataFrame
    validation: pd.DataFrame
    test: pd.DataFrame


def chronological_split(
    df: pd.DataFrame,
    horizon_days: int,
    val_frac: float = 0.15,
    test_frac: float = 0.15,
) -> ChronoSplit:
    """
    Разрез строго по времени. Тест идёт последним, затем валидация; между частями
    оставляется зазор horizon_days, чтобы цели не пересекали границы выборок.
    """
    n = len(df)
    n_test = max(horizon_days, int(n * test_frac))
    n_val = max(horizon_days, int(n * val_frac))
    if n - n_test - n_val - 2 * horizon_days < 60:
        raise InsufficientHistoryError("split", n, 60 + 2 * horizon_days + n_val + n_test)

    test = df.iloc[n - n_test:]
    val = df.iloc[n - n_test - horizon_days - n_val: n - n_test - horizon_days]
    train = df.iloc[: n - n_test - n_val - 2 * horizon_days]
    return ChronoSplit(train=train.reset_index(drop=True),
                       validation=val.reset_index(drop=True),
                       test=test.reset_index(drop=True))


# ── Признаки (только прошлая информация) ─────────────────────────────────────

def _rsi(close: pd.Series, period: int = 14) -> pd.Series:
    delta = close.diff()
    gain = delta.clip(lower=0).ewm(alpha=1 / period, adjust=False).mean()
    loss = (-delta.clip(upper=0)).ewm(alpha=1 / period, adjust=False).mean()
    rs = gain / loss.replace(0, np.nan)
    return 100 - 100 / (1 + rs)


def _macd(close: pd.Series) -> tuple[pd.Series, pd.Series]:
    ema12 = close.ewm(span=12, adjust=False).mean()
    ema26 = close.ewm(span=26, adjust=False).mean()
    macd_line = ema12 - ema26
    signal = macd_line.ewm(span=9, adjust=False).mean()
    return macd_line, signal


def build_features(df: pd.DataFrame) -> pd.DataFrame:
    """
    Матрица признаков по дневным OHLCV. Каждая строка относится к дате t и
    использует только наблюдения <= t (rolling/ewm смотрят назад).
    """
    out = pd.DataFrame(index=df.index)
    close = df["close"]
    volume = df["volume"]
    log_close = np.log(close)

    # доходности за несколько периодов
    for k in (1, 2, 3, 5, 10):
        out[f"ret_{k}"] = log_close.diff(k)

    # лаги цены и доходности
    out["log_close"] = log_close
    for lag in (1, 2, 3, 5):
        out[f"lag_ret_{lag}"] = log_close.diff().shift(lag)

    # отношение цены к скользящим средним
    sma20 = close.rolling(20).mean()
    ema50 = close.ewm(span=50, adjust=False).mean()
    out["close_sma20"] = close / sma20
    out["close_ema50"] = close / ema50

    # RSI, MACD
    out["rsi14"] = _rsi(close, 14) / 100.0
    macd_line, signal = _macd(close)
    out["macd"] = macd_line / close
    out["macd_signal"] = signal / close

    # ширина полос Боллинджера
    std20 = close.rolling(20).std()
    out["bb_width"] = (4 * std20) / sma20

    # волатильность в нескольких окнах
    ret1 = log_close.diff()
    for w in (5, 10, 20):
        out[f"vol_{w}"] = ret1.rolling(w).std()

    # объём: изменение и относительный объём
    out["vol_chg_1"] = np.log((volume + 1) / (volume.shift(1) + 1))
    vol_sma20 = volume.rolling(20).mean()
    out["rel_volume"] = volume / vol_sma20

    # календарные признаки
    out["dayofweek"] = df["date"].dt.dayofweek
    out["month"] = df["date"].dt.month

    return out


def make_targets(features: pd.DataFrame, close: pd.Series, horizon: int) -> pd.Series:
    """Цель для горизонта h: лог-доходность от t до t+h (NaN в конце ряда)."""
    return np.log(close).shift(-horizon) - np.log(close)


def build_dataset(
    df: pd.DataFrame, horizons: list[int]
) -> tuple[pd.DataFrame, dict[int, pd.Series], pd.Series, list[date]]:
    """
    Возвращает (X, y_by_horizon, last_close, dates).
    Строки с NaN в признаках отбрасываются (начало ряда после rolling-окон).
    """
    X = build_features(df)
    y = {h: make_targets(X, df["close"], h) for h in horizons}
    mask = X.notna().all(axis=1)
    X = X[mask]
    y = {h: y[h][mask] for h in horizons}
    dates = df.loc[X.index, "date"].dt.date.tolist()
    last_close = df["close"].iloc[-1]
    return X, y, last_close, dates


def next_trading_dates(last: date, n: int) -> list[date]:
    """Приближение будущих торговых дней: пропуск суббот/воскресений."""
    result: list[date] = []
    d = last
    while len(result) < n:
        d = date.fromordinal(d.toordinal() + 1)
        if d.weekday() < 5:
            result.append(d)
    return result
