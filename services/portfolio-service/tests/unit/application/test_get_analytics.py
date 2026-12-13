import pytest
from decimal import Decimal
from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4

from app.application.commands.add_transaction import AddTransactionCommand, AddTransactionHandler
from app.domain.entities import Portfolio
from app.domain.exceptions import InsufficientPosition, PortfolioNotFound, PortfolioAccessDenied
from tests.fakes.fake_pnl_cache import FakePnlCache


def make_uow(portfolio: Portfolio | None):
    uow = MagicMock()
    uow.portfolios.get_by_id = AsyncMock(return_value=portfolio)
    uow.positions.get_by_portfolio = AsyncMock(return_value=[])
    uow.positions.save = AsyncMock()
    uow.transactions.save = AsyncMock()
    uow.commit_with_events = AsyncMock()
    return uow


@pytest.mark.asyncio
async def test_add_buy_transaction_succeeds():
    user_id = uuid4()
    portfolio = Portfolio(id=uuid4(), user_id=user_id, name="Test", currency="USD")
    uow = make_uow(portfolio)
    cache = FakePnlCache()

    handler = AddTransactionHandler(uow, cache)
    tx_id = await handler.handle(
        AddTransactionCommand(
            portfolio_id=portfolio.id,
            user_id=user_id,
            ticker="AAPL",
            transaction_type="BUY",
            price=Decimal("150"),
            quantity=Decimal("10"),
        )
    )

    assert tx_id is not None
    uow.transactions.save.assert_called_once()
    assert portfolio.id in cache.invalidated


@pytest.mark.asyncio
async def test_add_transaction_portfolio_not_found():
    uow = make_uow(None)
    cache = FakePnlCache()

    handler = AddTransactionHandler(uow, cache)
    with pytest.raises(PortfolioNotFound):
        await handler.handle(
            AddTransactionCommand(
                portfolio_id=uuid4(),
                user_id=uuid4(),
                ticker="AAPL",
                transaction_type="BUY",
                price=Decimal("150"),
                quantity=Decimal("10"),
            )
        )


@pytest.mark.asyncio
async def test_add_transaction_access_denied():
    portfolio = Portfolio(id=uuid4(), user_id=uuid4(), name="Test", currency="USD")
    uow = make_uow(portfolio)
    cache = FakePnlCache()

    handler = AddTransactionHandler(uow, cache)
    with pytest.raises(PortfolioAccessDenied):
        await handler.handle(
            AddTransactionCommand(
                portfolio_id=portfolio.id,
                user_id=uuid4(),          # другой user
                ticker="AAPL",
                transaction_type="BUY",
                price=Decimal("150"),
                quantity=Decimal("10"),
            )
        )


@pytest.mark.asyncio
async def test_sell_without_position_raises():
    user_id = uuid4()
    portfolio = Portfolio(id=uuid4(), user_id=user_id, name="Test", currency="USD")
    uow = make_uow(portfolio)
    cache = FakePnlCache()

    handler = AddTransactionHandler(uow, cache)
    with pytest.raises(InsufficientPosition):
        await handler.handle(
            AddTransactionCommand(
                portfolio_id=portfolio.id,
                user_id=user_id,
                ticker="TSLA",
                transaction_type="SELL",
                price=Decimal("200"),
                quantity=Decimal("5"),
            )
        )