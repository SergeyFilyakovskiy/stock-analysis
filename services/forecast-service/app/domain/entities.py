from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime
from uuid import UUID

from app.domain.value_objects import JobStatus, ModelStatus, ModelType


@dataclass
class ForecastJob:
    """Задание на прогнозирование / обучение"""

    id: UUID
    user_id: UUID
    ticker: str
    model_type: ModelType
    horizon_days: int
    status: JobStatus = JobStatus.PENDING
    error: str | None = None
    forecast_id: UUID | None = None
    created_at: datetime | None = None
    updated_at: datetime | None = None


@dataclass
class ForecastPoint:
    date: date
    price: float
    lower: float
    upper: float


@dataclass
class Forecast:
    id: UUID
    job_id: UUID
    ticker: str
    model_type: ModelType
    model_version: int
    base_price: float
    horizon_days: int
    created_at: datetime | None = None
    points: list[ForecastPoint] = field(default_factory=list)


@dataclass
class ForecastModel:
    """Метаданные обученной модели (файл — в volume model_artifacts)"""

    id: UUID
    ticker: str
    model_type: ModelType
    version: int
    status: ModelStatus
    params: dict
    artifact_path: str | None
    training_window_start: date | None = None
    training_window_end: date | None = None
    created_at: datetime | None = None


@dataclass
class ModelMetrics:
    model_id: UUID
    split: str               # validation / test
    horizon_day: int | None  # None => средняя по горизонту
    mae: float | None = None
    rmse: float | None = None
    mape: float | None = None
    direction_accuracy: float | None = None
