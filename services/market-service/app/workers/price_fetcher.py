import asyncio
import logging
from datetime import datetime, timedelta, timezone

from celery import current_app

logger = logging.getLogger(__name__)


@current_app.task(name="workers.fetch_all_prices") # type: ignore
def fetch_all_prices() -> None:
    asyncio.run(_fetch_all_prices())


async def _fetch_all_prices() -> None:
    from redis.asyncio import Redis
    from sqlalchemy import select
    from sqlalchemy.ext.asyncio import (
        AsyncSession,
        async_sessionmaker,
        create_async_engine,
    )

    from app.core.config import settings
    from app.infrastructure.cache.price_cache import PriceCache
    from app.infrastructure.db.models import SecurityModel
    from app.infrastructure.db.repositories.market_repo import MarketRepository
    from app.infrastructure.external.alpha_vantage import AlphaVantageProvider
    from app.infrastructure.external.facade import MarketDataFacade
    from app.infrastructure.external.massive import MassiveProvider
    from app.infrastructure.messaging.publisher import MarketEventPublisher
    from app.application.commands.ingest_price_data import (
        IngestPriceDataCommand,
        IngestPriceDataHandler,
    )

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
    primary   = AlphaVantageProvider(api_key=settings.ALPHA_VANTAGE_KEY.get_secret_value())
    fallback  = MassiveProvider(api_key=settings.MASSIVE_KEY.get_secret_value())
    facade    = MarketDataFacade(cache=cache, primary=primary, fallback=fallback)
    publisher = MarketEventPublisher()

    await publisher.connect()

    try:
        repo    = MarketRepository(session_factory)
        handler = IngestPriceDataHandler(
            repo=repo,
            facade=facade,
            publisher=publisher,
        )

        async with session_factory() as session:
            tickers = (await session.scalars(
                select(SecurityModel.ticker)
                .where(SecurityModel.is_active.is_(True))
            )).all()

        to_dt   = datetime.now(timezone.utc)
        from_dt = to_dt - timedelta(minutes=5)

        for ticker in tickers:
            try:
                await handler.handle(IngestPriceDataCommand(
                    ticker=ticker,
                    from_dt=from_dt,
                    to_dt=to_dt,
                    interval="1m",
                ))
            except Exception:
                logger.exception("Failed to fetch prices for %s", ticker)
    finally:
        await publisher.close()
        await redis.aclose()
        await engine.dispose()
