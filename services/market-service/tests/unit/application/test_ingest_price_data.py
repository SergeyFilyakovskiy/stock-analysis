import pytest
from decimal import Decimal
from datetime import datetime

from app.domain.entities import Security
from app.application.commands.ingest_price_data import (
    IngestPriceDataCommand,
    IngestPriceDataHandler,
)


@pytest.fixture
def handler(fake_repo, fake_facade, fake_publisher):
    return IngestPriceDataHandler(
        repo=fake_repo,
        facade=fake_facade,
        publisher=fake_publisher,
    )


@pytest.mark.asyncio
async def test_saves_bars_and_publishes(handler, fake_repo, fake_primary, fake_publisher):
    from app.domain.entities import PriceBar
    fake_repo.securities["AAPL"] = Security(ticker="AAPL", name="Apple Inc.")
    fake_primary.bars["AAPL"] = [
        PriceBar(
            time=datetime(2024, 1, 1, 10, 0),
            ticker="AAPL",
            close=Decimal("150.00"),
        )
    ]

    await handler.handle(IngestPriceDataCommand(
        ticker="AAPL",
        from_dt=datetime(2024, 1, 1),
        to_dt=datetime(2024, 1, 2),
    ))

    assert len(fake_repo.price_bars) == 1
    assert len(fake_publisher.published) == 1
    assert fake_publisher.published[0]["ticker"] == "AAPL"


@pytest.mark.asyncio
async def test_does_nothing_if_no_bars(handler, fake_publisher):
    await handler.handle(IngestPriceDataCommand(
        ticker="AAPL",
        from_dt=datetime(2024, 1, 1),
        to_dt=datetime(2024, 1, 2),
    ))

    assert len(fake_publisher.published) == 0