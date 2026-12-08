from typing import Protocol

from app.domain.entities import OHLCVBar


class IMarketClient(Protocol):
    async def get_daily_history(self, ticker: str, years: int = 4) -> list[OHLCVBar]: ...
