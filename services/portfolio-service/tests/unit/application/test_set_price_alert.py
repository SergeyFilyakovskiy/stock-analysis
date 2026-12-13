import pytest
from decimal import Decimal
from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4

from app.application.commands.set_price_alert import SetPriceAlertCommand, SetPriceAlertHandler
from app.domain.entities import Portfolio
from app.domain.exceptions import PortfolioAccessDenied, PortfolioNotFound


@pytest.mark.asyncio
async def test_set_alert_succeeds():
    user_id = uuid4()
    portfolio = Portfolio(id=uuid4(), user_id=user_id, name="Test", currency="USD")

    uow = MagicMock()
    uow.portfolios.get_by_id = AsyncMock(return_value=portfolio)
    uow.alerts.save = AsyncMock()
    uow.commit_with_events = AsyncMock()

    handler = SetPriceAlertHandler(uow)
    alert_id = await handler.handle(
        SetPriceAlertCommand(
            portfolio_id=portfolio.id,
            user_id=user_id,
            ticker="AAPL",
            condition="ABOVE",
            target_price=Decimal("200"),
        )
    )

    assert alert_id is not None
    uow.alerts.save.assert_called_once()


@pytest.mark.asyncio
async def test_set_alert_portfolio_not_found():
    uow = MagicMock()
    uow.portfolios.get_by_id = AsyncMock(return_value=None)

    handler = SetPriceAlertHandler(uow)
    with pytest.raises(PortfolioNotFound):
        await handler.handle(
            SetPriceAlertCommand(
                portfolio_id=uuid4(),
                user_id=uuid4(),
                ticker="AAPL",
                condition="ABOVE",
                target_price=Decimal("200"),
            )
        )


@pytest.mark.asyncio
async def test_set_alert_access_denied():
    portfolio = Portfolio(id=uuid4(), user_id=uuid4(), name="Test", currency="USD")
    uow = MagicMock()
    uow.portfolios.get_by_id = AsyncMock(return_value=portfolio)

    handler = SetPriceAlertHandler(uow)
    with pytest.raises(PortfolioAccessDenied):
        await handler.handle(
            SetPriceAlertCommand(
                portfolio_id=portfolio.id,
                user_id=uuid4(),   # другой user
                ticker="AAPL",
                condition="ABOVE",
                target_price=Decimal("200"),
            )
        )