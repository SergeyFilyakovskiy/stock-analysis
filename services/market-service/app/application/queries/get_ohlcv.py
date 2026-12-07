from dataclasses import dataclass
from datetime import datetime

from app.application.dto import OHLCVDto, PriceBarDto
from app.domain.entities import PriceBar
from app.domain.exceptions import ProviderUnavailableError, TickerNotFoundError
from app.domain.interfaces import IMarketRepository
from app.infrastructure.external.facade import MarketDataFacade


@dataclass(frozen=True)
class GetOHLCVQuery:
    ticker:   str
    from_dt:  datetime
    to_dt:    datetime
    interval: str


def _to_dto(bar: PriceBar) -> PriceBarDto:
    return PriceBarDto(
        time=bar.time,
        ticker=bar.ticker,
        open=bar.open,
        high=bar.high,
        low=bar.low,
        close=bar.close,
        volume=bar.volume,
        source=bar.source,
    )


class GetOHLCVHandler:

    def __init__(
        self,
        repo: IMarketRepository,
        facade: MarketDataFacade | None = None,
    ) -> None:
        self._repo = repo
        self._facade = facade

    async def handle(self, query: GetOHLCVQuery) -> OHLCVDto:
        ticker = query.ticker.upper()

        security = await self._repo.get_security(ticker)
        if not security:
            raise TickerNotFoundError(ticker)

        bars = await self._repo.get_ohlcv(
            ticker=ticker,
            from_dt=query.from_dt,
            to_dt=query.to_dt,
            interval=query.interval,
        )

        if not bars and self._facade is not None:
            # В БД баров нет (intraday на бесплатных планах не загружается,
            # в mock-режиме — ещё не инжестированы) — спрашиваем провайдеров.
            # Их недоступность не считаем ошибкой: отдаём пустой список
            try:
                bars = await self._facade.get_historical_bars(
                    ticker=ticker,
                    from_dt=query.from_dt,
                    to_dt=query.to_dt,
                    interval=query.interval,
                )
            except ProviderUnavailableError:
                bars = []

        return OHLCVDto(
            ticker=ticker,
            interval=query.interval,
            bars=tuple(_to_dto(b) for b in bars),
        )