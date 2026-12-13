import pytest
from decimal import Decimal
from datetime import datetime

from app.domain.entities import Security, PriceBar
from app.domain.exceptions import TickerNotFoundError
from app.application.queries.get_ohlcv import GetOHLCVQuery, GetOHLCVHandler


@pytest.fixture
def handler(fake_repo):
    return GetOHLCVHandler(repo=fake_repo)


@pytest.mark.asyncio
async def test_returns_ohlcv_bars(handler, fake_repo):
    fake_repo.securities["AAPL"] = Security(ticker="AAPL", name="Apple Inc.")
    fake_repo.price_bars.append(PriceBar(
        time=datetime(2024, 1, 1, 10, 0),
        ticker="AAPL",
        open=Decimal("150.00"),
        high=Decimal("155.00"),
        low=Decimal("149.00"),
        close=Decimal("153.00"),
        volume=1000,
    ))

    result = await handler.handle(GetOHLCVQuery(
        ticker="AAPL",
        from_dt=datetime(2024, 1, 1),
        to_dt=datetime(2024, 1, 2),
        interval="1h",
    ))

    assert result.ticker == "AAPL"
    assert len(result.bars) == 1
    assert result.bars[0].close == Decimal("153.00")


@pytest.mark.asyncio
async def test_raises_if_ticker_not_found(handler):
    with pytest.raises(TickerNotFoundError):
        await handler.handle(GetOHLCVQuery(
            ticker="UNKNOWN",
            from_dt=datetime(2024, 1, 1),
            to_dt=datetime(2024, 1, 2),
            interval="1h",
        ))