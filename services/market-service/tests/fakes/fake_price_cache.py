from decimal import Decimal
from typing import Optional

from app.infrastructure.cache.price_cache import PriceCache


class FakePriceCache(PriceCache):

    def __init__(self) -> None:
        self._store: dict[str, str] = {}

    def _key(self, ticker: str) -> str:
        return f"price:{ticker.upper()}"

    async def get(self, ticker: str) -> Optional[Decimal]:
        value = self._store.get(self._key(ticker))
        return Decimal(value) if value is not None else None

    async def set(self, ticker: str, price: Decimal, ttl: int = 60) -> None:
        self._store[self._key(ticker)] = str(price)

    async def delete(self, ticker: str) -> None:
        self._store.pop(self._key(ticker), None)

    async def exists(self, ticker: str) -> bool:
        return self._key(ticker) in self._store