from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass
from datetime import date, timedelta

from app.domain.entities import Company, FinancialReport
from app.domain.interfaces.i_company_repo import ICompanyRepo
from app.domain.interfaces.i_financial_repo import IFinancialRepo
from app.infrastructure.cache.valuation_cache import ValuationCache
from app.infrastructure.external.facade import FinancialDataFacade
from app.infrastructure.messaging.publisher import ReportPublisher

logger = logging.getLogger(__name__)

# Отчёт считается свежим, если его фискальный период закончился недавно —
# тогда внешние API не дергаем и не тратим дневную квоту.
# Проверяются оба типа отдельно: квартальный отчёт может быть свежим,
# когда годового ещё нет вовсе (а он нужен для метрик)
_FRESHNESS_DAYS_ANNUAL = 400
_FRESHNESS_DAYS_QUARTERLY = 100


def _period_end(report: FinancialReport) -> date:
    if report.period_type == "annual" or not report.fiscal_quarter:
        return date(report.fiscal_year, 12, 31)
    month = report.fiscal_quarter * 3
    if month >= 12:
        return date(report.fiscal_year, 12, 31)
    return date(report.fiscal_year, month + 1, 1) - timedelta(days=1)


@dataclass
class ImportFinancialReportCommand:
    ticker: str
    force_refresh: bool = False
    statement_type: str = "INCOME_STATEMENT"


class ImportFinancialReportHandler:
    """
    Импортирует финансовые отчёты из Polygon / Alpha Vantage.
    Вызывается:
      - Celery beat (каждую ночь в 02:00 UTC) для всех тикеров
      - Триггерно при price.updated от market-service (новый тикер)
    """

    def __init__(
        self,
        company_repo: ICompanyRepo,
        financial_repo: IFinancialRepo,
        facade: FinancialDataFacade,
        publisher: ReportPublisher,
        valuation_cache: ValuationCache,
    ) -> None:
        self._company_repo = company_repo
        self._financial_repo = financial_repo
        self._facade = facade
        self._publisher = publisher
        self._valuation_cache = valuation_cache

    async def handle(self, command: ImportFinancialReportCommand) -> int:
        """Возвращает количество сохранённых/обновлённых отчётов."""
        ticker = command.ticker.upper()
        logger.info("Importing financials for %s", ticker)

        # Без force_refresh пропускаем тикеры со свежими отчётами,
        # чтобы не расходовать дневную квоту Alpha Vantage (25 запросов/день).
        # Ротация балансов/кэшфлоу идёт отдельными ночами и freshness не проверяет.
        if not command.force_refresh and command.statement_type == "INCOME_STATEMENT":
            today = date.today()
            annual = await self._financial_repo.get_reports(
                ticker, limit=1, period_type="annual"
            )
            quarterly = await self._financial_repo.get_reports(
                ticker, limit=1, period_type="quarterly"
            )
            annual_fresh = annual and _period_end(annual[0]) >= (
                today - timedelta(days=_FRESHNESS_DAYS_ANNUAL)
            )
            quarterly_fresh = quarterly and _period_end(quarterly[0]) >= (
                today - timedelta(days=_FRESHNESS_DAYS_QUARTERLY)
            )
            if annual_fresh and quarterly_fresh:
                logger.info("Skipping %s: reports are fresh", ticker)
                return 0

        # Получаем данные компании (если нет — создаём)
        if not await self._company_repo.exists(ticker):
            details = await self._facade.get_company_details(ticker)
            company = Company(
                ticker=ticker,
                name=details.get("name", ticker),
                sector=details.get("sic_description", "Unknown"),
                industry=details.get("sic_description", "Unknown"),
                market_cap=None,
                country=details.get("locale", "US").upper(),
                description=details.get("description"),
            )
            await self._company_repo.save(company)
            logger.info("Created company record for %s", ticker)

        # Импорт годовых и квартальных отчётов параллельно.
        # Для ротации (BALANCE_SHEET/CASH_FLOW) берём только годовые:
        # один запрос на тикер за ночь укладывается в квоту AV.
        fetches = [
            self._facade.get_financials(
                ticker, limit=5, period_type="annual",
                statement_type=command.statement_type,
            )
        ]
        if command.statement_type == "INCOME_STATEMENT":
            fetches.append(
                self._facade.get_financials(ticker, limit=12, period_type="quarterly")
            )
        results = await asyncio.gather(*fetches, return_exceptions=True)
        annual_reports = results[0]
        quarterly_reports = results[1] if len(results) > 1 else []

        saved = 0
        for reports in (annual_reports, quarterly_reports):
            if isinstance(reports, Exception):
                logger.warning("Failed to fetch reports: %s", reports)
                continue
            if reports:
                await self._financial_repo.save_reports(reports)
                saved += len(reports)

        if saved > 0:
            # Инвалидируем кэш валюации — данные устарели
            await self._valuation_cache.invalidate(ticker)

            # Публикуем событие → notification-service → WebSocket
            latest = (annual_reports or quarterly_reports)
            if not isinstance(latest, Exception) and latest:
                last = latest[0]
                await self._publisher.publish_report_imported(
                    ticker=ticker,
                    period=last.period,
                    fiscal_year=last.fiscal_year,
                    source=last.source,
                )

        logger.info("Imported %d reports for %s", saved, ticker)
        return saved
