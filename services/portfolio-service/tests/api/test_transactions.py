import pytest
from decimal import Decimal
from uuid import uuid4
from unittest.mock import AsyncMock

from app.domain.entities import Portfolio


@pytest.mark.asyncio
async def test_add_transaction_portfolio_not_found(client, mock_uow):
    mock_uow.portfolios.get_by_id = AsyncMock(return_value=None)

    response = await client.post(
        f"/api/v1/portfolio/portfolios/{uuid4()}/transactions",
        json={
            "ticker": "AAPL",
            "transaction_type": "BUY",
            "price": "150.00",
            "quantity": "10",
            "currency": "USD",
        },
    )
    assert response.status_code == 404


@pytest.mark.asyncio
async def test_add_transaction_invalid_type(client):
    response = await client.post(
        f"/api/v1/portfolio/portfolios/{uuid4()}/transactions",
        json={
            "ticker": "AAPL",
            "transaction_type": "HOLD",   # невалидный тип
            "price": "150.00",
            "quantity": "10",
        },
    )
    assert response.status_code == 422


@pytest.mark.asyncio
async def test_add_transaction_negative_price(client):
    response = await client.post(
        f"/api/v1/portfolio/portfolios/{uuid4()}/transactions",
        json={
            "ticker": "AAPL",
            "transaction_type": "BUY",
            "price": "-50",
            "quantity": "10",
        },
    )
    assert response.status_code == 422