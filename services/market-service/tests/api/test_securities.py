import pytest


@pytest.mark.asyncio
async def test_get_security(client, populated_repo):
    response = await client.get("/api/v1/market/securities/AAPL")
    assert response.status_code == 200
    data = response.json()
    assert data["ticker"] == "AAPL"
    assert data["name"] == "Apple Inc."


@pytest.mark.asyncio
async def test_get_security_not_found(client):
    response = await client.get("/api/v1/market/securities/UNKNOWN")
    assert response.status_code == 404


@pytest.mark.asyncio
async def test_search_securities(client, populated_repo):
    response = await client.get("/api/v1/market/securities?q=Apple")
    assert response.status_code == 200
    data = response.json()
    assert data["total"] == 1
    assert data["items"][0]["ticker"] == "AAPL"


@pytest.mark.asyncio
async def test_get_last_price(client, populated_repo, fake_primary):
    from decimal import Decimal
    fake_primary.prices["AAPL"] = Decimal("175.00")

    response = await client.get("/api/v1/market/securities/AAPL/price")
    assert response.status_code == 200
    assert response.json()["price"] == "175.00"