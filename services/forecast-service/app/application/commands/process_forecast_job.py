from datetime import datetime, timezone

from sqlalchemy.ext.asyncio import AsyncSession

from app.application.commands.train_models import TrainModelsHandler
from app.application.services.prediction import predict_points
from app.application.services.preprocessing import prepare_history
from app.core.config import settings
from app.domain.entities import JobStatus, ModelStatus
from app.domain.exceptions import JobNotFoundError, ModelNotFoundError
from app.infrastructure.db.models import ForecastPointModel, ForecastResultModel
from app.infrastructure.db.repositories.forecast_repo import ForecastRepository
from app.infrastructure.grpc.client import MarketServiceClient
from app.infrastructure.messaging.publisher import ForecastEventPublisher
from app.infrastructure.ml.model_store import ModelStore


class ProcessForecastJobHandler:
    def __init__(
        self,
        session: AsyncSession,
        market_client: MarketServiceClient | None = None,
        publisher: ForecastEventPublisher | None = None,
    ) -> None:
        self.session = session
        self.repository = ForecastRepository(session)
        self.market_client = market_client or MarketServiceClient()
        self.publisher = publisher or ForecastEventPublisher()
        self.store = ModelStore()

    async def handle(self, job_id: str) -> dict:
        job = await self.repository.get_job(job_id)
        if job is None:
            raise JobNotFoundError(f"Forecast job not found: {job_id}")
        if job.status == JobStatus.COMPLETED:
            forecast = await self.repository.get_forecast_by_job(job.id)
            return {"job_id": str(job.id), "forecast_id": str(forecast.id) if forecast else None}

        job.status = JobStatus.RUNNING
        job.started_at = datetime.now(timezone.utc)
        job.error = None
        await self.session.commit()

        bars = prepare_history(
            await self.market_client.get_daily_history(job.ticker, settings.HISTORY_YEARS)
        )
        active = await self.repository.active_models(
            job.ticker,
            None if job.model_type == "auto" else job.model_type,
        )
        if not active:
            await TrainModelsHandler(self.session, self.market_client).handle(job.ticker, job.model_type)
            active = await self.repository.active_models(
                job.ticker,
                None if job.model_type == "auto" else job.model_type,
            )
        if not active:
            raise ModelNotFoundError(f"No active model for {job.ticker}")

        if job.model_type == "auto":
            model = min(active, key=lambda item: item.validation_score or float("inf"))
        else:
            model = active[0]
        if model.status != ModelStatus.ACTIVE:
            raise ModelNotFoundError(f"Model {model.id} is not active")

        artifact = self.store.load(model.file_path)
        points = predict_points(artifact, bars, job.horizon)
        forecast = ForecastResultModel(
            job_id=job.id,
            model_id=model.id,
            user_id=job.user_id,
            ticker=job.ticker,
            model_type=model.model_type,
            horizon=job.horizon,
            base_date=bars[-1].timestamp,
            base_price=bars[-1].close,
            points=[
                ForecastPointModel(
                    step=point.step,
                    target_date=point.target_date,
                    price=point.price,
                    lower=point.lower,
                    upper=point.upper,
                )
                for point in points
            ],
        )
        self.session.add(forecast)
        job.status = JobStatus.COMPLETED
        job.completed_at = datetime.now(timezone.utc)
        await self.session.commit()
        await self.publisher.publish("forecast.completed", {
            "user_id": str(job.user_id),
            "job_id": str(job.id),
            "forecast_id": str(forecast.id),
            "ticker": job.ticker,
            "status": job.status,
        })
        return {"job_id": str(job.id), "forecast_id": str(forecast.id)}
