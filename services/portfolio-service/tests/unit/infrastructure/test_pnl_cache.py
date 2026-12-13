import pytest
from decimal import Decimal
from uuid import uuid4

from tests.fakes.fake_pnl_cache import FakePnlCache


@pytest.mark.asyncio
async def test_set_and_get():
    cache = FakePnlCache()
    pid = uuid4()
    await cache.set(pid, {"total": Decimal("100")})
    result = await cache.get(pid)
    assert result == {"total": Decimal("100")}


@pytest.mark.asyncio
async def test_invalidate_removes_entry():
    cache = FakePnlCache()
    pid = uuid4()
    await cache.set(pid, {"total": Decimal("100")})
    await cache.invalidate(pid)
    assert await cache.get(pid) is None
    assert pid in cache.invalidated


@pytest.mark.asyncio
async def test_get_prices_batch():
    cache = FakePnlCache(prices={"AAPL": Decimal("180"), "TSLA": Decimal("250")})
    result = await cache.get_prices_batch(["aapl", "tsla", "MSFT"])
    assert result["AAPL"] == Decimal("180")
    assert result["TSLA"] == Decimal("250")
    assert "MSFT" not in result


@pytest.mark.asyncio
async def test_cache_miss_returns_none():
    cache = FakePnlCache()
    assert await cache.get(uuid4()) is None