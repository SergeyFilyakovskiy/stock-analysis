import pytest
import pytest_asyncio
from decimal import Decimal
from datetime import datetime, date
from httpx import AsyncClient, ASGITransport

from app.main import app
from app.core.dependencies import (
    get_repo,
    get_price_cache,
    get_facade,
    get_market_data_service,
)
from app.application.services.market_data_service import MarketDataService
from app.application.commands.ingest_price_data import IngestPriceDataHandler
from app.application.queries.get_dividends import GetDividendsHandler
from app.application.queries.get_last_price import GetLastPriceHandler
from app.application.queries.get_market_overview import GetMarketOverviewHandler
from app.application.queries.get_ohlcv import GetOHLCVHandler
from app.application.queries.search_securities import SearchSecuritiesHandler
from tests.fakes.fake_market_repo import FakeMarketRepository
from tests.fakes.fake_market_data_provider import FakeMarketDataProvider
from tests.fakes.fake_price_cache import FakePriceCache
from tests.fakes.fake_publisher import FakeMarketEventPublisher


@pytest.fixture
def fake_repo():
    return FakeMarketRepository()


@pytest.fixture
def fake_cache():
    return FakePriceCache()


@pytest.fixture
def fake_primary():
    return FakeMarketDataProvider(name="fake_primary")


@pytest.fixture
def fake_fallback():
    return FakeMarketDataProvider(name="fake_fallback")


@pytest.fixture
def fake_publisher():
    return FakeMarketEventPublisher()


@pytest.fixture
def fake_facade(fake_cache, fake_primary, fake_fallback):
    from app.infrastructure.external.facade import MarketDataFacade
    return MarketDataFacade(
        cache=fake_cache,
        primary=fake_primary,
        fallback=fake_fallback,
    )


@pytest.fixture
def service(fake_repo, fake_cache, fake_facade, fake_publisher):
    return MarketDataService(
        get_last_price_handler=GetLastPriceHandler(
            repo=fake_repo, cache=fake_cache, facade=fake_facade
        ),
        get_ohlcv_handler=GetOHLCVHandler(repo=fake_repo),
        search_securities_handler=SearchSecuritiesHandler(repo=fake_repo),
        get_market_overview_handler=GetMarketOverviewHandler(
            repo=fake_repo, facade=fake_facade
        ),
        get_dividends_handler=GetDividendsHandler(repo=fake_repo),
        ingest_handler=IngestPriceDataHandler(
            repo=fake_repo, facade=fake_facade, publisher=fake_publisher
        ),
    )


@pytest_asyncio.fixture
async def client(service):
    app.dependency_overrides[get_market_data_service] = lambda: service
    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test",
    ) as ac:
        yield ac
    app.dependency_overrides.clear()