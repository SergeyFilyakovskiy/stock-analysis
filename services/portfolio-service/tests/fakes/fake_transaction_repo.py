from uuid import UUID

from app.domain.entities import Transaction
from app.domain.interfaces.i_transaction_repo import ITransactionRepo


class FakeTransactionRepo(ITransactionRepo):
    def __init__(self) -> None:
        self._store: list[Transaction] = []

    async def save(self, transaction: Transaction) -> None:
        self._store.append(transaction)

    async def get_by_portfolio(
        self, portfolio_id: UUID, limit: int = 50, offset: int = 0
    ) -> list[Transaction]:
        txs = [t for t in self._store if t.portfolio_id == portfolio_id]
        return txs[offset : offset + limit]