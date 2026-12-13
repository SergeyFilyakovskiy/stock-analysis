import pytest

@pytest.mark.asyncio
async def test_get_indicators_ok(async_client):
    resp = await async_client.get("/api/v1/technical/indicators/AAPL?types=rsi&interval=1d")
    assert resp.status_code == 200
    body = resp.json()
    assert body["ticker"] == "AAPL" and len(body["results"]) > 0

@pytest.mark.asyncio
async def test_multiple_types(async_client):
    resp = await async_client.get(
        "/api/v1/technical/indicators/AAPL?types=rsi&types=macd&interval=1d"
    )
    indicators = {r["indicator"] for r in resp.json()["results"]}
    assert {"rsi", "macd"}.issubset(indicators)

@pytest.mark.asyncio
async def test_invalid_type_422(async_client):
    resp = await async_client.get("/api/v1/technical/indicators/AAPL?types=unknown")
    assert resp.status_code == 422

@pytest.mark.asyncio
async def test_invalid_interval_422(async_client):
    resp = await async_client.get("/api/v1/technical/indicators/AAPL?types=rsi&interval=99x")
    assert resp.status_code == 422

@pytest.mark.asyncio
async def test_ticker_uppercased(async_client):
    resp = await async_client.get("/api/v1/technical/indicators/aapl?types=rsi")
    assert resp.json()["ticker"] == "AAPL"