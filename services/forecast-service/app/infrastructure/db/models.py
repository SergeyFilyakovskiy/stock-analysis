from __future__ import annotations

import uuid
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    BigInteger,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    JSON,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    Uuid,
    func,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    pass


class ForecastUserRoleModel(Base):
    """Локальное переопределение роли (DEC-01=B: auth-service не изменяется)"""

    __tablename__ = "forecast_user_roles"

    user_id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True)
    role: Mapped[str] = mapped_column(String(20), nullable=False, default="analyst")
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class ForecastModelModel(Base):
    """Версия обученной модели; файл артефакта — в томе forecast_models"""

    __tablename__ = "forecast_models"
    __table_args__ = (
        UniqueConstraint("ticker", "model_type", "version", name="uq_forecast_model_version"),
        Index("ix_forecast_models_ticker", "ticker"),
        Index("ix_forecast_models_model_type", "model_type"),
        Index("ix_forecast_models_status", "status"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    ticker: Mapped[str] = mapped_column(String(10), nullable=False)
    model_type: Mapped[str] = mapped_column(String(20), nullable=False)
    version: Mapped[int] = mapped_column(Integer, nullable=False)
    parameters: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    training_start: Mapped[date] = mapped_column(Date, nullable=False)
    training_end: Mapped[date] = mapped_column(Date, nullable=False)
    file_path: Mapped[str] = mapped_column(String(500), nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="TRAINED")
    validation_score: Mapped[Decimal | None] = mapped_column(Numeric(24, 8), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    metrics: Mapped[list["ModelMetricModel"]] = relationship(lazy="selectin")


class BacktestRunModel(Base):
    """Параметры и периоды исторической проверки модели"""

    __tablename__ = "backtest_runs"
    __table_args__ = (
        Index("ix_backtest_runs_ticker", "ticker"),
        Index("ix_backtest_runs_user_id", "user_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    model_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("forecast_models.id", ondelete="SET NULL"), nullable=True
    )
    user_id: Mapped[uuid.UUID] = mapped_column(Uuid, nullable=False)
    ticker: Mapped[str] = mapped_column(String(10), nullable=False)
    model_type: Mapped[str] = mapped_column(String(20), nullable=False)
    horizon: Mapped[int] = mapped_column(Integer, nullable=False)
    origins: Mapped[int] = mapped_column(Integer, nullable=False)
    parameters: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    period_start: Mapped[date | None] = mapped_column(Date, nullable=True)
    period_end: Mapped[date | None] = mapped_column(Date, nullable=True)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="PENDING")
    error: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class ForecastJobModel(Base):
    """Задание на прогнозирование"""

    __tablename__ = "forecast_jobs"
    __table_args__ = (
        UniqueConstraint("user_id", "idempotency_key", name="uq_forecast_job_idempotency"),
        Index("ix_forecast_jobs_ticker", "ticker"),
        Index("ix_forecast_jobs_user_id", "user_id"),
        Index("ix_forecast_jobs_status", "status"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(Uuid, nullable=False)
    ticker: Mapped[str] = mapped_column(String(10), nullable=False)
    model_type: Mapped[str] = mapped_column(String(20), nullable=False)
    horizon: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="PENDING")
    idempotency_key: Mapped[str] = mapped_column(String(100), nullable=False)
    celery_task_id: Mapped[str | None] = mapped_column(String(100), nullable=True)
    error: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class ForecastResultModel(Base):
    """Общая информация о сформированном прогнозе"""

    __tablename__ = "forecasts"
    __table_args__ = (
        UniqueConstraint("job_id"),
        Index("ix_forecasts_ticker", "ticker"),
        Index("ix_forecasts_user_id", "user_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    job_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("forecast_jobs.id", ondelete="CASCADE"), nullable=False
    )
    model_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("forecast_models.id", ondelete="SET NULL"), nullable=True
    )
    user_id: Mapped[uuid.UUID] = mapped_column(Uuid, nullable=False)
    ticker: Mapped[str] = mapped_column(String(10), nullable=False)
    model_type: Mapped[str] = mapped_column(String(20), nullable=False)
    horizon: Mapped[int] = mapped_column(Integer, nullable=False)
    base_date: Mapped[date] = mapped_column(Date, nullable=False)
    base_price: Mapped[Decimal] = mapped_column(Numeric(20, 6), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    job: Mapped[ForecastJobModel] = relationship(lazy="joined")
    points: Mapped[list["ForecastPointModel"]] = relationship(
        back_populates="forecast", cascade="all, delete-orphan", lazy="selectin"
    )


class ForecastPointModel(Base):
    """Прогнозная точка: дата, цена и границы доверительного интервала"""

    __tablename__ = "forecast_points"
    __table_args__ = (
        UniqueConstraint("forecast_id", "step", name="uq_forecast_point_step"),
        Index("ix_forecast_points_forecast_id", "forecast_id"),
    )

    id: Mapped[int] = mapped_column(
        BigInteger().with_variant(Integer, "sqlite"), primary_key=True, autoincrement=True
    )
    forecast_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("forecasts.id", ondelete="CASCADE"), nullable=False
    )
    step: Mapped[int] = mapped_column(Integer, nullable=False)
    target_date: Mapped[date] = mapped_column(Date, nullable=False)
    price: Mapped[Decimal] = mapped_column(Numeric(20, 6), nullable=False)
    lower: Mapped[Decimal] = mapped_column(Numeric(20, 6), nullable=False)
    upper: Mapped[Decimal] = mapped_column(Numeric(20, 6), nullable=False)

    forecast: Mapped[ForecastResultModel] = relationship(back_populates="points")


class ModelMetricModel(Base):
    """Метрики качества по моделям, выборкам и горизонтам (horizon=0 — среднее)"""

    __tablename__ = "model_metrics"
    __table_args__ = (
        Index("ix_model_metrics_model_id", "model_id"),
        Index("ix_model_metrics_backtest_id", "backtest_id"),
    )

    id: Mapped[int] = mapped_column(
        BigInteger().with_variant(Integer, "sqlite"), primary_key=True, autoincrement=True
    )
    model_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("forecast_models.id", ondelete="CASCADE"), nullable=True
    )
    backtest_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("backtest_runs.id", ondelete="CASCADE"), nullable=True
    )
    split: Mapped[str] = mapped_column(String(20), nullable=False)
    horizon: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    mae: Mapped[Decimal] = mapped_column(Numeric(24, 8), nullable=False)
    rmse: Mapped[Decimal] = mapped_column(Numeric(24, 8), nullable=False)
    mape: Mapped[Decimal] = mapped_column(Numeric(24, 8), nullable=False)
    direction_accuracy: Mapped[Decimal] = mapped_column(Numeric(10, 6), nullable=False)
