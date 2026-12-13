from decimal import Decimal
from datetime import datetime, date

from app.domain.entities import Security, PriceBar, Dividend, MarketIndex


def test_security_defaults():
    s = Security(ticker="AAPL", name="Apple Inc.")
    assert s.is_active is True
    assert s.exchange is None


def test_price_bar_fields():
    bar = PriceBar(
        time=datetime(2024, 1, 1, 10, 0),
        ticker="AAPL",
        close=Decimal("150.00"),
    )
    assert bar.ticker == "AAPL"
    assert bar.close == Decimal("150.00")
    assert bar.open is None


def test_dividend_default_currency():
    d = Dividend(
        ticker="AAPL",
        ex_date=date(2024, 3, 1),
        amount=Decimal("0.24"),
    )
    assert d.currency == "USD"


def test_market_index_defaults():
    idx = MarketIndex(index_code="SPX", name="S&P 500")
    assert idx.is_active is True
    assert idx.description is None