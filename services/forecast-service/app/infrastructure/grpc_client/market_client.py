from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal

import grpc

from app.core.config import settings
from app.domain.exceptions import MarketServiceError
from app.infrastructure.grpc_client.generated import market_pb2, market_pb2_grpc

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class OHLCVCandle:
    timestamp: datetime
    open: Decimal
    high: Decimal
    low: Decimal
    close: Decimal
    volume: int


class MarketServiceClient:
    """
    gRPC-клиент для market-service.
    Прямой доступ к market_db не используется — только GetOHLCV/GetLastPrice.
    """

    def __init__(self) -> None:
        self._address = f"{settings.MARKET_SERVICE_HOST}:{settings.MARKET_SERVICE_PORT}"
        self._timeout = settings.GRPC_TIMEOUT

    def _get_stub(self) -> market_pb2_grpc.MarketServiceStub:
        channel = grpc.aio.insecure_channel(self._address)
        return market_pb2_grpc.MarketServiceStub(channel)

    async def get_daily_ohlcv(self, symbol: str, limit: int = 504) -> list[OHLCVCandle]:
        """Дневные OHLCV-свечи, отсортированные по возрастанию времени."""
        stub = self._get_stub()
        try:
            response = await stub.GetOHLCV(
                market_pb2.OHLCVRequest(symbol=symbol.upper(), timeframe="1D", limit=limit),
                timeout=self._timeout,
            )
        except grpc.RpcError as e:
            raise MarketServiceError(
                "GetOHLCV",
                f"symbol={symbol} code={e.code()} detail={e.details()}",
            ) from e

        candles: list[OHLCVCandle] = []
        for c in response.candles:
            candles.append(
                OHLCVCandle(
                    timestamp=datetime.fromisoformat(c.timestamp),
                    open=Decimal(str(c.open)),
                    high=Decimal(str(c.high)),
                    low=Decimal(str(c.low)),
                    close=Decimal(str(c.close)),
                    volume=int(c.volume),
                )
            )
        candles.sort(key=lambda x: x.timestamp)
        logger.debug("Fetched %d daily candles for %s", len(candles), symbol)
        return candles
