import pytest

@pytest.mark.asyncio
async def test_get_patterns_ok(async_client):
    resp = await async_client.get("/api/v1/technical/patterns/AAPL")
    assert resp.status_code == 200
    assert isinstance(resp.json()["patterns"], list)

@pytest.mark.asyncio
async def test_pattern_direction_valid(async_client):
    resp = await async_client.get("/api/v1/technical/patterns/AAPL")
    for p in resp.json()["patterns"]:
        assert p["direction"] in ("BUY", "SELL", "NEUTRAL")