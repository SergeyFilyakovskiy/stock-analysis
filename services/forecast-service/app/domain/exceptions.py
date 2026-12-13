from __future__ import annotations


class ForecastServiceError(Exception):
    """Базовое исключение forecast-service"""


class InsufficientHistoryError(ForecastServiceError):
    code = "INSUFFICIENT_HISTORY"

    def __init__(self, have: int, need: int) -> None:
        self.have = have
        self.need = need
        super().__init__(f"Not enough history: {have} candles, need >= {need}")


class InvalidOHLCVError(ForecastServiceError):
    code = "INVALID_OHLCV"


class JobNotFoundError(ForecastServiceError):
    pass


class ForecastNotFoundError(ForecastServiceError):
    pass


class ModelNotFoundError(ForecastServiceError):
    pass


class AccessDeniedError(ForecastServiceError):
    pass


class MarketServiceError(ForecastServiceError):
    def __init__(self, method: str, detail: str) -> None:
        self.method = method
        super().__init__(f"market-service {method} failed: {detail}")


class ModelTrainingError(ForecastServiceError):
    pass
