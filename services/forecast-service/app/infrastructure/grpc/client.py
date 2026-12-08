from datetime import datetime, timedelta, timezone
from decimal import Decimal

import grpc

from app.core.config import settings
from app.domain.entities import OHLCVBar
from app.domain.exceptions import MarketServiceError
from app.infrastructure.grpc.generated import market_pb2, market_pb2_grpc


class MarketServiceClient:
    def __init__(self) -> None:
        self.address = f"{settings.MARKET_SERVICE_HOST}:{settings.MARKET_SERVICE_PORT}"

    async def get_daily_history(self, ticker: str, years: int = 4) -> list[OHLCVBar]:
        to_date = datetime.now(timezone.utc)
        from_date = to_date - timedelta(days=365 * years)
        channel = grpc.aio.insecure_channel(self.address)
        try:
            response = await market_pb2_grpc.MarketServiceStub(channel).GetOHLCV(
                market_pb2.OHLCVRequest(
                    ticker=ticker,
                    from_dt=from_date.isoformat(),
                    to_dt=to_date.isoformat(),
                    interval="1d",
                ),
                timeout=settings.GRPC_TIMEOUT,
            )
            return [
                OHLCVBar(
                    timestamp=datetime.fromisoformat(bar.time.replace("Z", "+00:00")).date(),
                    open=Decimal(bar.open),
                    high=Decimal(bar.high),
                    low=Decimal(bar.low),
                    close=Decimal(bar.close),
                    volume=int(bar.volume),
                )
                for bar in response.bars
            ]
        except grpc.RpcError as error:
            raise MarketServiceError("GetOHLCV", f"{error.code()}: {error.details()}") from error
        finally:
            await channel.close()
