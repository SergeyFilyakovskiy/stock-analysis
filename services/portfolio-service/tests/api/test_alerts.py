import pytest
from uuid import uuid4
from unittest.mock import AsyncMock


@pytest.mark.asyncio
async def test_list_alerts_empty(client, mock_uow):
    mock_uow.alerts.get_by_user = AsyncMock(return_value=[])
    response = await client.get("/api/v1/portfolio/alerts")
    assert response.status_code == 200
    assert response.json() == []


@pytest.mark.asyncio
async def test_create_alert_portfolio_not_found(client, mock_uow):
    mock_uow.portfolios.get_by_id = AsyncMock(return_value=None)
    response = await client.post(
        "/api/v1/portfolio/alerts",
        json={
            "portfolio_id": str(uuid4()),
            "ticker": "AAPL",
            "condition": "ABOVE",
            "target_price": "200.00",
            "currency": "USD",
        },
    )
    assert response.status_code == 404


@pytest.mark.asyncio
async def test_create_alert_invalid_condition(client):
    response = await client.post(
        "/api/v1/portfolio/alerts",
        json={
            "portfolio_id": str(uuid4()),
            "ticker": "AAPL",
            "condition": "EQUAL",   # невалидное условие
            "target_price": "200.00",
        },
    )
    assert response.status_code == 422