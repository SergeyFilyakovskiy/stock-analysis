import pytest
from uuid import uuid4
from unittest.mock import AsyncMock

from app.domain.entities import Portfolio
from app.infrastructure.db.models import PortfolioModel
from datetime import datetime, timezone


@pytest.mark.asyncio
async def test_create_portfolio_returns_201(client, mock_uow, mock_session, mock_user_id):
    from app.application.queries.get_portfolio import GetPortfolioHandler
    from app.application.dto import PortfolioDTO

    mock_uow.portfolios.save = AsyncMock()
    mock_uow.commit_with_events = AsyncMock()

    # mock GET after create
    mock_session.get = AsyncMock(return_value=PortfolioModel(
        id=uuid4(), user_id=mock_user_id,
        name="Test", currency="USD",
        version=0, created_at=datetime.now(timezone.utc)
    ))

    response = await client.post(
        "/api/v1/portfolio/portfolios",
        json={"name": "My Portfolio", "currency": "USD"},
    )
    assert response.status_code == 201


@pytest.mark.asyncio
async def test_get_portfolio_not_found(client, mock_session):
    mock_session.get = AsyncMock(return_value=None)
    response = await client.get(f"/api/v1/portfolio/portfolios/{uuid4()}")
    assert response.status_code == 404


@pytest.mark.asyncio
async def test_delete_portfolio_not_found(client, mock_uow):
    mock_uow.portfolios.get_by_id = AsyncMock(return_value=None)
    response = await client.delete(f"/api/v1/portfolio/portfolios/{uuid4()}")
    assert response.status_code == 404