import pytest
from decimal import Decimal
from uuid import uuid4

from app.domain.entities import Portfolio
from app.domain.exceptions import InsufficientPosition
from app.domain.value_objects import Money, Quantity, Ticker


def make_portfolio() -> Portfolio:
    return Portfolio(
        id=uuid4(),
        user_id=uuid4(),
        name="Test",
        currency="USD",
    )


def test_buy_creates_position():
    p = make_portfolio()
    p.apply_buy(Ticker("AAPL"), Quantity(Decimal("10")), Money(Decimal("150")), uuid4())
    assert len(p.positions) == 1
    assert str(p.positions[0].ticker) == "AAPL"
    assert p.positions[0].quantity.value == Decimal("10")
    assert p.positions[0].avg_price.amount == Decimal("150")


def test_buy_twice_recalculates_avg_price():
    p = make_portfolio()
    p.apply_buy(Ticker("AAPL"), Quantity(Decimal("10")), Money(Decimal("100")), uuid4())
    p.apply_buy(Ticker("AAPL"), Quantity(Decimal("10")), Money(Decimal("200")), uuid4())
    pos = p.positions[0]
    assert pos.quantity.value == Decimal("20")
    assert pos.avg_price.amount == Decimal("150")


def test_sell_reduces_quantity():
    p = make_portfolio()
    p.apply_buy(Ticker("AAPL"), Quantity(Decimal("10")), Money(Decimal("100")), uuid4())
    p.apply_sell(Ticker("AAPL"), Quantity(Decimal("4")), Money(Decimal("120")), uuid4())
    assert p.positions[0].quantity.value == Decimal("6")


def test_sell_full_position_resets_avg_price():
    p = make_portfolio()
    p.apply_buy(Ticker("AAPL"), Quantity(Decimal("10")), Money(Decimal("100")), uuid4())
    p.apply_sell(Ticker("AAPL"), Quantity(Decimal("10")), Money(Decimal("120")), uuid4())
    pos = p.positions[0]
    assert pos.quantity.value == Decimal("0")
    assert pos.avg_price.amount == Decimal("0")


def test_sell_more_than_owned_raises():
    p = make_portfolio()
    p.apply_buy(Ticker("AAPL"), Quantity(Decimal("5")), Money(Decimal("100")), uuid4())
    with pytest.raises(InsufficientPosition):
        p.apply_sell(Ticker("AAPL"), Quantity(Decimal("10")), Money(Decimal("120")), uuid4())


def test_sell_nonexistent_ticker_raises():
    p = make_portfolio()
    with pytest.raises(InsufficientPosition):
        p.apply_sell(Ticker("TSLA"), Quantity(Decimal("1")), Money(Decimal("200")), uuid4())


def test_buy_emits_transaction_added_event():
    p = make_portfolio()
    p.apply_buy(Ticker("AAPL"), Quantity(Decimal("5")), Money(Decimal("100")), uuid4())
    events = p.collect_events()
    assert len(events) == 1
    assert events[0].__class__.__name__ == "TransactionAdded"


def test_collect_events_clears_queue():
    p = make_portfolio()
    p.apply_buy(Ticker("AAPL"), Quantity(Decimal("5")), Money(Decimal("100")), uuid4())
    p.collect_events()
    assert p.collect_events() == []