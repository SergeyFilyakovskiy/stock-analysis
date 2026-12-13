import pytest


@pytest.mark.asyncio
async def test_get_ohlcv(client, populated_repo):
    response = await client.get(
        "/api/v1/market/securities/AAPL/ohlcv",
        params={
            "from": "2024-01-01T00:00:00",
            "to":   "2024-01-02T00:00:00",
            "interval": "1h",
        },
    )
    assert response.status_code == 200
    data = response.json()
    assert data["ticker"] == "AAPL"
    assert len(data["bars"]) == 1


@pytest.mark.asyncio
async def test_get_history(client, populated_repo):
    response = await client.get(
        "/api/v1/market/securities/AAPL/history",
        params={
            "from": "2024-01-01T00:00:00",
            "to":   "2024-01-02T00:00:00",
        },
    )
    assert response.status_code == 200
    assert len(response.json()) == 1