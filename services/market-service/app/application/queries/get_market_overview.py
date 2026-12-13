import asyncio
from dataclasses import dataclass
from decimal import Decimal
from typing import Optional

from app.application.dto import MarketIndexDto
from app.domain.entities import MarketIndex
from app.domain.exceptions import ProviderUnavailableError
from app.domain.interfaces import IMarketRepository
from app.infrastructure.external.facade import MarketDataFacade


@dataclass(frozen=True)
class GetMarketOverviewQuery:
    pass


def _to_dto(m: MarketIndex, price: Optional[Decimal]) -> MarketIndexDto:
    return MarketIndexDto(
        index_code=m.index_code,
        name=m.name,
        description=m.description,
        is_active=m.is_active,
        price=price,
    )


class GetMarketOverviewHandler:

    def __init__(self, repo: IMarketRepository, facade: MarketDataFacade) -> None:
        self._repo = repo
        self._facade = facade

    async def _get_price(self, index_code: str) -> Optional[Decimal]:
        try:
            return await self._facade.get_index_price(index_code)
        except ProviderUnavailableError:
            # Провайдеры недоступны (индексы вне бесплатных планов) —
            # close последнего сохранённого бара индекса
            return await self._repo.get_last_price(index_code)

    async def handle(self, query: GetMarketOverviewQuery) -> list[MarketIndexDto]:
        indices = await self._repo.get_market_indices()
        prices = await asyncio.gather(
            *(self._get_price(index.index_code) for index in indices)
        )
        return [_to_dto(index, price) for index, price in zip(indices, prices)]