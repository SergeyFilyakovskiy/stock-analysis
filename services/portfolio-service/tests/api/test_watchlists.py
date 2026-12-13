import pytest
from uuid import uuid4
from unittest.mock import AsyncMock


@pytest.mark.asyncio
async def test_list_watchlists_empty(client, mock_session):
    execute_result = __import__("unittest.mock", fromlist=["MagicMock"]).MagicMock()
    execute_result.scalars.return_value.all.return_value = []
    mock_session.execute = AsyncMock(return_value=execute_result)

    response = await client.get("/api/v1/portfolio/watchlists")
    assert response.status_code == 200
    assert response.json() == []


@pytest.mark.asyncio
async def test_get_watchlist_not_found(client, mock_session):
    mock_session.get = AsyncMock(return_value=None)
    response = await client.get(f"/api/v1/portfolio/watchlists/{uuid4()}")
    assert response.status_code == 404


@pytest.mark.asyncio
async def test_delete_watchlist_not_found(client, mock_session):
    mock_session.get = AsyncMock(return_value=None)
    response = await client.delete(f"/api/v1/portfolio/watchlists/{uuid4()}")
    assert response.status_code == 404


@pytest.mark.asyncio
async def test_add_item_invalid_ticker(client):
    response = await client.post(
        f"/api/v1/portfolio/watchlists/{uuid4()}/items",
        json={"ticker": ""},   # пустой тикер
    )
    assert response.status_code == 422