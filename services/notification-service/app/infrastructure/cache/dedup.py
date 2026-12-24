"""Персистентная дедупликация событий в Redis (переживает рестарты сервиса)."""

import logging

import redis.asyncio as aioredis

from app.core.config import settings

logger = logging.getLogger(__name__)

_DEDUP_TTL_SECONDS = 86400

_client: aioredis.Redis | None = None


def get_redis() -> aioredis.Redis:
    global _client
    if _client is None:
        _client = aioredis.from_url(settings.redis_url, decode_responses=True)
    return _client


async def close_redis() -> None:
    global _client
    if _client is not None:
        await _client.aclose()
        _client = None


async def is_duplicate(scope: str, msg_id: str) -> bool:
    """True, если сообщение уже обрабатывалось. При недоступности Redis — fail-open."""
    if not msg_id:
        return False
    try:
        added = await get_redis().set(
            f"notif:dedup:{scope}:{msg_id}", "1", nx=True, ex=_DEDUP_TTL_SECONDS
        )
        return not added
    except Exception:
        logger.exception("Dedup Redis unavailable, delivering message %s", msg_id)
        return False
