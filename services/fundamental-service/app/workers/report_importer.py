import asyncio
import logging
from datetime import date

from app.workers.celery_app import celery_app

logger = logging.getLogger(__name__)

_STATEMENT_ROTATION = ("INCOME_STATEMENT", "BALANCE_SHEET", "CASH_FLOW")


def rotation_statement_type(day: date) -> str:
    """Тип statement для ночного импорта: ротация по ordinal дня."""
    return _STATEMENT_ROTATION[day.toordinal() % len(_STATEMENT_ROTATION)]


def _make_session_factory():
    # asyncio.run() создаёт новый event loop на каждый запуск задачи,
    # поэтому engine нельзя брать из модульного синглтона db.session —
    # его соединения оказываются привязаны к уже закрытому loop
    from sqlalchemy.ext.asyncio import (
        AsyncSession,
        async_sessionmaker,
        create_async_engine,
    )

    from app.core.config import settings

    engine = create_async_engine(settings.db_async_url)
    session_factory = async_sessionmaker(
        engine,
        class_=AsyncSession,
        expire_on_commit=False,
        autoflush=False,
    )
    return engine, session_factory


async def _build_handler(session):
    """Собирает ImportFinancialReportHandler с реальными зависимостями."""
    from app.application.commands.import_financial_report import ImportFinancialReportHandler
    from app.infrastructure.cache.valuation_cache import ValuationCache
    from app.infrastructure.db.repositories.company_repo import CompanyRepo
    from app.infrastructure.db.repositories.financial_repo import FinancialRepo
    from app.infrastructure.external.facade import FinancialDataFacade
    from app.infrastructure.messaging.publisher import ReportPublisher

    publisher = ReportPublisher()
    await publisher.connect()

    handler = ImportFinancialReportHandler(
        company_repo=CompanyRepo(session),
        financial_repo=FinancialRepo(session),
        facade=FinancialDataFacade(),
        publisher=publisher,
        valuation_cache=ValuationCache(),
    )
    return handler, publisher


async def _calculate_metrics(ticker: str, session) -> None:
    from app.application.commands.calculate_metrics import (
        CalculateMetricsCommand,
        CalculateMetricsHandler,
    )
    from app.grpc_client.market_client import MarketServiceClient
    from app.infrastructure.db.repositories.company_repo import CompanyRepo
    from app.infrastructure.db.repositories.financial_repo import FinancialRepo
    from app.infrastructure.external.facade import FinancialDataFacade

    handler = CalculateMetricsHandler(
        financial_repo=FinancialRepo(session),
        market_client=MarketServiceClient(),
        facade=FinancialDataFacade(),
        company_repo=CompanyRepo(session),
    )
    return await handler.handle(CalculateMetricsCommand(ticker=ticker))


@celery_app.task(
    name="app.workers.report_importer.import_financial_report_for_ticker",
    bind=True,
    autoretry_for=(Exception,),
    retry_kwargs={"max_retries": 3},
    retry_backoff=True,          # exponential backoff: 1s, 2s, 4s
    retry_backoff_max=60,
    retry_jitter=True,
)
def import_financial_report_for_ticker(self, ticker: str, statement_type: str = "INCOME_STATEMENT") -> dict:
    """Триггерная задача: импорт отчётов для одного тикера."""
    async def _run():
        from app.application.commands.import_financial_report import ImportFinancialReportCommand

        engine, session_factory = _make_session_factory()
        try:
            async with session_factory() as session:
                handler, publisher = await _build_handler(session)
                try:
                    saved = await handler.handle(
                        ImportFinancialReportCommand(ticker=ticker, statement_type=statement_type)
                    )
                    await session.commit()
                    if saved > 0:
                        calculate_metrics_for_ticker.delay(ticker) # type: ignore
                    return {"ticker": ticker, "saved": saved}
                finally:
                    await publisher.close()
        finally:
            # Глобальный redis-клиент привязывается к loop первой задачи —
            # сбрасываем его, чтобы следующая задача создала свой
            from app.infrastructure.cache.redis_client import close_redis

            await close_redis()
            await engine.dispose()

    return asyncio.run(_run())


@celery_app.task(
    name="app.workers.report_importer.calculate_metrics_for_ticker",
    autoretry_for=(Exception,),
    retry_kwargs={"max_retries": 2},
    retry_backoff=True,
)
def calculate_metrics_for_ticker(ticker: str) -> dict:
    """Пересчёт financial_metrics из сохранённых отчётов (без внешних API отчётов)."""
    async def _run():
        engine, session_factory = _make_session_factory()
        try:
            async with session_factory() as session:
                metrics = await _calculate_metrics(ticker, session)
                await session.commit()
                return {"ticker": ticker, "calculated": metrics is not None}
        finally:
            await engine.dispose()

    return asyncio.run(_run())


@celery_app.task(name="app.workers.report_importer.import_all_tickers")
def import_all_tickers() -> dict:
    """Ночной cron: обновляет отчёты для всех известных тикеров.

    Тип statement ротируется по ночам (INCOME → BALANCE → CASH_FLOW):
    один запрос на тикер за ночь укладывается в квоту Alpha Vantage 25/день,
    а балансы и кэшфлоу добираются за три ночи вместо недостижимых 60 запросов.
    """
    async def _run():
        from app.infrastructure.db.repositories.company_repo import CompanyRepo

        engine, session_factory = _make_session_factory()
        try:
            async with session_factory() as session:
                tickers = await CompanyRepo(session).get_all_tickers()
        finally:
            await engine.dispose()

        statement_type = rotation_statement_type(date.today())
        logger.info("Nightly import: %d tickers, statement=%s", len(tickers), statement_type)
        for ticker in tickers:
            import_financial_report_for_ticker.delay(ticker, statement_type=statement_type) # type: ignore
        return {"queued": len(tickers), "statement_type": statement_type}

    return asyncio.run(_run())


@celery_app.task(name="app.workers.report_importer.calculate_all_metrics")
def calculate_all_metrics() -> dict:
    """Backfill: пересчёт метрик для всех тикеров с сохранёнными отчётами."""
    async def _run():
        from app.infrastructure.db.repositories.company_repo import CompanyRepo

        engine, session_factory = _make_session_factory()
        calculated = 0
        try:
            async with session_factory() as session:
                tickers = await CompanyRepo(session).get_all_tickers()
                logger.info("Metrics backfill: %d tickers", len(tickers))
                for i, ticker in enumerate(tickers):
                    metrics = await _calculate_metrics(ticker, session)
                    await session.commit()
                    if metrics is not None:
                        calculated += 1
                    # Market cap берём из Massive: 5 запросов/минуту на free-плане
                    from app.core.config import settings

                    if not settings.MOCK_DATA_PROVIDERS and i < len(tickers) - 1:
                        await asyncio.sleep(13)
        finally:
            await engine.dispose()
        return {"calculated": calculated}

    return asyncio.run(_run())
