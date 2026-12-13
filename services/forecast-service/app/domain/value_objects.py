from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum


class ModelType(StrEnum):
    """Типы моделей прогнозирования"""

    NAIVE = "naive"
    ARIMA = "arima"
    GBM = "gbm"          # HistGradientBoostingRegressor
    AUTO = "auto"        # автоматический выбор по валидации

    @classmethod
    def concrete(cls) -> set["ModelType"]:
        """Типы, которые реально обучаются (без auto)"""
        return {cls.NAIVE, cls.ARIMA, cls.GBM}


class JobStatus(StrEnum):
    """Машина состояний задания forecast_jobs"""

    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"

    # разрешённые переходы
    _TRANSITIONS = {
        PENDING: {RUNNING, FAILED},
        RUNNING: {COMPLETED, FAILED},
        COMPLETED: set(),
        FAILED: {PENDING},  # безопасный повторный запуск
    }

    def can_transition_to(self, target: "JobStatus") -> bool:
        return target in self._TRANSITIONS[self]


@dataclass(frozen=True)
class Horizon:
    """Горизонт прогнозирования в торговых днях"""

    MIN_DAYS = 1
    MAX_DAYS = 20

    value: int

    def __post_init__(self):
        if not isinstance(self.value, int) or isinstance(self.value, bool):
            raise ValueError("Horizon must be an integer")
        if not self.MIN_DAYS <= self.value <= self.MAX_DAYS:
            raise ValueError(
                f"Horizon must be between {self.MIN_DAYS} and {self.MAX_DAYS}"
            )

    def __int__(self) -> int:
        return self.value


@dataclass(frozen=True)
class Ticker:
    """Символ инструмента (денежный эквивалент для forecast_db)"""

    value: str

    def __post_init__(self):
        if not isinstance(self.value, str):
            raise TypeError("Ticker must be a string")
        normalized = self.value.strip().upper()
        if not normalized or len(normalized) > 12:
            raise ValueError(f"Invalid ticker: {self.value!r}")
        object.__setattr__(self, "value", normalized)

    def __str__(self) -> str:
        return self.value


class ModelStatus(StrEnum):
    TRAINING = "training"
    ACTIVE = "active"
    ARCHIVED = "archived"
    FAILED = "failed"
