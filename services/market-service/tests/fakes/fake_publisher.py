from datetime import datetime
from decimal import Decimal

from app.infrastructure.messaging.publisher import MarketEventPublisher


class FakeMarketEventPublisher(MarketEventPublisher):

    def __init__(self) -> None:
        self.published: list[dict] = []

    async def connect(self) -> None:
        pass

    async def close(self) -> None:
        pass

    async def publish_price_updated(
        self,
        ticker: str,
        price: Decimal,
        timestamp: datetime,
    ) -> None:
        self.published.append({
            "ticker":    ticker,
            "price":     price,
            "timestamp": timestamp,
        })