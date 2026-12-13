import pytest


@pytest.mark.asyncio
async def test_get_company_returns_200(client):
    response = await client.get("/api/v1/fundamental/companies/AAPL")
    assert response.status_code == 200
    data = response.json()
    assert data["ticker"] == "AAPL"
    assert data["name"] == "Apple Inc."


@pytest.mark.asyncio
async def test_get_company_ticker_case_insensitive(client):
    response = await client.get("/api/v1/fundamental/companies/aapl")
    assert response.status_code == 200
    assert response.json()["ticker"] == "AAPL"


@pytest.mark.asyncio
async def test_get_company_not_found_returns_404(client):
    response = await client.get("/api/v1/fundamental/companies/UNKNOWN")
    assert response.status_code == 404


@pytest.mark.asyncio
async def test_get_metrics_returns_200(client):
    response = await client.get("/api/v1/fundamental/companies/AAPL/metrics")
    assert response.status_code == 200
    data = response.json()
    assert data["ticker"] == "AAPL"
    assert data["pe"] == 29.5


@pytest.mark.asyncio
async def test_get_metrics_not_found_returns_404(client):
    response = await client.get("/api/v1/fundamental/companies/UNKNOWN/metrics")
    assert response.status_code == 404


@pytest.mark.asyncio
async def test_get_reports_returns_list(client):
    response = await client.get("/api/v1/fundamental/companies/AAPL/reports")
    assert response.status_code == 200
    data = response.json()
    assert isinstance(data, list)
    assert len(data) >= 1
    assert data[0]["period"] == "2024"


@pytest.mark.asyncio
async def test_get_reports_filter_by_period_type(client):
    response = await client.get(
        "/api/v1/fundamental/companies/AAPL/reports",
        params={"period_type": "annual"},
    )
    assert response.status_code == 200
    for r in response.json():
        assert r["period_type"] == "annual"


@pytest.mark.asyncio
async def test_get_reports_invalid_period_type_returns_422(client):
    response = await client.get(
        "/api/v1/fundamental/companies/AAPL/reports",
        params={"period_type": "invalid"},
    )
    assert response.status_code == 422