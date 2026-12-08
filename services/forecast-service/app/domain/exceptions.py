class ForecastServiceError(Exception):
    pass


class InsufficientHistoryError(ForecastServiceError):
    def __init__(self, actual: int, required: int) -> None:
        super().__init__(f"Insufficient history: {actual} rows, at least {required} required")
        self.code = "INSUFFICIENT_HISTORY"
        self.actual = actual
        self.required = required


class InvalidOHLCVError(ForecastServiceError):
    pass


class MarketServiceError(ForecastServiceError):
    def __init__(self, method: str, detail: str) -> None:
        super().__init__(f"[market-service::{method}] {detail}")


class ForecastNotFoundError(ForecastServiceError):
    pass


class JobNotFoundError(ForecastServiceError):
    pass


class ModelNotFoundError(ForecastServiceError):
    pass


class AccessDeniedError(ForecastServiceError):
    pass


class ModelTrainingError(ForecastServiceError):
    pass
