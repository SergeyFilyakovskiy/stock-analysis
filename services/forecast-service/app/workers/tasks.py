import asyncio
import logging
from datetime import datetime, timezone

from app.core.config import settings
from app.domain.entities import JobStatus
from app.workers.celery_app import celery_app


logger = logging.getLogger(__name__)


def _make_session_factory():
    from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

    engine = create_async_engine(settings.db_async_url)
    session_factory = async_sessionmaker(
        engine,
        class_=AsyncSession,
        expire_on_commit=False,
        autoflush=False,
    )
    return engine, session_factory


@celery_app.task(name="app.workers.tasks.run_forecast_job")
def run_forecast_job(job_id: str) -> dict:
    async def _run():
        from app.application.commands.process_forecast_job import ProcessForecastJobHandler
        from app.infrastructure.db.repositories.forecast_repo import ForecastRepository
        from app.infrastructure.messaging.publisher import ForecastEventPublisher

        engine, session_factory = _make_session_factory()
        try:
            async with session_factory() as session:
                try:
                    return await ProcessForecastJobHandler(session).handle(job_id)
                except Exception as error:
                    await session.rollback()
                    job = await ForecastRepository(session).get_job(job_id)
                    if job is not None and job.status != JobStatus.COMPLETED:
                        job.status = JobStatus.FAILED
                        job.error = str(error)
                        job.completed_at = datetime.now(timezone.utc)
                        await session.commit()
                        try:
                            await ForecastEventPublisher().publish("forecast.failed", {
                                "user_id": str(job.user_id),
                                "job_id": str(job.id),
                                "ticker": job.ticker,
                                "status": job.status,
                                "error": str(error),
                            })
                        except Exception:
                            logger.exception("Could not publish forecast failure")
                    raise
        finally:
            await engine.dispose()

    return asyncio.run(_run())


@celery_app.task(name="app.workers.tasks.train_models")
def train_models(ticker: str, model_type: str = "auto") -> dict:
    async def _run():
        from app.application.commands.train_models import TrainModelsHandler
        from app.infrastructure.db.repositories.forecast_repo import ForecastRepository

        engine, session_factory = _make_session_factory()
        try:
            async with session_factory() as session:
                repository = ForecastRepository(session)
                await repository.acquire_training_lock(ticker.upper())
                try:
                    model_ids = await TrainModelsHandler(session).handle(ticker, model_type)
                    return {"ticker": ticker.upper(), "model_ids": model_ids}
                finally:
                    await repository.release_training_lock(ticker.upper())
        finally:
            await engine.dispose()

    return asyncio.run(_run())


@celery_app.task(name="app.workers.tasks.run_backtest")
def run_backtest(run_id: str) -> dict:
    async def _run():
        from app.application.commands.run_backtest import RunBacktestHandler

        engine, session_factory = _make_session_factory()
        try:
            async with session_factory() as session:
                return await RunBacktestHandler(session).handle(run_id)
        finally:
            await engine.dispose()

    return asyncio.run(_run())


@celery_app.task(name="app.workers.tasks.retrain_active_models")
def retrain_active_models() -> dict:
    async def _run():
        from app.infrastructure.db.repositories.forecast_repo import ForecastRepository

        engine, session_factory = _make_session_factory()
        try:
            async with session_factory() as session:
                tickers = await ForecastRepository(session).active_model_tickers()
        finally:
            await engine.dispose()
        for ticker in tickers:
            train_models.delay(ticker, "auto")
        return {"queued": len(tickers)}

    return asyncio.run(_run())


@celery_app.task(name="app.workers.tasks.retrain_stale_models")
def retrain_stale_models() -> dict:
    async def _run():
        from app.infrastructure.db.repositories.forecast_repo import ForecastRepository
        from app.infrastructure.grpc.client import MarketServiceClient

        engine, session_factory = _make_session_factory()
        client = MarketServiceClient()
        queued = []
        try:
            async with session_factory() as session:
                repository = ForecastRepository(session)
                for ticker in await repository.active_model_tickers():
                    models = await repository.active_models(ticker)
                    bars = await client.get_daily_history(ticker, 1)
                    if not models or not bars:
                        continue
                    last_training = max(model.training_end for model in models)
                    new_bars = sum(bar.timestamp > last_training for bar in bars)
                    if new_bars >= settings.RETRAIN_NEW_BARS:
                        train_models.delay(ticker, "auto")
                        queued.append(ticker)
        finally:
            await engine.dispose()
        return {"queued": queued}

    return asyncio.run(_run())
