from dataclasses import dataclass
from uuid import UUID, uuid4

from sqlalchemy.ext.asyncio import AsyncSession

from app.infrastructure.db.models import ForecastJobModel
from app.infrastructure.db.repositories.forecast_repo import ForecastRepository
from app.workers.tasks import run_forecast_job


@dataclass(frozen=True)
class CreateForecastJobCommand:
    user_id: UUID
    ticker: str
    model_type: str
    horizon: int
    idempotency_key: str | None = None


class CreateForecastJobHandler:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.repository = ForecastRepository(session)

    async def handle(self, command: CreateForecastJobCommand) -> ForecastJobModel:
        key = command.idempotency_key or str(uuid4())
        existing = await self.repository.find_job_by_key(command.user_id, key)
        if existing is not None:
            return existing
        job = ForecastJobModel(
            user_id=command.user_id,
            ticker=command.ticker.upper(),
            model_type=command.model_type,
            horizon=command.horizon,
            idempotency_key=key,
        )
        await self.repository.create_job(job)
        await self.session.commit()
        task = run_forecast_job.delay(str(job.id))
        job.celery_task_id = task.id
        await self.session.commit()
        return job
