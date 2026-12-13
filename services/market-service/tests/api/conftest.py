import pytest
from decimal import Decimal
from datetime import datetime, date

from app.domain.entities import Security, PriceBar, Dividend, MarketIndex


@pytest.fixture
def populated_repo(fake_repo):
    fake_repo.securities["AAPL"] = Security(
        ticker="AAPL", name="Apple Inc.", exchange="NASDAQ", sector="Technology"
    )
    fake_repo.price_bars.append(PriceBar(
        time=datetime(2024, 1, 1, 10, 0),
        ticker="AAPL",
        open=Decimal("150.00"),
        high=Decimal("155.00"),
        low=Decimal("149.00"),
        close=Decimal("153.00"),
        volume=1000,
    ))
    fake_repo.dividends.append(Dividend(
        ticker="AAPL",
        ex_date=date(2024, 3, 1),
        amount=Decimal("0.24"),
    ))
    fake_repo.market_indices.append(MarketIndex(
        index_code="SPX", name="S&P 500"
    ))
    return fake_repo