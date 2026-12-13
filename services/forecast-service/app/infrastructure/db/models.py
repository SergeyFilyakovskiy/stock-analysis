from __future__ import annotations

import uuid
from datetime import date, datetime

from sqlalchemy import (
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    JSON,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    pass


class ForecastJobORM(Base):
    """Задание на прогнозирование/обучение"""

    __tablename__ = "forecast_jobs"
    __table_args__ = (
        UniqueConstraint("idempotency_key", name="uq_forecast_jobs_idempotency"),
        Index("ix_forecast_jobs_user_created", "user_id", "created_at"),
        Index("ix_forecast_jobs_ticker_status", "ticker", "status"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    user_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    ticker: Mapped[str] = mapped_column(String(12), nullable=False)
    model_type: Mapped[str] = mapped_column(String(16), nullable=False)
    horizon_days: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="pending")
    error: Mapped[str | None] = mapped_column(Text, nullable=True)
    forecast_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("forecasts.id"), nullable=True
    )
    # защита от повторных/одновременных запусков одного задания
    idempotency_key: Mapped[str] = mapped_column(String(128), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class ForecastModelORM(Base):
    """Версия обученной модели; файл артефакта — в volume model_artifacts"""

    __tablename__ = "forecast_models"
    __table_args__ = (
        UniqueConstraint("ticker", "model_type", "version", name="uq_model_version"),
        Index("ix_forecast_models_active", "ticker", "model_type", "status"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    ticker: Mapped[str] = mapped_column(String(12), nullable=False)
    model_type: Mapped[str] = mapped_column(String(16), nullable=False)
    version: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="training")
    params: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    artifact_path: Mapped[str | None] = mapped_column(String(512), nullable=True)
    training_window_start: Mapped[date | None] = mapped_column(nullable=True)
    training_window_end: Mapped[date | None] = mapped_column(nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    activated_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )


class BacktestRunORM(Base):
    """Параметры и периоды исторической проверки модели"""

    __tablename__ = "backtest_runs"
    __table_args__ = (
        Index("ix_backtest_runs_model", "model_id", "started_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    model_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("forecast_models.id"), nullable=False
    )
    ticker: Mapped[str] = mapped_column(String(12), nullable=False)
    start_date: Mapped[date | None] = mapped_column(nullable=True)
    end_date: Mapped[date | None] = mapped_column(nullable=True)
    n_origins: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    horizon_days: Mapped[int] = mapped_column(Integer, nullable=False)
    params: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    finished_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )


class ModelMetricsORM(Base):
    """Метрики качества по моделям, выборкам и горизонтам"""

    __tablename__ = "model_metrics"
    __table_args__ = (
        UniqueConstraint(
            "model_id", "split", "horizon_day", name="uq_metric_horizon"
        ),
        Index("ix_model_metrics_lookup", "model_id", "split"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    model_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("forecast_models.id", ondelete="CASCADE"),
        nullable=False,
    )
    backtest_run_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("backtest_runs.id"), nullable=True
    )
    split: Mapped[str] = mapped_column(String(16), nullable=False)  # validation/test
    horizon_day: Mapped[int | None] = mapped_column(Integer, nullable=True)  # None => средняя
    mae: Mapped[float | None] = mapped_column(Float, nullable=True)
    rmse: Mapped[float | None] = mapped_column(Float, nullable=True)
    mape: Mapped[float | None] = mapped_column(Float, nullable=True)
    direction_accuracy: Mapped[float | None] = mapped_column(Float, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


class ForecastORM(Base):
    """Общая информация о сформированном прогнозе"""

    __tablename__ = "forecasts"
    __table_args__ = (
        Index("ix_forecasts_ticker_created", "ticker", "created_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    job_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("forecast_jobs.id"), nullable=False
    )
    user_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    ticker: Mapped[str] = mapped_column(String(12), nullable=False)
    model_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("forecast_models.id"), nullable=True
    )
    model_type: Mapped[str] = mapped_column(String(16), nullable=False)
    model_version: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    base_price: Mapped[float] = mapped_column(Float, nullable=False)
    horizon_days: Mapped[int] = mapped_column(Integer, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    points: Mapped[list["ForecastPointORM"]] = relationship(
        back_populates="forecast", cascade="all, delete-orphan", lazy="selectin"
    )


class ForecastPointORM(Base):
    """Прогнозная точка: дата, цена, границы доверительного интервала"""

    __tablename__ = "forecast_points"
    __table_args__ = (
        UniqueConstraint("forecast_id", "step", name="uq_forecast_point_step"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    forecast_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("forecasts.id", ondelete="CASCADE"),
        nullable=False,
    )
    step: Mapped[int] = mapped_column(Integer, nullable=False)     # 1..horizon
    point_date: Mapped[date] = mapped_column(nullable=False)
    price: Mapped[float] = mapped_column(Float, nullable=False)
    lower: Mapped[float] = mapped_column(Float, nullable=False)
    upper: Mapped[float] = mapped_column(Float, nullable=False)

    forecast: Mapped[ForecastORM] = relationship(back_populates="points")
