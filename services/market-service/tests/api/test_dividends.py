import pytest


@pytest.mark.asyncio
async def test_get_dividends(client, populated_repo):
    response = await client.get("/api/v1/market/securities/AAPL/dividends")
    assert response.status_code == 200
    data = response.json()
    assert len(data) == 1
    assert data[0]["amount"] == "0.24"


@pytest.mark.asyncio
async def test_get_dividends_not_found(client):
    response = await client.get("/api/v1/market/securities/UNKNOWN/dividends")
    assert response.status_code == 404