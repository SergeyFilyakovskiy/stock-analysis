import pytest
from decimal import Decimal
from datetime import date

from app.domain.entities import Security, Dividend
from app.domain.exceptions import TickerNotFoundError
from app.application.queries.get_dividends import GetDividendsQuery, GetDividendsHandler


@pytest.fixture
def handler(fake_repo):
    return GetDividendsHandler(repo=fake_repo)


@pytest.mark.asyncio
async def test_returns_dividends(handler, fake_repo):
    fake_repo.securities["AAPL"] = Security(ticker="AAPL", name="Apple Inc.")
    fake_repo.dividends.append(Dividend(
        ticker="AAPL",
        ex_date=date(2024, 3, 1),
        amount=Decimal("0.24"),
    ))

    result = await handler.handle(GetDividendsQuery(ticker="AAPL"))
    assert len(result) == 1
    assert result[0].amount == Decimal("0.24")


@pytest.mark.asyncio
async def test_raises_if_ticker_not_found(handler):
    with pytest.raises(TickerNotFoundError):
        await handler.handle(GetDividendsQuery(ticker="UNKNOWN"))


@pytest.mark.asyncio
async def test_filters_by_date(handler, fake_repo):
    fake_repo.securities["AAPL"] = Security(ticker="AAPL", name="Apple Inc.")
    fake_repo.dividends += [
        Dividend(ticker="AAPL", ex_date=date(2024, 1, 1), amount=Decimal("0.20")),
        Dividend(ticker="AAPL", ex_date=date(2024, 6, 1), amount=Decimal("0.24")),
    ]

    result = await handler.handle(GetDividendsQuery(
        ticker="AAPL",
        from_date="2024-03-01",
    ))
    assert len(result) == 1
    assert result[0].amount == Decimal("0.240000")