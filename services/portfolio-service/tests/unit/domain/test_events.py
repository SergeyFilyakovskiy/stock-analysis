from decimal import Decimal
from uuid import uuid4

from app.domain.events import AlertTriggered, PortfolioCreated, TransactionAdded


def test_transaction_added_has_event_id():
    e = TransactionAdded(
        portfolio_id=uuid4(),
        ticker="AAPL",
        transaction_type="BUY",
        quantity=Decimal("10"),
        price=Decimal("150"),
    )
    assert e.event_id is not None
    assert e.occurred_at is not None


def test_alert_triggered_fields():
    uid = uuid4()
    e = AlertTriggered(
        alert_id=uuid4(),
        portfolio_id=uuid4(),
        user_id=uid,
        ticker="TSLA",
        condition="ABOVE",
        target_price=Decimal("300"),
        current_price=Decimal("310"),
    )
    assert e.user_id == uid
    assert e.condition == "ABOVE"


def test_portfolio_created_fields():
    pid = uuid4()
    e = PortfolioCreated(portfolio_id=pid, user_id=uuid4(), name="My Portfolio")
    assert e.portfolio_id == pid
    assert e.name == "My Portfolio"