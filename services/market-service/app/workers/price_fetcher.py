import asyncio
import logging
from datetime import datetime, timedelta, timezone

from celery import current_app

logger = logging.getLogger(__name__)

# Massive free plan: 5 запросов в минуту — пауза между тикерами
_MASSIVE_FREE_RPS_DELAY = 13


def _throttle_delay() -> int:
    from app.core.config import settings

    return 0 if settings.MOCK_DATA_PROVIDERS else _MASSIVE_FREE_RPS_DELAY


@current_app.task(name="workers.fetch_all_prices") # type: ignore
def fetch_all_prices() -> None:
    asyncio.run(_fetch_all_prices())


@current_app.task(name="workers.fetch_daily_bars") # type: ignore
def fetch_daily_bars() -> None:
    asyncio.run(_fetch_daily_bars())


@current_app.task(name="workers.backfill_daily_bars") # type: ignore
def backfill_daily_bars(years: int = 4) -> None:
    """Разовая загрузка глубокой дневной истории (например, для forecast-service)."""
    asyncio.run(_backfill_daily_bars(years))


def _build_context():
    from redis.asyncio import Redis
    from sqlalchemy.ext.asyncio import (
        AsyncSession,
        async_sessionmaker,
        create_async_engine,
    )

    from app.core.config import settings
    from app.infrastructure.cache.price_cache import PriceCache
    from app.infrastructure.db.repositories.market_repo import MarketRepository
    from app.infrastructure.external.facade import MarketDataFacade, build_providers
    from app.infrastructure.messaging.publisher import MarketEventPublisher
    from app.application.commands.ingest_price_data import IngestPriceDataHandler

    # asyncio.run() создаёт новый event loop на каждый запуск задачи,
    # поэтому engine/redis нельзя брать из модульных синглтонов —
    # их соединения оказываются привязаны к уже закрытому loop
    engine = create_async_engine(settings.db_async_url)
    session_factory = async_sessionmaker(
        engine,
        class_=AsyncSession,
        expire_on_commit=False,
    )
    redis     = Redis.from_url(settings.redis_url, max_connections=20)
    cache     = PriceCache(redis)
    primary, fallback = build_providers()
    facade    = MarketDataFacade(cache=cache, primary=primary, fallback=fallback)
    publisher = MarketEventPublisher()
    handler   = IngestPriceDataHandler(
        repo=MarketRepository(session_factory),
        facade=facade,
        publisher=publisher,
    )
    return engine, session_factory, redis, publisher, handler


async def _active_tickers(session_factory) -> list[str]:
    from sqlalchemy import select

    from app.infrastructure.db.models import SecurityModel

    async with session_factory() as session:
        return list((await session.scalars(
            select(SecurityModel.ticker)
            .where(SecurityModel.is_active.is_(True))
        )).all())


async def _ingest_all(handler, tickers, from_dt, to_dt, interval, throttle=0, retries=1):
    from app.application.commands.ingest_price_data import IngestPriceDataCommand

    for i, ticker in enumerate(tickers):
        for attempt in range(retries + 1):
            try:
                await handler.handle(IngestPriceDataCommand(
                    ticker=ticker,
                    from_dt=from_dt,
                    to_dt=to_dt,
                    interval=interval,
                ))
                break
            except Exception:
                if attempt == retries:
                    logger.exception(
                        "Failed to fetch %s bars for %s after %d attempts",
                        interval, ticker, retries + 1,
                    )
                else:
                    # 429 от Massive: ждём обновления минутного лимита
                    await asyncio.sleep(20)
        if throttle and i < len(tickers) - 1:
            await asyncio.sleep(throttle)


async def _refresh_continuous_aggregate(engine, view, from_dt, to_dt) -> None:
    from sqlalchemy import text

    async with engine.connect() as connection:
        connection = await connection.execution_options(isolation_level="AUTOCOMMIT")
        await connection.execute(
            text(
                f"CALL refresh_continuous_aggregate('{view}', "
                "CAST(:from_dt AS TIMESTAMPTZ), CAST(:to_dt AS TIMESTAMPTZ))"
            ),
            {"from_dt": from_dt, "to_dt": to_dt},
        )


async def _fetch_all_prices() -> None:
    engine, session_factory, redis, publisher, handler = _build_context()
    await publisher.connect()

    try:
        tickers = await _active_tickers(session_factory)

        # Минутные агрегаты недоступны ни на бесплатном плане Massive (403),
        # ни у Alpha Vantage (премиум), поэтому периодически обновляем
        # последние дневные бары — это даёт актуальный close и price.updated
        to_dt   = datetime.now(timezone.utc)
        from_dt = to_dt - timedelta(days=7)

        await _ingest_all(
            handler, tickers, from_dt, to_dt,
            interval="1d", throttle=_throttle_delay(), retries=1,
        )

        # Дневные бары за последние дни лежат ниже watermark ohlcv_1d
        await _refresh_continuous_aggregate(engine, "ohlcv_1d", from_dt, to_dt)
    finally:
        await publisher.close()
        await redis.aclose()
        await engine.dispose()


async def _fetch_daily_bars() -> None:
    engine, session_factory, redis, publisher, handler = _build_context()
    await publisher.connect()

    try:
        tickers = await _active_tickers(session_factory)

        to_dt   = datetime.now(timezone.utc)
        from_dt = to_dt - timedelta(days=120)

        await _ingest_all(
            handler, tickers, from_dt, to_dt,
            interval="1d", throttle=_throttle_delay(), retries=3,
        )

        # Исторические бары лежат ниже watermark continuous aggregates и
        # не видны real-time запросам, пока вьюхи явно не обновить
        for view in ("ohlcv_1m", "ohlcv_1h", "ohlcv_1d"):
            await _refresh_continuous_aggregate(engine, view, from_dt, to_dt)
    finally:
        await publisher.close()
        await redis.aclose()
        await engine.dispose()


async def _backfill_daily_bars(years: int) -> None:
    engine, session_factory, redis, publisher, handler = _build_context()
    await publisher.connect()

    try:
        tickers = await _active_tickers(session_factory)

        to_dt   = datetime.now(timezone.utc)
        from_dt = to_dt - timedelta(days=365 * years)

        await _ingest_all(
            handler, tickers, from_dt, to_dt,
            interval="1d", throttle=_throttle_delay(), retries=3,
        )

        await _refresh_continuous_aggregate(engine, "ohlcv_1d", from_dt, to_dt)
    finally:
        await publisher.close()
        await redis.aclose()
        await engine.dispose()
