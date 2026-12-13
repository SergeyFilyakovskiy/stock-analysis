from datetime import date
from decimal import Decimal
from uuid import uuid4

import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.infrastructure.db.models import ForecastJobModel, ForecastPointModel, ForecastResultModel
from tests.api.conftest import auth

JOB_PAYLOAD = {"ticker": "AAPL", "model_type": "naive", "horizon": 5}


async def test_create_job_returns_pending(client):
    response = await client.post("/api/v1/forecast/jobs", json=JOB_PAYLOAD, headers=auth(uuid4()))
    assert response.status_code == 202
    body = response.json()
    assert body["status"] == "PENDING"
    assert body["ticker"] == "AAPL"
    assert body["horizon"] == 5
    assert body["forecast_id"] is None


async def test_idempotency_key_reuses_job(client):
    user_id = uuid4()
    headers = {**auth(user_id), "Idempotency-Key": "same-key"}
    first = await client.post("/api/v1/forecast/jobs", json=JOB_PAYLOAD, headers=headers)
    second = await client.post("/api/v1/forecast/jobs", json=JOB_PAYLOAD, headers=headers)
    assert first.status_code == second.status_code == 202
    assert first.json()["id"] == second.json()["id"]


@pytest.mark.parametrize("payload", [
    {**JOB_PAYLOAD, "horizon": 0},
    {**JOB_PAYLOAD, "horizon": 21},
    {**JOB_PAYLOAD, "ticker": "bad ticker!"},
    {**JOB_PAYLOAD, "model_type": "lstm"},
])
async def test_invalid_job_params_return_422(client, payload):
    response = await client.post("/api/v1/forecast/jobs", json=payload, headers=auth(uuid4()))
    assert response.status_code == 422


async def test_unknown_job_returns_404(client):
    response = await client.get(f"/api/v1/forecast/jobs/{uuid4()}", headers=auth(uuid4()))
    assert response.status_code == 404


async def test_unknown_result_returns_404(client):
    response = await client.get(f"/api/v1/forecast/results/{uuid4()}", headers=auth(uuid4()))
    assert response.status_code == 404


async def test_result_contains_prices_and_changes(client, seed):
    response = await client.get(
        f"/api/v1/forecast/results/{seed.forecast_id}", headers=auth(seed.other_user)
    )
    assert response.status_code == 200
    body = response.json()
    assert body["base_price"] == 100.0
    assert body["final_price"] == 101.0
    assert body["absolute_change"] == pytest.approx(1.0)
    assert body["percent_change"] == pytest.approx(1.0)
    assert len(body["points"]) == 3
    assert [point["step"] for point in body["points"]] == [1, 2, 3]
    for point in body["points"]:
        assert point["lower"] <= point["price"] <= point["upper"]


async def test_result_accessible_by_job_id(client, seed):
    response = await client.get(
        f"/api/v1/forecast/results/{seed.job_id}", headers=auth(seed.other_user)
    )
    assert response.status_code == 200
    assert response.json()["id"] == str(seed.forecast_id)


async def test_export_csv(client, seed):
    response = await client.get(
        f"/api/v1/forecast/results/{seed.forecast_id}/export", headers=auth(seed.other_user)
    )
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/csv")
    assert "attachment" in response.headers["content-disposition"]
    lines = response.text.strip().splitlines()
    assert lines[0] == "ticker,model,step,date,price,lower,upper"
    assert len(lines) == 4
    assert lines[1].startswith("AAPL,naive,1,")


@pytest_asyncio.fixture
async def own_forecasts(engine):
    """Два прогноза одного пользователя для фильтров/сортировки/пагинации."""
    factory = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    user_id = uuid4()
    async with factory() as session:
        for ticker, base_price in (("AAPL", Decimal("100")), ("MSFT", Decimal("200"))):
            job = ForecastJobModel(
                user_id=user_id, ticker=ticker, model_type="naive", horizon=1,
                status="COMPLETED", idempotency_key=f"hist-{ticker}",
            )
            session.add(job)
            await session.flush()
            forecast = ForecastResultModel(
                job_id=job.id, user_id=user_id, ticker=ticker, model_type="naive",
                horizon=1, base_date=date(2026, 12, 11), base_price=base_price,
            )
            session.add(forecast)
            await session.flush()
            session.add(ForecastPointModel(
                forecast_id=forecast.id, step=1, target_date=date(2026, 12, 14),
                price=base_price + 1, lower=base_price - 1, upper=base_price + 3,
            ))
        await session.commit()
    return user_id


async def test_history_filters_sorts_paginates(client, own_forecasts):
    headers = auth(own_forecasts)
    everything = await client.get("/api/v1/forecast/history", headers=headers)
    assert everything.status_code == 200
    assert everything.json()["total"] == 2

    filtered = await client.get("/api/v1/forecast/history?ticker=MSFT", headers=headers)
    assert filtered.json()["total"] == 1
    assert filtered.json()["items"][0]["ticker"] == "MSFT"

    sorted_asc = await client.get(
        "/api/v1/forecast/history?sort=base_price&order=asc", headers=headers
    )
    prices = [item["base_price"] for item in sorted_asc.json()["items"]]
    assert prices == sorted(prices)

    page = await client.get("/api/v1/forecast/history?limit=1&offset=1", headers=headers)
    assert page.json()["total"] == 2
    assert len(page.json()["items"]) == 1


async def test_history_hides_other_users(client, own_forecasts, seed):
    response = await client.get("/api/v1/forecast/history", headers=auth(own_forecasts))
    assert response.json()["total"] == 2
    ids = {item["id"] for item in response.json()["items"]}
    assert str(seed.forecast_id) not in ids


async def test_admin_history_sees_all(client, own_forecasts, seed):
    response = await client.get("/api/v1/forecast/history", headers=auth(uuid4(), "admin"))
    assert response.json()["total"] == 3


async def test_models_list_and_compare(client, seed):
    headers = auth(uuid4(), "analyst")
    models = await client.get("/api/v1/forecast/models?ticker=AAPL", headers=headers)
    assert models.status_code == 200
    assert models.json()["total"] == 1
    item = models.json()["items"][0]
    assert item["status"] == "ACTIVE"
    assert item["metrics"][0]["split"] == "validation"

    compare = await client.get("/api/v1/forecast/compare?ticker=AAPL", headers=headers)
    assert compare.status_code == 200
    assert len(compare.json()) == 1


async def test_train_and_backtest_accepted_for_analyst(client):
    headers = auth(uuid4(), "analyst")
    train = await client.post(
        "/api/v1/forecast/models/train", json={"ticker": "aapl", "model_type": "auto"}, headers=headers
    )
    assert train.status_code == 202
    assert train.json()["task_id"] == "task-test"

    backtest = await client.post(
        "/api/v1/forecast/backtests",
        json={"ticker": "AAPL", "model_type": "naive", "horizon": 3, "origins": 2},
        headers=headers,
    )
    assert backtest.status_code == 202
    run_id = backtest.json()["id"]
    fetched = await client.get(f"/api/v1/forecast/backtests/{run_id}", headers=headers)
    assert fetched.status_code == 200
    assert fetched.json()["status"] == "PENDING"
