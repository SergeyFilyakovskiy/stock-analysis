import pytest
from decimal import Decimal
from unittest.mock import AsyncMock, MagicMock, patch
import json

from app.infrastructure.messaging.schemas import PriceUpdatedEvent


def make_price_event(ticker="AAPL", price="150.00", event_id="test-id-1"):
    return {
        "event_id": event_id,
        "event": "price.updated",
        "ticker": ticker,
        "price": price,
        "timestamp": "2026-05-06T01:00:00",
        "source": "market-service",
    }


def test_price_event_from_dict():
    data = make_price_event()
    event = PriceUpdatedEvent.from_dict(data)
    assert event.ticker == "AAPL"
    assert event.price == Decimal("150.00")
    assert event.event_id == "test-id-1"


def test_price_event_decimal_precision():
    data = make_price_event(price="189.999999")
    event = PriceUpdatedEvent.from_dict(data)
    assert event.price == Decimal("189.999999")


def test_alert_checker_above_condition():
    from decimal import Decimal
    from unittest.mock import MagicMock
    from app.domain.entities import PriceAlert
    from app.domain.value_objects import Money, Ticker
    from uuid import uuid4
    from datetime import datetime, timezone

    alert = PriceAlert(
        id=uuid4(),
        portfolio_id=uuid4(),
        user_id=uuid4(),
        ticker=Ticker("AAPL"),
        condition="ABOVE",
        target_price=Money(Decimal("200")),
        is_active=True,
        created_at=datetime.now(timezone.utc),
    )
    current_price = Decimal("210")
    hit = alert.condition == "ABOVE" and current_price >= alert.target_price.amount
    assert hit is True


def test_alert_checker_below_condition_not_triggered():
    from decimal import Decimal
    from app.domain.entities import PriceAlert
    from app.domain.value_objects import Money, Ticker
    from uuid import uuid4
    from datetime import datetime, timezone

    alert = PriceAlert(
        id=uuid4(),
        portfolio_id=uuid4(),
        user_id=uuid4(),
        ticker=Ticker("AAPL"),
        condition="BELOW",
        target_price=Money(Decimal("100")),
        is_active=True,
        created_at=datetime.now(timezone.utc),
    )
    current_price = Decimal("110")
    hit = alert.condition == "BELOW" and current_price <= alert.target_price.amount
    assert hit is False