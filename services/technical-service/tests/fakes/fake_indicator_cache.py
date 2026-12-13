from __future__ import annotations

from typing import Any

from app.infrastructure.cache.indicator_cache import IndicatorCache


class FakeIndicatorCache:
    def __init__(self) -> None:
        self._store: dict[str, Any] = {}

    async def get(self, key: str) -> Any | None:
        return self._store.get(key)

    async def set(self, key: str, value: Any) -> None:
        self._store[key] = value

    async def delete(self, key: str) -> None:
        self._store.pop(key, None)

    make_indicators_key = staticmethod(IndicatorCache.make_indicators_key)
    make_signals_key    = staticmethod(IndicatorCache.make_signals_key)
    make_patterns_key   = staticmethod(IndicatorCache.make_patterns_key)

    def is_empty(self) -> bool:
        return len(self._store) == 0