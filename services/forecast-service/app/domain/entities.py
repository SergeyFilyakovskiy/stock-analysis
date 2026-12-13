from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from enum import StrEnum
from uuid import UUID


class JobStatus(StrEnum):
    """Статусы задания forecast_jobs / backtest_runs"""

    PENDING = "PENDING"
    RUNNING = "RUNNING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"


class ModelStatus(StrEnum):
    """Статусы версии модели forecast_models"""

    TRAINED = "TRAINED"
    ACTIVE = "ACTIVE"
    ARCHIVED = "ARCHIVED"


@dataclass(frozen=True)
class OHLCVBar:
    """Дневная свеча, полученная через gRPC market-service"""

    timestamp: date
    open: Decimal
    high: Decimal
    low: Decimal
    close: Decimal
    volume: int


@dataclass(frozen=True)
class ForecastPoint:
    """Прогнозная точка: шаг 1..horizon, дата и цена с доверительным интервалом"""

    step: int
    target_date: date
    price: Decimal
    lower: Decimal
    upper: Decimal


@dataclass(frozen=True)
class CurrentUser:
    """Пользователь из JWT (роль может быть переопределена в forecast_user_roles)"""

    user_id: UUID
    role: str
