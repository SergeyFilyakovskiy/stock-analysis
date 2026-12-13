from uuid import UUID

from app.domain.entities import Position
from app.domain.interfaces.i_position_repo import IPositionRepo


class FakePositionRepo(IPositionRepo):
    def __init__(self) -> None:
        self._store: list[Position] = []

    async def get_by_portfolio(self, portfolio_id: UUID) -> list[Position]:
        return [p for p in self._store if p.portfolio_id == portfolio_id]

    async def save(self, position: Position) -> None:
        for i, p in enumerate(self._store):
            if p.portfolio_id == position.portfolio_id and p.ticker == position.ticker:
                self._store[i] = position
                return
        self._store.append(position)

    async def delete_by_portfolio(self, portfolio_id: UUID) -> None:
        self._store = [p for p in self._store if p.portfolio_id != portfolio_id]