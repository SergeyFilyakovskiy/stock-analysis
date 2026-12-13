import asyncio
from unittest.mock import AsyncMock
from uuid import uuid4

import pytest
import pytest_asyncio
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from app.core.config import settings
from app.domain.entities import JobStatus
from app.domain.exceptions import MarketServiceError
from app.infrastructure.db.models import Base, ForecastJobModel, ForecastResultModel
from app.workers import tasks
from tests.fakes.fake_market_client import FakeMarketClient, UnavailableMarketClient
from tests.fakes.fake_publisher import FakePublisher


@pytest_asyncio.fixture
async def task_env(tmp_path, monkeypatch):
    """Файловая SQLite + NullPool: воркер открывает соединения в своём event loop."""
    engine = create_async_engine(
        f"sqlite+aiosqlite:///{tmp_path}/tasks.db", poolclass=NullPool
    )
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    factory = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)

    job = ForecastJobModel(
        user_id=uuid4(), ticker="AAPL", model_type="naive",
        horizon=5, idempotency_key=str(uuid4()),
    )
    async with factory() as session:
        session.add(job)
        await session.commit()

    monkeypatch.setattr(tasks, "_make_session_factory", lambda: (engine, factory))
    monkeypatch.setattr(settings, "MODEL_STORAGE_PATH", str(tmp_path / "models"))
    monkeypatch.setattr(
        "app.infrastructure.db.repositories.forecast_repo.ForecastRepository.acquire_training_lock",
        AsyncMock(),
    )
    monkeypatch.setattr(
        "app.infrastructure.db.repositories.forecast_repo.ForecastRepository.release_training_lock",
        AsyncMock(),
    )
    yield engine, factory, job
    await engine.dispose()


async def test_run_forecast_job_completes(task_env, monkeypatch):
    engine, factory, job = task_env
    publisher = FakePublisher()
    monkeypatch.setattr(
        "app.application.commands.process_forecast_job.MarketServiceClient",
        lambda: FakeMarketClient(),
    )
    monkeypatch.setattr(
        "app.application.commands.process_forecast_job.ForecastEventPublisher",
        lambda: publisher,
    )

    result = await asyncio.to_thread(tasks.run_forecast_job, str(job.id))
    assert result["forecast_id"] is not None

    async with factory() as session:
        stored = await session.get(ForecastJobModel, job.id)
        assert stored.status == JobStatus.COMPLETED
        forecast = (
            await session.execute(select(ForecastResultModel).where(ForecastResultModel.job_id == job.id))
        ).scalar_one()
        assert len(forecast.points) == 5
    assert publisher.events[0][0] == "forecast.completed"


async def test_run_forecast_job_failure_marks_failed_and_publishes(task_env, monkeypatch):
    engine, factory, job = task_env
    publisher = FakePublisher()
    monkeypatch.setattr(
        "app.application.commands.process_forecast_job.MarketServiceClient",
        lambda: UnavailableMarketClient(),
    )
    monkeypatch.setattr(
        "app.infrastructure.messaging.publisher.ForecastEventPublisher",
        lambda: publisher,
    )

    with pytest.raises(MarketServiceError):
        await asyncio.to_thread(tasks.run_forecast_job, str(job.id))

    async with factory() as session:
        stored = await session.get(ForecastJobModel, job.id)
        assert stored.status == JobStatus.FAILED
        assert "market-service" in stored.error
        assert stored.completed_at is not None
    assert publisher.events[0][0] == "forecast.failed"
    assert publisher.events[0][1]["user_id"] == str(job.user_id)


async def test_run_forecast_job_training_failure_marks_failed(task_env, monkeypatch):
    """Сбой этапа обучения (недоступен том моделей) → FAILED с ошибкой в БД."""
    engine, factory, job = task_env
    publisher = FakePublisher()
    monkeypatch.setattr(
        "app.application.commands.process_forecast_job.MarketServiceClient",
        lambda: FakeMarketClient(),
    )
    monkeypatch.setattr(
        "app.infrastructure.messaging.publisher.ForecastEventPublisher",
        lambda: publisher,
    )

    def broken_save(self, *args, **kwargs):
        raise PermissionError("[Errno 13] Permission denied: '/data/models/AAPL'")

    monkeypatch.setattr(
        "app.infrastructure.ml.model_store.ModelStore.save", broken_save
    )

    with pytest.raises(PermissionError):
        await asyncio.to_thread(tasks.run_forecast_job, str(job.id))

    async with factory() as session:
        stored = await session.get(ForecastJobModel, job.id)
        assert stored.status == JobStatus.FAILED
        assert "Permission denied" in stored.error
    assert publisher.events[0][0] == "forecast.failed"
