import asyncio
import logging
from datetime import datetime, timedelta, timezone

from celery import current_app

logger = logging.getLogger(__name__)

# Massive free plan: 5 запросов в минуту — пауза между тикерами
_MASSIVE_FREE_RPS_DELAY = 13


@current_app.task(name="workers.fetch_all_prices") # type: ignore
def fetch_all_prices() -> None:
    asyncio.run(_fetch_all_prices())


@current_app.task(name="workers.fetch_daily_bars") # type: ignore
def fetch_daily_bars() -> None:
    asyncio.run(_fetch_daily_bars())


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
    from app.infrastructure.external.alpha_vantage import AlphaVantageProvider
    from app.infrastructure.external.facade import MarketDataFacade
    from app.infrastructure.external.massive import MassiveProvider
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
    # Massive первичный: бесплатный план AV даёт всего 25 запросов/день,
    # их нужно беречь для деградации Massive
    primary   = MassiveProvider(api_key=settings.MASSIVE_KEY.get_secret_value())
    fallback  = AlphaVantageProvider(api_key=settings.ALPHA_VANTAGE_KEY.get_secret_value())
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
            interval="1d", throttle=_MASSIVE_FREE_RPS_DELAY, retries=1,
        )

        # Дневные бары за последние дни лежат ниже watermark ohlcv_1d
        from sqlalchemy import text

        async with session_factory() as session:
            await session.execute(
                text(
                    "CALL refresh_continuous_aggregate('ohlcv_1d', :from_dt, :to_dt)"
                ),
                {"from_dt": from_dt, "to_dt": to_dt},
            )
            await session.commit()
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
            interval="1d", throttle=_MASSIVE_FREE_RPS_DELAY, retries=3,
        )

        # Исторические бары лежат ниже watermark continuous aggregates и
        # не видны real-time запросам, пока вьюхи явно не обновить
        from sqlalchemy import text

        async with session_factory() as session:
            for view in ("ohlcv_1m", "ohlcv_1h", "ohlcv_1d"):
                await session.execute(
                    text(
                        f"CALL refresh_continuous_aggregate('{view}', :from_dt, :to_dt)"
                    ),
                    {"from_dt": from_dt, "to_dt": to_dt},
                )
            await session.commit()
    finally:
        await publisher.close()
        await redis.aclose()
        await engine.dispose()
