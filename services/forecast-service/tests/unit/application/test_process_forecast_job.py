from uuid import UUID, uuid4

import pytest
from sqlalchemy import select

from app.application.commands.create_forecast_job import (
    CreateForecastJobCommand,
    CreateForecastJobHandler,
)
from app.application.commands.process_forecast_job import ProcessForecastJobHandler
from app.application.services.trainers import train_model
from app.core.config import settings
from app.domain.entities import JobStatus, ModelStatus
from app.domain.exceptions import InsufficientHistoryError, MarketServiceError
from app.infrastructure.db.models import ForecastJobModel, ForecastModelModel, ForecastResultModel
from app.infrastructure.ml.model_store import ModelStore
from tests.fakes.fake_market_client import FakeMarketClient, UnavailableMarketClient, make_bars
from tests.fakes.fake_publisher import FakePublisher


@pytest.fixture(autouse=True)
def model_storage(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "MODEL_STORAGE_PATH", str(tmp_path))
    return tmp_path


@pytest.fixture(autouse=True)
def no_pg_advisory_locks(monkeypatch):
    """Advisory-блокировки PostgreSQL недоступны в SQLite — отключаем в unit-тестах."""
    from unittest.mock import AsyncMock

    monkeypatch.setattr(
        "app.infrastructure.db.repositories.forecast_repo.ForecastRepository.acquire_training_lock",
        AsyncMock(),
    )
    monkeypatch.setattr(
        "app.infrastructure.db.repositories.forecast_repo.ForecastRepository.release_training_lock",
        AsyncMock(),
    )


@pytest.fixture
def publisher():
    return FakePublisher()


def _job(**overrides) -> ForecastJobModel:
    defaults = dict(
        user_id=uuid4(),
        ticker="AAPL",
        model_type="naive",
        horizon=5,
        idempotency_key=str(uuid4()),
    )
    defaults.update(overrides)
    return ForecastJobModel(**defaults)


async def _seed_job(session, **overrides) -> ForecastJobModel:
    job = _job(**overrides)
    session.add(job)
    await session.commit()
    return job


async def test_job_trains_and_completes(session, publisher, monkeypatch):
    job = await _seed_job(session)
    market = FakeMarketClient()
    handler = ProcessForecastJobHandler(session, market_client=market, publisher=publisher)
    result = await handler.handle(str(job.id))

    await session.refresh(job)
    assert job.status == JobStatus.COMPLETED
    assert result["forecast_id"] is not None
    forecast = await session.get(ForecastResultModel, UUID(result["forecast_id"]))
    assert forecast.ticker == "AAPL"
    assert len(forecast.points) == 5
    assert publisher.events[0][0] == "forecast.completed"
    assert publisher.events[0][1]["user_id"] == str(job.user_id)


async def test_completed_job_is_idempotent(session, publisher):
    job = await _seed_job(session)
    market = FakeMarketClient()
    handler = ProcessForecastJobHandler(session, market_client=market, publisher=publisher)
    first = await handler.handle(str(job.id))
    second = await handler.handle(str(job.id))
    assert first["forecast_id"] == second["forecast_id"]
    forecasts = (await session.execute(select(ForecastResultModel))).scalars().all()
    assert len(forecasts) == 1
    assert len(publisher.events) == 1


async def test_running_job_is_not_processed_twice(session, publisher):
    job = await _seed_job(session, status=JobStatus.RUNNING)
    handler = ProcessForecastJobHandler(
        session, market_client=FakeMarketClient(), publisher=publisher
    )
    result = await handler.handle(str(job.id))
    assert result["skipped"] is True
    assert publisher.events == []


async def test_failed_job_can_be_retried(session, publisher):
    job = await _seed_job(session, status=JobStatus.FAILED, error="previous failure")
    handler = ProcessForecastJobHandler(
        session, market_client=FakeMarketClient(), publisher=publisher
    )
    result = await handler.handle(str(job.id))
    await session.refresh(job)
    assert job.status == JobStatus.COMPLETED
    assert job.error is None
    assert result["forecast_id"] is not None


async def test_publish_failure_does_not_fail_job(session):
    """Недоступность брокера уведомлений не отменяет сохранённый прогноз."""
    job = await _seed_job(session)

    class BrokenPublisher:
        async def publish(self, *args, **kwargs):
            raise ConnectionError("broker down")

    handler = ProcessForecastJobHandler(
        session, market_client=FakeMarketClient(), publisher=BrokenPublisher()
    )
    result = await handler.handle(str(job.id))
    await session.refresh(job)
    assert job.status == JobStatus.COMPLETED
    assert result["forecast_id"] is not None


async def test_insufficient_history_raises_typed_error(session, publisher):
    job = await _seed_job(session)
    handler = ProcessForecastJobHandler(
        session, market_client=FakeMarketClient(bars=make_bars(100)), publisher=publisher
    )
    with pytest.raises(InsufficientHistoryError):
        await handler.handle(str(job.id))


async def test_market_unavailable_raises_typed_error(session, publisher):
    job = await _seed_job(session)
    handler = ProcessForecastJobHandler(
        session, market_client=UnavailableMarketClient(), publisher=publisher
    )
    with pytest.raises(MarketServiceError):
        await handler.handle(str(job.id))


async def test_auto_selects_best_validation(session, publisher, model_storage):
    """auto выбирает активную модель с наименьшим validation_score."""
    bars = make_bars(260)
    store = ModelStore(root=str(model_storage))
    naive_artifact = train_model("naive", bars, 3).artifact
    hgb_artifact = train_model("hgb", bars, 3).artifact
    session.add(ForecastModelModel(
        ticker="AAPL", model_type="naive", version=1,
        parameters={}, training_start=bars[0].timestamp, training_end=bars[-1].timestamp,
        file_path=store.save(naive_artifact, "AAPL", "naive", 1),
        status=ModelStatus.ACTIVE, validation_score=10,
    ))
    session.add(ForecastModelModel(
        ticker="AAPL", model_type="hgb", version=1,
        parameters={}, training_start=bars[0].timestamp, training_end=bars[-1].timestamp,
        file_path=store.save(hgb_artifact, "AAPL", "hgb", 1),
        status=ModelStatus.ACTIVE, validation_score=1,
    ))
    job = await _seed_job(session, model_type="auto", horizon=3)
    await session.commit()

    handler = ProcessForecastJobHandler(
        session, market_client=FakeMarketClient(bars=bars), publisher=publisher
    )
    result = await handler.handle(str(job.id))
    forecast = await session.get(ForecastResultModel, UUID(result["forecast_id"]))
    assert forecast.model_type == "hgb"


async def test_create_job_idempotency_key(session, monkeypatch):
    calls = []
    monkeypatch.setattr(
        "app.workers.tasks.run_forecast_job.delay",
        lambda job_id: calls.append(job_id) or type("Task", (), {"id": "task-1"})(),
    )
    handler = CreateForecastJobHandler(session)
    command = CreateForecastJobCommand(
        user_id=uuid4(), ticker="aapl", model_type="naive", horizon=5, idempotency_key="key-1"
    )
    first = await handler.handle(command)
    second = await handler.handle(command)
    assert first.id == second.id
    assert first.ticker == "AAPL"
    assert len(calls) == 1
    assert first.celery_task_id == "task-1"
