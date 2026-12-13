from datetime import datetime, timezone
from decimal import Decimal

import numpy as np
from sqlalchemy.ext.asyncio import AsyncSession

from app.application.services.metrics import average_metrics, calculate_metric
from app.application.services.prediction import predict_points
from app.application.services.preprocessing import prepare_history
from app.application.services.trainers import train_model
from app.core.config import settings
from app.domain.entities import JobStatus
from app.domain.exceptions import ForecastNotFoundError
from app.infrastructure.db.models import ModelMetricModel
from app.infrastructure.db.repositories.forecast_repo import ForecastRepository
from app.infrastructure.grpc.client import MarketServiceClient


class RunBacktestHandler:
    def __init__(self, session: AsyncSession, market_client: MarketServiceClient | None = None) -> None:
        self.session = session
        self.repository = ForecastRepository(session)
        self.market_client = market_client or MarketServiceClient()

    async def handle(self, run_id: str) -> dict:
        run = await self.repository.get_backtest(run_id)
        if run is None:
            raise ForecastNotFoundError(f"Backtest not found: {run_id}")
        if run.status == JobStatus.COMPLETED:
            return {"backtest_id": str(run.id), "status": run.status}
        run.status = JobStatus.RUNNING
        await self.session.commit()
        try:
            bars = prepare_history(await self.market_client.get_daily_history(run.ticker, settings.HISTORY_YEARS))
            minimum_cutoff = max(settings.MIN_HISTORY_LENGTH, len(bars) - run.horizon * run.origins)
            cutoffs = np.linspace(minimum_cutoff, len(bars) - run.horizon, run.origins, dtype=int)
            metrics = []
            for horizon in range(1, run.horizon + 1):
                actual_values, predicted_values, baseline_values = [], [], []
                for cutoff in sorted(set(cutoffs.tolist())):
                    history = bars[:cutoff]
                    future = bars[cutoff:cutoff + run.horizon]
                    result = train_model(run.model_type, history, run.horizon)
                    points = predict_points(result.artifact, history, run.horizon)
                    actual_values.append(float(future[horizon - 1].close))
                    predicted_values.append(float(points[horizon - 1].price))
                    baseline_values.append(float(history[-1].close))
                metrics.append(calculate_metric("backtest", horizon, actual_values, predicted_values, baseline_values))
            metrics.append(average_metrics(metrics, "backtest"))
            for metric in metrics:
                self.session.add(ModelMetricModel(
                    backtest_id=run.id,
                    split=metric.split,
                    horizon=metric.horizon,
                    mae=Decimal(str(metric.mae)),
                    rmse=Decimal(str(metric.rmse)),
                    mape=Decimal(str(metric.mape)),
                    direction_accuracy=Decimal(str(metric.direction_accuracy)),
                ))
            run.period_start = bars[min(cutoffs)].timestamp
            run.period_end = bars[-1].timestamp
            run.status = JobStatus.COMPLETED
            run.completed_at = datetime.now(timezone.utc)
            await self.session.commit()
            return {"backtest_id": str(run.id), "status": run.status}
        except Exception as error:
            await self.session.rollback()
            run = await self.repository.get_backtest(run_id)
            run.status = JobStatus.FAILED
            run.error = str(error)
            run.completed_at = datetime.now(timezone.utc)
            await self.session.commit()
            raise
