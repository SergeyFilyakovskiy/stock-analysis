from uuid import UUID

from app.domain.entities import PriceAlert
from app.domain.interfaces.i_alert_repo import IAlertRepo


class FakeAlertRepo(IAlertRepo):
    def __init__(self) -> None:
        self._store: dict[UUID, PriceAlert] = {}

    async def save(self, alert: PriceAlert) -> None:
        self._store[alert.id] = alert

    async def get_by_user(self, user_id: UUID) -> list[PriceAlert]:
        return [a for a in self._store.values() if a.user_id == user_id]

    async def get_active_by_ticker(self, ticker: str) -> list[PriceAlert]:
        return [
            a for a in self._store.values()
            if str(a.ticker) == ticker.upper() and a.is_active
        ]

    async def delete(self, alert_id: UUID) -> None:
        self._store.pop(alert_id, None)

    async def deactivate(self, alert_id: UUID) -> None:
        if alert_id in self._store:
            self._store[alert_id].is_active = False