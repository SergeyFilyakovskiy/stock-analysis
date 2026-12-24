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
    Балансовые метрики (P/B, EV/EBITDA, ROE, ROA, ROIC, debt/equity) считаются,
    когда в отчёте есть баланс; без баланса остаются None.
    P/E предпочтительно считается как market_cap/net_income: reportedEPS
    в годовых отчётах AV обычно пустой.
    """
    pe = None
    if market_cap and report.net_income and report.net_income > 0:
        pe = market_cap / report.net_income
    elif price and report.eps and report.eps > 0:
        pe = price / report.eps

    invested_capital = None
    if report.total_equity is not None and report.total_debt is not None:
        invested_capital = report.total_equity + report.total_debt
        if report.cash_and_equivalents is not None:
            invested_capital -= report.cash_and_equivalents

    enterprise_value = None
    if market_cap is not None and report.total_debt is not None:
        enterprise_value = market_cap + report.total_debt
        if report.cash_and_equivalents is not None:
            enterprise_value -= report.cash_and_equivalents

    return FinancialMetrics(
        ticker=report.ticker,
        calculated_at=date.today(),
        pe=pe,
        pb=_ratio(market_cap, report.total_equity),
        ps=_ratio(market_cap, report.revenue),
        ev_ebitda=_ratio(enterprise_value, report.ebitda),
        roe=_ratio(report.net_income, report.total_equity),
        roa=_ratio(report.net_income, report.total_assets),
        roic=_ratio(report.net_income, invested_capital),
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
            ticker, limit=5, period_type="annual"
        )
        if not annual:
            logger.info("No annual reports for %s, metrics skipped", ticker)
            return None

        # Ротация statements может создать более новый FY только с балансом;
        # для метрик берём свежий отчёт, несущий income (после merge в нём
        # есть и балансовые поля), иначе P/E/ROE обнулились бы.
        report = next((r for r in annual if r.net_income is not None), annual[0])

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

        metrics = calculate_metrics(report, price, market_cap)
        await self._financial_repo.save_metrics(metrics)
        logger.info("Metrics saved for %s", ticker)
        return metrics
