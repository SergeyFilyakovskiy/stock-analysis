from datetime import date
from decimal import Decimal

import numpy as np

from app.application.services.features import build_features
from app.application.services.preprocessing import future_trading_days
from app.core.config import settings
from app.domain.entities import ForecastPoint, OHLCVBar


def predict_points(artifact: dict, bars: list[OHLCVBar], horizon: int) -> list[ForecastPoint]:
    kind = artifact["kind"]
    base_price = float(bars[-1].close)
    if kind == "naive":
        prices = np.repeat(base_price, horizon)
        lower = np.array([base_price * np.exp(value) for value in artifact["lower"][:horizon]])
        upper = np.array([base_price * np.exp(value) for value in artifact["upper"][:horizon]])
    elif kind == "arima":
        forecast = artifact["model"].get_forecast(steps=horizon)
        prices = np.exp(np.asarray(forecast.predicted_mean, dtype=float))
        confidence = np.exp(np.asarray(forecast.conf_int(alpha=1.0 - settings.FORECAST_CONFIDENCE_LEVEL), dtype=float))
        lower, upper = confidence[:, 0], confidence[:, 1]
    elif kind == "hgb":
        features = build_features(bars).iloc[-1]
        log_returns = np.array([
            float(artifact["models"][step].predict(features.to_frame().T.fillna(0))[0])
            for step in range(1, horizon + 1)
        ])
        prices = base_price * np.exp(log_returns)
        lower = base_price * np.exp(log_returns + np.array(artifact["lower"][:horizon]))
        upper = base_price * np.exp(log_returns + np.array(artifact["upper"][:horizon]))
    else:
        raise ValueError(f"Unknown model kind: {kind}")

    dates = future_trading_days(bars[-1].timestamp, horizon)
    return [
        ForecastPoint(
            step=step,
            target_date=target_date,
            price=Decimal(str(round(float(prices[index]), 6))),
            lower=Decimal(str(round(min(float(lower[index]), float(prices[index])), 6))),
            upper=Decimal(str(round(max(float(upper[index]), float(prices[index])), 6))),
        )
        for index, (step, target_date) in enumerate(zip(range(1, horizon + 1), dates, strict=True))
    ]
