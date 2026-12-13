from datetime import datetime, timezone
from uuid import UUID

from sqlalchemy import asc, desc, func, select, text, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.domain.entities import JobStatus, ModelStatus
from app.infrastructure.db.models import (
    BacktestRunModel,
    ForecastJobModel,
    ForecastModelModel,
    ForecastPointModel,
    ForecastResultModel,
    ModelMetricModel,
)


class ForecastRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_job(self, job_id: UUID | str) -> ForecastJobModel | None:
        return await self.session.get(ForecastJobModel, UUID(str(job_id)))

    async def create_job(self, job: ForecastJobModel) -> ForecastJobModel:
        self.session.add(job)
        await self.session.flush()
        return job

    async def find_job_by_key(self, user_id: UUID, key: str) -> ForecastJobModel | None:
        result = await self.session.execute(
            select(ForecastJobModel).where(
                ForecastJobModel.user_id == user_id,
                ForecastJobModel.idempotency_key == key,
            )
        )
        return result.scalar_one_or_none()

    async def claim_job(self, job_id: UUID) -> bool:
        """Атомарный перевод PENDING/FAILED → RUNNING: защита от параллельной обработки."""
        result = await self.session.execute(
            update(ForecastJobModel)
            .where(
                ForecastJobModel.id == job_id,
                ForecastJobModel.status.in_([JobStatus.PENDING, JobStatus.FAILED]),
            )
            .values(status=JobStatus.RUNNING, started_at=datetime.now(timezone.utc), error=None)
        )
        return result.rowcount > 0

    async def acquire_training_lock(self, ticker: str) -> None:
        """Сессионная advisory-блокировка PostgreSQL: одно обучение на тикер."""
        await self.session.execute(
            text("SELECT pg_advisory_lock(hashtext(:key))"),
            {"key": f"forecast-train:{ticker}"},
        )

    async def release_training_lock(self, ticker: str) -> None:
        await self.session.execute(
            text("SELECT pg_advisory_unlock(hashtext(:key))"),
            {"key": f"forecast-train:{ticker}"},
        )

    async def list_jobs(self, limit: int, offset: int) -> tuple[list[ForecastJobModel], int]:
        total = await self.session.scalar(select(func.count(ForecastJobModel.id)))
        result = await self.session.execute(
            select(ForecastJobModel).order_by(desc(ForecastJobModel.created_at)).limit(limit).offset(offset)
        )
        return list(result.scalars()), int(total or 0)

    async def get_forecast(self, forecast_id: UUID) -> ForecastResultModel | None:
        result = await self.session.execute(
            select(ForecastResultModel)
            .options(selectinload(ForecastResultModel.points))
            .where(ForecastResultModel.id == forecast_id)
        )
        return result.scalar_one_or_none()

    async def get_forecast_by_job(self, job_id: UUID) -> ForecastResultModel | None:
        result = await self.session.execute(
            select(ForecastResultModel)
            .options(selectinload(ForecastResultModel.points))
            .where(ForecastResultModel.job_id == job_id)
        )
        return result.scalar_one_or_none()

    async def list_forecasts(
        self,
        user_id: UUID | None,
        ticker: str | None,
        model_type: str | None,
        status: str | None,
        sort: str,
        order: str,
        limit: int,
        offset: int,
    ) -> tuple[list[ForecastResultModel], int]:
        query = (
            select(ForecastResultModel)
            .join(ForecastResultModel.job)
            .options(selectinload(ForecastResultModel.points))
        )
        if user_id is not None:
            query = query.where(ForecastResultModel.user_id == user_id)
        if ticker:
            query = query.where(ForecastResultModel.ticker == ticker)
        if model_type:
            query = query.where(ForecastResultModel.model_type == model_type)
        if status:
            query = query.where(ForecastJobModel.status == status)
        total_query = select(func.count()).select_from(query.subquery())
        total = await self.session.scalar(total_query)
        sort_column = {
            "created_at": ForecastResultModel.created_at,
            "ticker": ForecastResultModel.ticker,
            "base_price": ForecastResultModel.base_price,
        }.get(sort, ForecastResultModel.created_at)
        direction = asc if order == "asc" else desc
        result = await self.session.execute(
            query.order_by(direction(sort_column)).limit(limit).offset(offset)
        )
        return list(result.scalars()), int(total or 0)

    async def get_model(self, model_id: UUID) -> ForecastModelModel | None:
        result = await self.session.execute(
            select(ForecastModelModel)
            .options(selectinload(ForecastModelModel.metrics))
            .where(ForecastModelModel.id == model_id)
        )
        return result.scalar_one_or_none()

    async def active_models(self, ticker: str, model_type: str | None = None) -> list[ForecastModelModel]:
        query = select(ForecastModelModel).where(
            ForecastModelModel.ticker == ticker,
            ForecastModelModel.status == ModelStatus.ACTIVE,
        )
        if model_type:
            query = query.where(ForecastModelModel.model_type == model_type)
        result = await self.session.execute(query)
        return list(result.scalars())

    async def list_models(
        self,
        ticker: str | None,
        model_type: str | None,
        status: str | None,
        limit: int,
        offset: int,
    ) -> tuple[list[ForecastModelModel], int]:
        filters = []
        if ticker:
            filters.append(ForecastModelModel.ticker == ticker)
        if model_type:
            filters.append(ForecastModelModel.model_type == model_type)
        if status:
            filters.append(ForecastModelModel.status == status)
        total = await self.session.scalar(select(func.count(ForecastModelModel.id)).where(*filters))
        result = await self.session.execute(
            select(ForecastModelModel)
            .options(selectinload(ForecastModelModel.metrics))
            .where(*filters)
            .order_by(desc(ForecastModelModel.created_at))
            .limit(limit)
            .offset(offset)
        )
        return list(result.scalars()), int(total or 0)

    async def next_model_version(self, ticker: str, model_type: str) -> int:
        value = await self.session.scalar(
            select(func.max(ForecastModelModel.version)).where(
                ForecastModelModel.ticker == ticker,
                ForecastModelModel.model_type == model_type,
            )
        )
        return int(value or 0) + 1

    async def active_model_tickers(self) -> list[str]:
        result = await self.session.execute(
            select(ForecastModelModel.ticker).where(ForecastModelModel.status == ModelStatus.ACTIVE).distinct()
        )
        return list(result.scalars())

    async def set_model_status(self, model: ForecastModelModel, status: ModelStatus) -> ForecastModelModel:
        if status == ModelStatus.ACTIVE:
            await self.session.execute(
                update(ForecastModelModel)
                .where(
                    ForecastModelModel.ticker == model.ticker,
                    ForecastModelModel.model_type == model.model_type,
                    ForecastModelModel.status == ModelStatus.ACTIVE,
                    ForecastModelModel.id != model.id,
                )
                .values(status=ModelStatus.TRAINED)
            )
        model.status = status
        await self.session.flush()
        return model

    async def create_backtest(self, run: BacktestRunModel) -> BacktestRunModel:
        self.session.add(run)
        await self.session.flush()
        return run

    async def get_backtest(self, run_id: UUID | str) -> BacktestRunModel | None:
        return await self.session.get(BacktestRunModel, UUID(str(run_id)))

    async def backtest_metrics(self, run_id: UUID) -> list[ModelMetricModel]:
        result = await self.session.execute(
            select(ModelMetricModel)
            .where(ModelMetricModel.backtest_id == run_id)
            .order_by(ModelMetricModel.horizon)
        )
        return list(result.scalars())

    async def mark_backtest_completed(self, run: BacktestRunModel) -> None:
        run.status = JobStatus.COMPLETED
        run.completed_at = datetime.now(timezone.utc)
        await self.session.flush()

    async def mark_backtest_failed(self, run: BacktestRunModel, error: str) -> None:
        run.status = JobStatus.FAILED
        run.error = error
        run.completed_at = datetime.now(timezone.utc)
        await self.session.flush()
