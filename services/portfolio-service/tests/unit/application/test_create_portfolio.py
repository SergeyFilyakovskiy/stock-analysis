import pytest
from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4

from app.application.commands.create_portfolio import CreatePortfolioCommand, CreatePortfolioHandler


@pytest.mark.asyncio
async def test_create_portfolio_returns_uuid():
    uow = MagicMock()
    uow.portfolios = MagicMock()
    uow.portfolios.save = AsyncMock()
    uow.commit_with_events = AsyncMock()

    handler = CreatePortfolioHandler(uow)
    portfolio_id = await handler.handle(
        CreatePortfolioCommand(user_id=uuid4(), name="My Portfolio", currency="USD")
    )

    assert portfolio_id is not None
    uow.portfolios.save.assert_called_once()
    uow.commit_with_events.assert_called_once()


@pytest.mark.asyncio
async def test_create_portfolio_currency_uppercased():
    uow = MagicMock()
    uow.portfolios = MagicMock()
    uow.portfolios.save = AsyncMock()
    uow.commit_with_events = AsyncMock()

    handler = CreatePortfolioHandler(uow)
    await handler.handle(
        CreatePortfolioCommand(user_id=uuid4(), name="Test", currency="usd")
    )

    saved = uow.portfolios.save.call_args[0][0]
    assert saved.currency == "USD"