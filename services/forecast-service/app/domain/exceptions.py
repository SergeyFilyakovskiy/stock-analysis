from __future__ import annotations


class ForecastDomainError(Exception):
    """Базовое исключение домена forecast-service"""


class InsufficientHistoryError(ForecastDomainError):
    def __init__(self, ticker: str, have: int, need: int) -> None:
        self.ticker = ticker
        super().__init__(
            f"Not enough history for {ticker}: {have} candles, need >= {need}"
        )


class InvalidCandleDataError(ForecastDomainError):
    def __init__(self, reason: str) -> None:
        super().__init__(f"OHLCV validation failed: {reason}")


class JobNotFoundError(ForecastDomainError):
    def __init__(self, job_id) -> None:
        super().__init__(f"Forecast job not found: {job_id}")


class ForecastNotFoundError(ForecastDomainError):
    def __init__(self, forecast_id) -> None:
        super().__init__(f"Forecast not found: {forecast_id}")


class ModelNotFoundError(ForecastDomainError):
    def __init__(self, ticker: str, model_type: str) -> None:
        super().__init__(f"No active model for {ticker} ({model_type})")


class InvalidJobTransitionError(ForecastDomainError):
    def __init__(self, current: str, target: str) -> None:
        super().__init__(f"Illegal job status transition: {current} -> {target}")


class MarketServiceError(ForecastDomainError):
    def __init__(self, method: str, detail: str) -> None:
        super().__init__(f"market-service {method} failed: {detail}")


class ModelTrainingError(ForecastDomainError):
    def __init__(self, model_type: str, detail: str) -> None:
        super().__init__(f"Training of {model_type} failed: {detail}")
