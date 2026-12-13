import pytest
from decimal import Decimal

from app.domain.entities import Security
from app.domain.exceptions import TickerNotFoundError
from app.application.queries.get_last_price import GetLastPriceQuery, GetLastPriceHandler


@pytest.fixture
def handler(fake_repo, fake_cache, fake_facade):
    return GetLastPriceHandler(repo=fake_repo, cache=fake_cache, facade=fake_facade)


@pytest.mark.asyncio
async def test_returns_price_from_facade(handler, fake_repo, fake_primary):
    fake_repo.securities["AAPL"] = Security(ticker="AAPL", name="Apple Inc.")
    fake_primary.prices["AAPL"] = Decimal("175.00")

    result = await handler.handle(GetLastPriceQuery(ticker="AAPL"))
    assert result == Decimal("175.00")


@pytest.mark.asyncio
async def test_returns_cached_price(handler, fake_repo, fake_cache):
    fake_repo.securities["AAPL"] = Security(ticker="AAPL", name="Apple Inc.")
    await fake_cache.set("AAPL", Decimal("180.00"))

    result = await handler.handle(GetLastPriceQuery(ticker="AAPL"))
    assert result == Decimal("180.00")


@pytest.mark.asyncio
async def test_raises_if_ticker_not_found(handler):
    with pytest.raises(TickerNotFoundError):
        await handler.handle(GetLastPriceQuery(ticker="UNKNOWN"))


@pytest.mark.asyncio
async def test_fallback_when_primary_fails(handler, fake_repo, fake_primary, fake_fallback):
    fake_repo.securities["AAPL"] = Security(ticker="AAPL", name="Apple Inc.")
    fake_primary.should_fail = True
    fake_fallback.prices["AAPL"] = Decimal("174.00")

    result = await handler.handle(GetLastPriceQuery(ticker="AAPL"))
    assert result == Decimal("174.00")