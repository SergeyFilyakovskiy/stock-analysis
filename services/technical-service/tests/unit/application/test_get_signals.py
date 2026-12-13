import pytest
from app.application.queries.get_signals import GetSignalsQuery
from app.domain.value_objects import SignalType
from tests.fakes.fake_grpc_client import FakeMarketServiceClient
from tests.fakes.fake_indicator_cache import FakeIndicatorCache


@pytest.fixture
def cache():  return FakeIndicatorCache()
@pytest.fixture
def client(): return FakeMarketServiceClient("AAPL", 100)


@pytest.mark.asyncio
async def test_signal_valid_enum(cache, client):
    dto = await GetSignalsQuery(cache, client).execute("AAPL", "1d")
    assert dto.signal in list(SignalType)

@pytest.mark.asyncio
async def test_confidence_in_range(cache, client):
    dto = await GetSignalsQuery(cache, client).execute("AAPL", "1d")
    assert 0.0 <= dto.confidence <= 1.0

@pytest.mark.asyncio
async def test_breakdown_has_all_indicators(cache, client):
    dto = await GetSignalsQuery(cache, client).execute("AAPL", "1d")
    assert set(dto.breakdown.keys()) == {"rsi", "macd", "bollinger"}

@pytest.mark.asyncio
async def test_result_is_cached(cache, client):
    await GetSignalsQuery(cache, client).execute("AAPL", "1d")
    assert not cache.is_empty()