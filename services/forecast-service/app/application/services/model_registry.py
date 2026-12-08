from decimal import Decimal

from sqlalchemy.ext.asyncio import AsyncSession

from app.application.services.trainers import TrainingResult
from app.domain.entities import ModelStatus, OHLCVBar
from app.infrastructure.db.models import ForecastModelModel, ModelMetricModel
from app.infrastructure.db.repositories.forecast_repo import ForecastRepository
from app.infrastructure.ml.model_store import ModelStore


class ModelRegistry:
    def __init__(self, session: AsyncSession, store: ModelStore | None = None) -> None:
        self.session = session
        self.repository = ForecastRepository(session)
        self.store = store or ModelStore()

    async def register(
        self,
        ticker: str,
        model_type: str,
        bars: list[OHLCVBar],
        result: TrainingResult,
    ) -> ForecastModelModel:
        version = await self.repository.next_model_version(ticker, model_type)
        path = self.store.save(result.artifact, ticker, model_type, version)
        model = ForecastModelModel(
            ticker=ticker,
            model_type=model_type,
            version=version,
            parameters=result.parameters,
            training_start=bars[0].timestamp,
            training_end=bars[-1].timestamp,
            file_path=path,
            status=ModelStatus.TRAINED,
            validation_score=Decimal(str(result.validation_score)),
        )
        self.session.add(model)
        await self.session.flush()
        for metric in result.metrics:
            self.session.add(ModelMetricModel(
                model_id=model.id,
                split=metric.split,
                horizon=metric.horizon,
                mae=Decimal(str(metric.mae)),
                rmse=Decimal(str(metric.rmse)),
                mape=Decimal(str(metric.mape)),
                direction_accuracy=Decimal(str(metric.direction_accuracy)),
            ))
        active = await self.repository.active_models(ticker, model_type)
        current = active[0] if active else None
        if current is None or current.validation_score is None or model.validation_score < current.validation_score:
            await self.repository.set_model_status(model, ModelStatus.ACTIVE)
        await self.session.flush()
        return model
