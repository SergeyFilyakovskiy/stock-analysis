import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Optional
from uuid import UUID

from sqlalchemy import BigInteger, Date, DateTime, ForeignKey, Integer, Numeric, String, Text, UniqueConstraint, func
from sqlalchemy.dialects.postgresql import JSONB, UUID as PGUUID
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    pass


class ForecastUserRoleModel(Base):
    __tablename__ = "forecast_user_roles"

    user_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True)
    role: Mapped[str] = mapped_column(String(20), nullable=False, default="analyst")
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())


class ForecastModelModel(Base):
    __tablename__ = "forecast_models"
    __table_args__ = (UniqueConstraint("ticker", "model_type", "version", name="uq_forecast_model_version"),)

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    ticker: Mapped[str] = mapped_column(String(10), nullable=False, index=True)
    model_type: Mapped[str] = mapped_column(String(20), nullable=False, index=True)
    version: Mapped[int] = mapped_column(Integer, nullable=False)
    parameters: Mapped[dict] = mapped_column(JSONB, default=dict, nullable=False)
    training_start: Mapped[date] = mapped_column(Date, nullable=False)
    training_end: Mapped[date] = mapped_column(Date, nullable=False)
    file_path: Mapped[str] = mapped_column(String(500), nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="TRAINED", index=True)
    validation_score: Mapped[Optional[Decimal]] = mapped_column(Numeric(24, 8), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    metrics: Mapped[list["ModelMetricModel"]] = relationship(lazy="noload")


class BacktestRunModel(Base):
    __tablename__ = "backtest_runs"

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    model_id: Mapped[Optional[UUID]] = mapped_column(PGUUID(as_uuid=True), ForeignKey("forecast_models.id", ondelete="SET NULL"), nullable=True)
    user_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), nullable=False, index=True)
    ticker: Mapped[str] = mapped_column(String(10), nullable=False, index=True)
    model_type: Mapped[str] = mapped_column(String(20), nullable=False)
    horizon: Mapped[int] = mapped_column(Integer, nullable=False)
    origins: Mapped[int] = mapped_column(Integer, nullable=False)
    parameters: Mapped[dict] = mapped_column(JSONB, default=dict, nullable=False)
    period_start: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    period_end: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="PENDING")
    error: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)


class ModelMetricModel(Base):
    __tablename__ = "model_metrics"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    model_id: Mapped[Optional[UUID]] = mapped_column(PGUUID(as_uuid=True), ForeignKey("forecast_models.id", ondelete="CASCADE"), nullable=True, index=True)
    backtest_id: Mapped[Optional[UUID]] = mapped_column(PGUUID(as_uuid=True), ForeignKey("backtest_runs.id", ondelete="CASCADE"), nullable=True, index=True)
    split: Mapped[str] = mapped_column(String(20), nullable=False)
    horizon: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    mae: Mapped[Decimal] = mapped_column(Numeric(24, 8), nullable=False)
    rmse: Mapped[Decimal] = mapped_column(Numeric(24, 8), nullable=False)
    mape: Mapped[Decimal] = mapped_column(Numeric(24, 8), nullable=False)
    direction_accuracy: Mapped[Decimal] = mapped_column(Numeric(10, 6), nullable=False)


class ForecastJobModel(Base):
    __tablename__ = "forecast_jobs"
    __table_args__ = (UniqueConstraint("user_id", "idempotency_key", name="uq_forecast_job_idempotency"),)

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), nullable=False, index=True)
    ticker: Mapped[str] = mapped_column(String(10), nullable=False, index=True)
    model_type: Mapped[str] = mapped_column(String(20), nullable=False)
    horizon: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="PENDING", index=True)
    idempotency_key: Mapped[str] = mapped_column(String(100), nullable=False)
    celery_task_id: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    error: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    started_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    forecast: Mapped[Optional["ForecastResultModel"]] = relationship(back_populates="job", lazy="noload")


class ForecastResultModel(Base):
    __tablename__ = "forecasts"

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    job_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), ForeignKey("forecast_jobs.id", ondelete="CASCADE"), unique=True, nullable=False)
    model_id: Mapped[Optional[UUID]] = mapped_column(PGUUID(as_uuid=True), ForeignKey("forecast_models.id", ondelete="SET NULL"), nullable=True)
    user_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), nullable=False, index=True)
    ticker: Mapped[str] = mapped_column(String(10), nullable=False, index=True)
    model_type: Mapped[str] = mapped_column(String(20), nullable=False)
    horizon: Mapped[int] = mapped_column(Integer, nullable=False)
    base_date: Mapped[date] = mapped_column(Date, nullable=False)
    base_price: Mapped[Decimal] = mapped_column(Numeric(20, 6), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    job: Mapped[ForecastJobModel] = relationship(back_populates="forecast", lazy="noload")
    points: Mapped[list["ForecastPointModel"]] = relationship(back_populates="forecast", cascade="all, delete-orphan", lazy="noload")


class ForecastPointModel(Base):
    __tablename__ = "forecast_points"
    __table_args__ = (UniqueConstraint("forecast_id", "step", name="uq_forecast_point_step"),)

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    forecast_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), ForeignKey("forecasts.id", ondelete="CASCADE"), nullable=False, index=True)
    step: Mapped[int] = mapped_column(Integer, nullable=False)
    target_date: Mapped[date] = mapped_column(Date, nullable=False)
    price: Mapped[Decimal] = mapped_column(Numeric(20, 6), nullable=False)
    lower: Mapped[Decimal] = mapped_column(Numeric(20, 6), nullable=False)
    upper: Mapped[Decimal] = mapped_column(Numeric(20, 6), nullable=False)

    forecast: Mapped[ForecastResultModel] = relationship(back_populates="points", lazy="noload")
