from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import Optional

from app.domain.entities import FinancialMetrics, FinancialReport
from app.domain.interfaces.i_company_repo import ICompanyRepo
from app.domain.interfaces.i_financial_repo import IFinancialRepo
from app.grpc_client.market_client import MarketServiceClient
from app.infrastructure.external.facade import FinancialDataFacade

logger = logging.getLogger(__name__)


@dataclass
class CalculateMetricsCommand:
    ticker: str


def _ratio(a: Optional[Decimal], b: Optional[Decimal]) -> Optional[Decimal]:
    if a is None or not b:
        return None
    return a / b


def calculate_metrics(
    report: FinancialReport,
    price: Optional[Decimal],
    market_cap: Optional[Decimal],
) -> FinancialMetrics:
    """
    Считает метрики из последнего годового отчёта, текущей цены и market cap.
    Часть полей (ROE, debt/equity и др.) требует баланса, которого нет
    в Alpha Vantage INCOME_STATEMENT — они остаются None.
    P/E предпочтительно считается как market_cap/net_income: reportedEPS
    в годовых отчётах AV обычно пустой.
    """
    pe = None
    if market_cap and report.net_income and report.net_income > 0:
        pe = market_cap / report.net_income
    elif price and report.eps and report.eps > 0:
        pe = price / report.eps

    return FinancialMetrics(
        ticker=report.ticker,
        calculated_at=date.today(),
        pe=pe,
        ps=_ratio(market_cap, report.revenue),
        roe=_ratio(report.net_income, report.total_equity),
        roa=_ratio(report.net_income, report.total_assets),
        gross_margin=_ratio(report.gross_profit, report.revenue),
        net_margin=_ratio(report.net_income, report.revenue),
        ebitda_margin=_ratio(report.ebitda, report.revenue),
        debt_equity=_ratio(report.total_debt, report.total_equity),
        fcf_yield=_ratio(report.free_cash_flow, market_cap),
    )


class CalculateMetricsHandler:
    """Пересчитывает financial_metrics по уже сохранённым отчётам."""

    def __init__(
        self,
        financial_repo: IFinancialRepo,
        market_client: MarketServiceClient,
        facade: FinancialDataFacade,
        company_repo: ICompanyRepo,
    ) -> None:
        self._financial_repo = financial_repo
        self._market_client = market_client
        self._facade = facade
        self._company_repo = company_repo

    async def handle(
        self, command: CalculateMetricsCommand
    ) -> Optional[FinancialMetrics]:
        ticker = command.ticker.upper()

        annual = await self._financial_repo.get_reports(
            ticker, limit=1, period_type="annual"
        )
        if not annual:
            logger.info("No annual reports for %s, metrics skipped", ticker)
            return None

        price: Optional[Decimal] = None
        try:
            price = await self._market_client.get_last_price(ticker)
        except Exception as e:
            logger.warning("No price for %s, P/E skipped: %s", ticker, e)

        market_cap: Optional[Decimal] = None
        sector: Optional[str] = None
        industry: Optional[str] = None
        try:
            details = await self._facade.get_company_details(ticker)
            # Massive /v3/reference/tickers: market_cap; AV OVERVIEW: MarketCapitalization
            raw_cap = details.get("market_cap") or details.get("MarketCapitalization")
            if raw_cap:
                market_cap = Decimal(str(raw_cap))
            sector = details.get("sector") or details.get("Sector")
            industry = details.get("industry") or details.get("Industry")
        except Exception as e:
            logger.warning("No market cap for %s: %s", ticker, e)

        company = await self._company_repo.get_by_ticker(ticker)
        if company:
            changed = False
            if market_cap is not None and company.market_cap != market_cap:
                company.market_cap = market_cap
                changed = True
            if sector and company.sector != sector:
                company.sector = sector
                changed = True
            if industry and company.industry != industry:
                company.industry = industry
                changed = True
            if changed:
                await self._company_repo.save(company)

        metrics = calculate_metrics(annual[0], price, market_cap)
        await self._financial_repo.save_metrics(metrics)
        logger.info("Metrics saved for %s", ticker)
        return metrics
