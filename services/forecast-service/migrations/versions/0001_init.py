"""init forecast_db tables

Revision ID: 0001
Revises:
Create Date: 2026-12-09
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB, UUID


revision = "0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "forecast_user_roles",
        sa.Column("user_id", UUID(as_uuid=True), nullable=False),
        sa.Column("role", sa.String(20), server_default="analyst", nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.PrimaryKeyConstraint("user_id"),
    )
    op.create_table(
        "forecast_models",
        sa.Column("id", UUID(as_uuid=True), nullable=False),
        sa.Column("ticker", sa.String(10), nullable=False),
        sa.Column("model_type", sa.String(20), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("parameters", JSONB(), server_default="{}", nullable=False),
        sa.Column("training_start", sa.Date(), nullable=False),
        sa.Column("training_end", sa.Date(), nullable=False),
        sa.Column("file_path", sa.String(500), nullable=False),
        sa.Column("status", sa.String(20), server_default="TRAINED", nullable=False),
        sa.Column("validation_score", sa.Numeric(24, 8), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("ticker", "model_type", "version", name="uq_forecast_model_version"),
    )
    op.create_index("ix_forecast_models_ticker", "forecast_models", ["ticker"])
    op.create_index("ix_forecast_models_model_type", "forecast_models", ["model_type"])
    op.create_index("ix_forecast_models_status", "forecast_models", ["status"])
    op.create_table(
        "backtest_runs",
        sa.Column("id", UUID(as_uuid=True), nullable=False),
        sa.Column("model_id", UUID(as_uuid=True), sa.ForeignKey("forecast_models.id", ondelete="SET NULL"), nullable=True),
        sa.Column("user_id", UUID(as_uuid=True), nullable=False),
        sa.Column("ticker", sa.String(10), nullable=False),
        sa.Column("model_type", sa.String(20), nullable=False),
        sa.Column("horizon", sa.Integer(), nullable=False),
        sa.Column("origins", sa.Integer(), nullable=False),
        sa.Column("parameters", JSONB(), server_default="{}", nullable=False),
        sa.Column("period_start", sa.Date(), nullable=True),
        sa.Column("period_end", sa.Date(), nullable=True),
        sa.Column("status", sa.String(20), server_default="PENDING", nullable=False),
        sa.Column("error", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_backtest_runs_ticker", "backtest_runs", ["ticker"])
    op.create_index("ix_backtest_runs_user_id", "backtest_runs", ["user_id"])
    op.create_table(
        "forecast_jobs",
        sa.Column("id", UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", UUID(as_uuid=True), nullable=False),
        sa.Column("ticker", sa.String(10), nullable=False),
        sa.Column("model_type", sa.String(20), nullable=False),
        sa.Column("horizon", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(20), server_default="PENDING", nullable=False),
        sa.Column("idempotency_key", sa.String(100), nullable=False),
        sa.Column("celery_task_id", sa.String(100), nullable=True),
        sa.Column("error", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("user_id", "idempotency_key", name="uq_forecast_job_idempotency"),
    )
    op.create_index("ix_forecast_jobs_ticker", "forecast_jobs", ["ticker"])
    op.create_index("ix_forecast_jobs_user_id", "forecast_jobs", ["user_id"])
    op.create_index("ix_forecast_jobs_status", "forecast_jobs", ["status"])
    op.create_table(
        "forecasts",
        sa.Column("id", UUID(as_uuid=True), nullable=False),
        sa.Column("job_id", UUID(as_uuid=True), sa.ForeignKey("forecast_jobs.id", ondelete="CASCADE"), nullable=False),
        sa.Column("model_id", UUID(as_uuid=True), sa.ForeignKey("forecast_models.id", ondelete="SET NULL"), nullable=True),
        sa.Column("user_id", UUID(as_uuid=True), nullable=False),
        sa.Column("ticker", sa.String(10), nullable=False),
        sa.Column("model_type", sa.String(20), nullable=False),
        sa.Column("horizon", sa.Integer(), nullable=False),
        sa.Column("base_date", sa.Date(), nullable=False),
        sa.Column("base_price", sa.Numeric(20, 6), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("job_id"),
    )
    op.create_index("ix_forecasts_ticker", "forecasts", ["ticker"])
    op.create_index("ix_forecasts_user_id", "forecasts", ["user_id"])
    op.create_table(
        "forecast_points",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("forecast_id", UUID(as_uuid=True), sa.ForeignKey("forecasts.id", ondelete="CASCADE"), nullable=False),
        sa.Column("step", sa.Integer(), nullable=False),
        sa.Column("target_date", sa.Date(), nullable=False),
        sa.Column("price", sa.Numeric(20, 6), nullable=False),
        sa.Column("lower", sa.Numeric(20, 6), nullable=False),
        sa.Column("upper", sa.Numeric(20, 6), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("forecast_id", "step", name="uq_forecast_point_step"),
    )
    op.create_index("ix_forecast_points_forecast_id", "forecast_points", ["forecast_id"])
    op.create_table(
        "model_metrics",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("model_id", UUID(as_uuid=True), sa.ForeignKey("forecast_models.id", ondelete="CASCADE"), nullable=True),
        sa.Column("backtest_id", UUID(as_uuid=True), sa.ForeignKey("backtest_runs.id", ondelete="CASCADE"), nullable=True),
        sa.Column("split", sa.String(20), nullable=False),
        sa.Column("horizon", sa.Integer(), server_default="0", nullable=False),
        sa.Column("mae", sa.Numeric(24, 8), nullable=False),
        sa.Column("rmse", sa.Numeric(24, 8), nullable=False),
        sa.Column("mape", sa.Numeric(24, 8), nullable=False),
        sa.Column("direction_accuracy", sa.Numeric(10, 6), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_model_metrics_model_id", "model_metrics", ["model_id"])
    op.create_index("ix_model_metrics_backtest_id", "model_metrics", ["backtest_id"])


def downgrade() -> None:
    op.drop_table("model_metrics")
    op.drop_table("forecast_points")
    op.drop_table("forecasts")
    op.drop_table("forecast_jobs")
    op.drop_table("backtest_runs")
    op.drop_table("forecast_models")
    op.drop_table("forecast_user_roles")
