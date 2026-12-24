from unittest.mock import AsyncMock

import pytest

from app.infrastructure.cache import dedup


@pytest.fixture
def fake_redis(monkeypatch):
    client = AsyncMock()
    monkeypatch.setattr(dedup, "get_redis", lambda: client)
    return client


@pytest.mark.asyncio
async def test_first_message_not_duplicate(fake_redis):
    fake_redis.set.return_value = True
    assert await dedup.is_duplicate("alert", "id-1") is False
    fake_redis.set.assert_awaited_once()
    args, kwargs = fake_redis.set.await_args
    assert args[0] == "notif:dedup:alert:id-1"
    assert kwargs["nx"] is True
    assert kwargs["ex"] == dedup._DEDUP_TTL_SECONDS


@pytest.mark.asyncio
async def test_second_message_is_duplicate(fake_redis):
    fake_redis.set.return_value = None
    assert await dedup.is_duplicate("alert", "id-1") is True


@pytest.mark.asyncio
async def test_empty_id_never_duplicate(fake_redis):
    assert await dedup.is_duplicate("alert", "") is False
    fake_redis.set.assert_not_awaited()


@pytest.mark.asyncio
async def test_redis_unavailable_fails_open(fake_redis):
    fake_redis.set.side_effect = ConnectionError("redis down")
    assert await dedup.is_duplicate("alert", "id-1") is False
