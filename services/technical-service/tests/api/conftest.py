import pytest
from httpx import AsyncClient, ASGITransport

from app.main import app
from app.core.dependencies import get_indicator_cache, get_market_client
from tests.fakes.fake_indicator_cache import FakeIndicatorCache
from tests.fakes.fake_grpc_client import FakeMarketServiceClient


@pytest.fixture
def fake_cache():  return FakeIndicatorCache()

@pytest.fixture
def fake_client(): return FakeMarketServiceClient("AAPL", 100)


@pytest.fixture
async def async_client(fake_cache, fake_client):
    app.dependency_overrides[get_indicator_cache] = lambda: fake_cache
    app.dependency_overrides[get_market_client]   = lambda: fake_client

    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as client:
        yield client

    app.dependency_overrides.clear()