import pytest
from uuid import uuid4
from unittest.mock import AsyncMock


@pytest.mark.asyncio
async def test_analytics_portfolio_not_found(client, mock_session):
    mock_session.get = AsyncMock(return_value=None)
    response = await client.get(f"/api/v1/portfolio/portfolios/{uuid4()}/analytics")
    assert response.status_code == 404