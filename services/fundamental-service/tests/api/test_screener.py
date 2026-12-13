import pytest


@pytest.mark.asyncio
async def test_screener_returns_200(client):
    response = await client.get("/api/v1/fundamental/screener")
    assert response.status_code == 200
    data = response.json()
    assert "items" in data
    assert "total" in data
    assert isinstance(data["items"], list)


@pytest.mark.asyncio
async def test_screener_pe_max_filter(client):
    response = await client.get(
        "/api/v1/fundamental/screener",
        params={"pe_max": 30.0},
    )
    assert response.status_code == 200
    for item in response.json()["items"]:
        if item["pe"] is not None:
            assert item["pe"] <= 30.0


@pytest.mark.asyncio
async def test_screener_roe_min_filter(client):
    response = await client.get(
        "/api/v1/fundamental/screener",
        params={"roe_min": 0.5},
    )
    assert response.status_code == 200
    for item in response.json()["items"]:
        if item["roe"] is not None:
            assert item["roe"] >= 0.5


@pytest.mark.asyncio
async def test_screener_pagination(client):
    response = await client.get(
        "/api/v1/fundamental/screener",
        params={"limit": 1, "offset": 0},
    )
    assert response.status_code == 200
    data = response.json()
    assert len(data["items"]) <= 1
    assert data["limit"] == 1


@pytest.mark.asyncio
async def test_screener_invalid_limit_returns_422(client):
    response = await client.get(
        "/api/v1/fundamental/screener",
        params={"limit": 999},
    )
    assert response.status_code == 422


@pytest.mark.asyncio
async def test_screener_negative_pe_returns_422(client):
    response = await client.get(
        "/api/v1/fundamental/screener",
        params={"pe_max": -1},
    )
    assert response.status_code == 422