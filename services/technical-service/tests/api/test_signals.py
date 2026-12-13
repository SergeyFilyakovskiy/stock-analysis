import pytest

@pytest.mark.asyncio
async def test_get_signal_ok(async_client):
    resp = await async_client.get("/api/v1/technical/signals/AAPL")
    assert resp.status_code == 200
    body = resp.json()
    assert body["signal"] in ("BUY", "SELL", "NEUTRAL")
    assert 0.0 <= body["confidence"] <= 1.0

@pytest.mark.asyncio
async def test_breakdown_keys(async_client):
    resp = await async_client.get("/api/v1/technical/signals/AAPL")
    assert set(resp.json()["breakdown"].keys()) == {"rsi", "macd", "bollinger"}