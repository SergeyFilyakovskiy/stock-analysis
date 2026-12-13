from uuid import uuid4

import pytest
from sqlalchemy import select

from app.application.commands.run_backtest import RunBacktestHandler
from app.domain.entities import JobStatus
from app.domain.exceptions import InsufficientHistoryError
from app.infrastructure.db.models import BacktestRunModel, ModelMetricModel
from tests.fakes.fake_market_client import FakeMarketClient, make_bars


async def _seed_run(session, **overrides) -> BacktestRunModel:
    defaults = dict(
        user_id=uuid4(),
        ticker="AAPL",
        model_type="naive",
        horizon=3,
        origins=2,
    )
    defaults.update(overrides)
    run = BacktestRunModel(**defaults)
    session.add(run)
    await session.commit()
    return run


async def test_backtest_completes_with_metrics_per_horizon(session):
    run = await _seed_run(session)
    bars = make_bars(300)
    handler = RunBacktestHandler(session, market_client=FakeMarketClient(bars=bars))
    result = await handler.handle(str(run.id))

    assert result["status"] == JobStatus.COMPLETED
    await session.refresh(run)
    assert run.status == JobStatus.COMPLETED
    assert run.period_start is not None
    assert run.period_end == bars[-1].timestamp

    metrics = (
        await session.execute(select(ModelMetricModel).where(ModelMetricModel.backtest_id == run.id))
    ).scalars().all()
    horizons = sorted(metric.horizon for metric in metrics)
    assert horizons == [0, 1, 2, 3]
    assert all(metric.split == "backtest" for metric in metrics)


async def test_backtest_completed_is_idempotent(session):
    run = await _seed_run(session, status=JobStatus.COMPLETED)
    market = FakeMarketClient()
    handler = RunBacktestHandler(session, market_client=market)
    result = await handler.handle(str(run.id))
    assert result["status"] == JobStatus.COMPLETED
    assert market.calls == []


async def test_backtest_failure_marks_failed(session):
    run = await _seed_run(session)
    handler = RunBacktestHandler(
        session, market_client=FakeMarketClient(bars=make_bars(100))
    )
    with pytest.raises(InsufficientHistoryError):
        await handler.handle(str(run.id))
    await session.refresh(run)
    assert run.status == JobStatus.FAILED
    assert "Not enough history" in run.error
    assert run.completed_at is not None
