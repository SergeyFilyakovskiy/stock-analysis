from decimal import Decimal
from typing import Optional

from app.domain.entities import AnalystRating, FinancialMetrics, FinancialReport
from app.domain.interfaces.i_financial_repo import IFinancialRepo


class FakeFinancialRepo(IFinancialRepo):

    def __init__(
        self,
        reports: list[FinancialReport] | None = None,
        metrics: list[FinancialMetrics] | None = None,
        ratings: list[AnalystRating] | None = None,
    ) -> None:
        self._reports: list[FinancialReport] = reports or []
        self._metrics: dict[str, FinancialMetrics] = {m.ticker: m for m in (metrics or [])}
        self._ratings: list[AnalystRating] = ratings or []

    # ── множественные (используются в screener / builder) ─────────────────────

    async def get_reports(
        self,
        ticker: str,
        limit: int = 8,
        period_type: Optional[str] = None,
    ) -> list[FinancialReport]:
        result = [r for r in self._reports if r.ticker == ticker]
        if period_type:
            result = [r for r in result if r.period_type == period_type]
        return result[:limit]

    async def get_metrics(self, ticker: str) -> FinancialMetrics | None:
        return self._metrics.get(ticker)

    async def get_analyst_ratings(self, ticker: str) -> list[AnalystRating]:
        return [r for r in self._ratings if r.ticker == ticker]

    async def save_reports(self, reports: list[FinancialReport]) -> None:
        for report in reports:
            self._reports = [r for r in self._reports if r.period != report.period]
            self._reports.append(report)

    async def save_metrics(self, metrics: FinancialMetrics) -> None:
        self._metrics[metrics.ticker] = metrics

    # ── единичные (требует интерфейс) ─────────────────────────────────────────

    async def get_report(self, ticker: str, period: str) -> FinancialReport | None:
        return next(
            (r for r in self._reports if r.ticker == ticker and r.period == period),
            None,
        )

    async def save_report(self, report: FinancialReport) -> None:
        self._reports = [r for r in self._reports if r.period != report.period]
        self._reports.append(report)

    async def save_analyst_rating(self, rating: AnalystRating) -> None:
        self._ratings.append(rating)

    async def screen(
        self,
        pe_max: Optional[float] = None,
        pe_min: Optional[float] = None,
        roe_min: Optional[float] = None,
        ev_ebitda_max: Optional[float] = None,
        debt_equity_max: Optional[float] = None,
        sector: Optional[str] = None,
        limit: int = 50,
        offset: int = 0,
    ) -> list[FinancialMetrics]:
        result = list(self._metrics.values())
        if pe_max is not None:
            result = [m for m in result if m.pe is not None and m.pe <= Decimal(str(pe_max))]
        if pe_min is not None:
            result = [m for m in result if m.pe is not None and m.pe >= Decimal(str(pe_min))]
        if roe_min is not None:
            result = [m for m in result if m.roe is not None and m.roe >= Decimal(str(roe_min))]
        if ev_ebitda_max is not None:
            result = [m for m in result if m.ev_ebitda is not None and m.ev_ebitda <= Decimal(str(ev_ebitda_max))]
        if debt_equity_max is not None:
            result = [m for m in result if m.debt_equity is not None and m.debt_equity <= Decimal(str(debt_equity_max))]
        return result[offset: offset + limit]