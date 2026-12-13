from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from types import SimpleNamespace
from uuid import uuid4

import jwt as pyjwt
import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.config import settings
from app.core.dependencies import get_db_session
from app.infrastructure.db.models import (
    BacktestRunModel,
    ForecastJobModel,
    ForecastModelModel,
    ForecastPointModel,
    ForecastResultModel,
    ModelMetricModel,
)
from app.main import app


def make_token(user_id, role="user", token_type="access", expires_in=900) -> str:
    now = datetime.now(timezone.utc)
    payload = {
        "sub": str(user_id),
        "role": role,
        "type": token_type,
        "iat": now,
        "exp": now + timedelta(seconds=expires_in),
    }
    return pyjwt.encode(
        payload, settings.jwt_secret.get_secret_value(), algorithm=settings.jwt_algorithm
    )


def auth(user_id, role="user") -> dict:
    return {"Authorization": f"Bearer {make_token(user_id, role)}"}


@pytest.fixture(autouse=True)
def no_celery(monkeypatch):
    """API-тесты не отправляют задачи в RabbitMQ."""
    from app.workers import tasks

    for task in (tasks.run_forecast_job, tasks.train_models, tasks.run_backtest):
        monkeypatch.setattr(task, "delay", lambda *a, **k: SimpleNamespace(id="task-test"))


@pytest_asyncio.fixture
async def client(engine):
    factory = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False, autoflush=False)

    async def override_session():
        async with factory() as session:
            try:
                yield session
                await session.commit()
            except Exception:
                await session.rollback()
                raise

    app.dependency_overrides[get_db_session] = override_session
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        yield c
    app.dependency_overrides.clear()


@pytest_asyncio.fixture
async def seed(engine):
    """Ресурсы чужого пользователя: задание, прогноз, модель, backtest."""
    factory = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    other_user = uuid4()
    async with factory() as session:
        job = ForecastJobModel(
            user_id=other_user, ticker="AAPL", model_type="naive", horizon=3,
            status="COMPLETED", idempotency_key="seed-job",
        )
        session.add(job)
        await session.flush()
        forecast = ForecastResultModel(
            job_id=job.id, user_id=other_user, ticker="AAPL", model_type="naive",
            horizon=3, base_date=date(2026, 12, 11), base_price=Decimal("100.000000"),
        )
        session.add(forecast)
        await session.flush()
        for step in range(1, 4):
            session.add(ForecastPointModel(
                forecast_id=forecast.id, step=step,
                target_date=date(2026, 12, 11) + timedelta(days=step + 2),
                price=Decimal("101.000000"), lower=Decimal("99.000000"), upper=Decimal("103.000000"),
            ))
        model = ForecastModelModel(
            ticker="AAPL", model_type="naive", version=1, parameters={},
            training_start=date(2025, 1, 1), training_end=date(2026, 12, 11),
            file_path="/data/models/AAPL/naive_1.joblib", status="ACTIVE",
            validation_score=Decimal("1.5"),
        )
        session.add(model)
        await session.flush()
        session.add(ModelMetricModel(
            model_id=model.id, split="validation", horizon=0,
            mae=Decimal("1"), rmse=Decimal("1.5"), mape=Decimal("1"),
            direction_accuracy=Decimal("0.5"),
        ))
        run = BacktestRunModel(
            user_id=other_user, ticker="AAPL", model_type="naive",
            horizon=3, origins=2, status="COMPLETED",
        )
        session.add(run)
        await session.commit()
    return SimpleNamespace(
        other_user=other_user, job_id=job.id, forecast_id=forecast.id,
        model_id=model.id, run_id=run.id,
    )
