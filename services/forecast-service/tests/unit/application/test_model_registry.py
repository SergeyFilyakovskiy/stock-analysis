from decimal import Decimal

import pytest

from app.application.services.model_registry import ModelRegistry
from app.application.services.trainers import TrainingResult
from app.domain.entities import ModelStatus
from app.infrastructure.db.repositories.forecast_repo import ForecastRepository
from app.infrastructure.ml.model_store import ModelStore
from tests.fakes.fake_market_client import make_bars


@pytest.fixture
def store(tmp_path):
    return ModelStore(root=str(tmp_path))


def _result(score: float, test_rmse: float = 1.0) -> TrainingResult:
    from app.application.services.metrics import MetricValue

    return TrainingResult(
        artifact={"kind": "naive", "lower": [-0.1], "upper": [0.1]},
        parameters={"strategy": "last_close"},
        metrics=[MetricValue("test", 0, test_rmse, test_rmse, test_rmse, 1.0)],
        validation_score=score,
    )


async def test_register_first_version_activates(session, store):
    registry = ModelRegistry(session, store=store)
    bars = make_bars(260)
    model = await registry.register("AAPL", "naive", bars, _result(10.0))
    assert model.version == 1
    assert model.status == ModelStatus.ACTIVE
    assert model.training_start == bars[0].timestamp
    assert model.training_end == bars[-1].timestamp
    assert store.load(model.file_path)["kind"] == "naive"


async def test_better_validation_replaces_active(session, store):
    registry = ModelRegistry(session, store=store)
    bars = make_bars(260)
    first = await registry.register("AAPL", "naive", bars, _result(10.0))
    second = await registry.register("AAPL", "naive", bars, _result(5.0))
    assert second.version == 2
    assert second.status == ModelStatus.ACTIVE
    await session.refresh(first)
    assert first.status == ModelStatus.TRAINED


async def test_test_metrics_do_not_affect_selection(session, store):
    """Лучшие test-метрики не активируют модель с худшей validation."""
    registry = ModelRegistry(session, store=store)
    bars = make_bars(260)
    await registry.register("AAPL", "naive", bars, _result(5.0, test_rmse=9.0))
    worse_validation = await registry.register("AAPL", "naive", bars, _result(8.0, test_rmse=0.1))
    assert worse_validation.status == ModelStatus.TRAINED
    active = await ForecastRepository(session).active_models("AAPL", "naive")
    assert len(active) == 1
    assert active[0].validation_score == Decimal("5.0")


async def test_versions_increment_per_type(session, store):
    registry = ModelRegistry(session, store=store)
    bars = make_bars(260)
    await registry.register("AAPL", "naive", bars, _result(10.0))
    arima_model = await registry.register("AAPL", "arima", bars, _result(10.0))
    assert arima_model.version == 1
    naive_v2 = await registry.register("AAPL", "naive", bars, _result(9.0))
    assert naive_v2.version == 2


async def test_activate_demotes_previous_active(session, store):
    repository = ForecastRepository(session)
    registry = ModelRegistry(session, store=store)
    bars = make_bars(260)
    first = await registry.register("AAPL", "naive", bars, _result(5.0))
    second = await registry.register("AAPL", "naive", bars, _result(8.0))
    await repository.set_model_status(second, ModelStatus.ACTIVE)
    await session.refresh(first)
    assert first.status == ModelStatus.TRAINED
    assert second.status == ModelStatus.ACTIVE
