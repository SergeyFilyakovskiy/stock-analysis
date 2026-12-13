from datetime import date, datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


ModelName = Literal["naive", "arima", "hgb"]


class CreateForecastJobSchema(BaseModel):
    ticker: str = Field(min_length=1, max_length=10, pattern=r"^[A-Za-z0-9.-]+$")
    model_type: Literal["auto", "naive", "arima", "hgb"] = "auto"
    horizon: int = Field(default=10, ge=1, le=20)


class ForecastJobSchema(BaseModel):
    id: UUID
    ticker: str
    model_type: str
    horizon: int
    status: str
    forecast_id: UUID | None = None
    error: str | None = None
    created_at: datetime
    started_at: datetime | None = None
    completed_at: datetime | None = None

    model_config = ConfigDict(from_attributes=True)


class ForecastJobListSchema(BaseModel):
    items: list[ForecastJobSchema]
    total: int
    limit: int
    offset: int


class ForecastPointSchema(BaseModel):
    step: int
    target_date: date
    price: float
    lower: float
    upper: float

    model_config = ConfigDict(from_attributes=True)


class ForecastResultSchema(BaseModel):
    id: UUID
    job_id: UUID
    ticker: str
    model_type: str
    horizon: int
    base_date: date
    base_price: float
    final_price: float
    absolute_change: float
    percent_change: float
    points: list[ForecastPointSchema]
    created_at: datetime


class ForecastHistoryItemSchema(BaseModel):
    id: UUID
    job_id: UUID
    ticker: str
    model_type: str
    horizon: int
    base_date: date
    base_price: float
    final_price: float
    percent_change: float
    created_at: datetime


class ForecastHistorySchema(BaseModel):
    items: list[ForecastHistoryItemSchema]
    total: int
    limit: int
    offset: int


class TrainModelSchema(BaseModel):
    ticker: str = Field(min_length=1, max_length=10, pattern=r"^[A-Za-z0-9.-]+$")
    model_type: Literal["auto", "naive", "arima", "hgb"] = "auto"


class TaskAcceptedSchema(BaseModel):
    task_id: str
    status: str = "PENDING"


class ModelMetricSchema(BaseModel):
    split: str
    horizon: int
    mae: float
    rmse: float
    mape: float
    direction_accuracy: float

    model_config = ConfigDict(from_attributes=True)


class ForecastModelSchema(BaseModel):
    id: UUID
    ticker: str
    model_type: str
    version: int
    parameters: dict
    training_start: date
    training_end: date
    status: str
    validation_score: float | None = None
    created_at: datetime
    metrics: list[ModelMetricSchema] = []

    model_config = ConfigDict(from_attributes=True)


class ForecastModelListSchema(BaseModel):
    items: list[ForecastModelSchema]
    total: int
    limit: int
    offset: int


class CreateBacktestSchema(BaseModel):
    ticker: str = Field(min_length=1, max_length=10, pattern=r"^[A-Za-z0-9.-]+$")
    model_type: ModelName
    horizon: int = Field(default=10, ge=1, le=20)
    origins: int = Field(default=3, ge=2, le=10)


class BacktestSchema(BaseModel):
    id: UUID
    ticker: str
    model_type: str
    horizon: int
    origins: int
    status: str
    error: str | None = None
    period_start: date | None = None
    period_end: date | None = None
    created_at: datetime
    completed_at: datetime | None = None
    metrics: list[ModelMetricSchema] = []


class BacktestAcceptedSchema(BaseModel):
    id: UUID
    task_id: str
    status: str


class RoleUpdateSchema(BaseModel):
    role: Literal["user", "analyst", "admin"]


class RoleSchema(BaseModel):
    user_id: UUID
    role: str
