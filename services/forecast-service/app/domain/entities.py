from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from enum import StrEnum
from uuid import UUID


class ModelType(StrEnum):
    NAIVE = "naive"
    ARIMA = "arima"
    HGB = "hgb"


class JobStatus(StrEnum):
    PENDING = "PENDING"
    RUNNING = "RUNNING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"


class ModelStatus(StrEnum):
    TRAINED = "TRAINED"
    ACTIVE = "ACTIVE"
    ARCHIVED = "ARCHIVED"


@dataclass(frozen=True)
class OHLCVBar:
    timestamp: date
    open: Decimal
    high: Decimal
    low: Decimal
    close: Decimal
    volume: int


@dataclass(frozen=True)
class ForecastPoint:
    step: int
    target_date: date
    price: Decimal
    lower: Decimal
    upper: Decimal


@dataclass(frozen=True)
class ForecastResult:
    forecast_id: UUID
    job_id: UUID
    ticker: str
    model_type: str
    horizon: int
    base_price: Decimal
    points: list[ForecastPoint]
    created_at: datetime


@dataclass(frozen=True)
class CurrentUser:
    user_id: UUID
    role: str
