import pytest
from decimal import Decimal
from unittest.mock import AsyncMock

from app.builders.company_report_builder import CompanyReportBuilder
from app.domain.exceptions import CompanyNotFoundError
from app.valuation.dcf import DCFModel
from app.valuation.pe_relative import PERelativeModel
from tests.fakes.fake_company_repo import FakeCompanyRepo
from tests.fakes.fake_financial_repo import FakeFinancialRepo


@pytest.fixture
def builder(apple_company, apple_metrics, apple_report, apple_rating):
    return CompanyReportBuilder(
        ticker="AAPL",
        company_repo=FakeCompanyRepo([apple_company]),
        financial_repo=FakeFinancialRepo(
            reports=[apple_report],
            metrics=[apple_metrics],
            ratings=[apple_rating],
        ),
        current_price=Decimal("195.00"),
    )


@pytest.mark.asyncio
async def test_build_basic_info(builder, apple_company):
    report = await builder.with_basic_info().build()
    assert report.company is not None
    assert report.company.ticker == "AAPL"


@pytest.mark.asyncio
async def test_build_financial_metrics(builder):
    report = await builder.with_financial_metrics().build()
    assert report.metrics is not None
    assert report.metrics.pe == Decimal("29.5")


@pytest.mark.asyncio
async def test_build_reports(builder):
    report = await builder.with_basic_info().build()
    # reports подтягиваются отдельным шагом
    report2 = await (
        CompanyReportBuilder(
            ticker="AAPL",
            company_repo=builder._company_repo,
            financial_repo=builder._financial_repo,
            current_price=Decimal("195.00"),
        )
        .with_basic_info()
        .build()
    )
    assert report2.ticker == "AAPL"


@pytest.mark.asyncio
async def test_build_with_valuation_dcf(builder):
    report = await (
        builder
        .with_basic_info()
        .with_financial_metrics()
        .with_valuation(DCFModel())
        .build()
    )
    assert len(report.valuations) == 1
    assert report.valuations[0].model_name == "DCF"


@pytest.mark.asyncio
async def test_build_with_multiple_valuation_models(builder):
    report = await (
        builder
        .with_basic_info()
        .with_financial_metrics()
        .with_valuation(DCFModel())
        .with_valuation(PERelativeModel())
        .build()
    )
    assert len(report.valuations) == 2
    model_names = {v.model_name for v in report.valuations}
    assert "DCF" in model_names


@pytest.mark.asyncio
async def test_build_with_analyst_ratings(builder):
    report = await (
        builder
        .with_basic_info()
        .with_analyst_ratings()
        .build()
    )
    assert len(report.analyst_ratings) == 1
    assert report.analyst_ratings[0].analyst_firm == "Goldman Sachs"


@pytest.mark.asyncio
async def test_build_full_report(builder):
    report = await (
        builder
        .with_basic_info()
        .with_financial_metrics()
        .with_valuation(DCFModel())
        .with_analyst_ratings()
        .build()
    )
    assert report.company is not None
    assert report.metrics is not None
    assert len(report.valuations) >= 1
    assert len(report.analyst_ratings) >= 1


@pytest.mark.asyncio
async def test_build_parallel_calls_are_independent(apple_company, apple_metrics, apple_report):
    """Два билдера не должны влиять друг на друга."""
    repo_c = FakeCompanyRepo([apple_company])
    repo_f = FakeFinancialRepo(reports=[apple_report], metrics=[apple_metrics])

    b1 = CompanyReportBuilder("AAPL", repo_c, repo_f, Decimal("195.00")).with_basic_info()
    b2 = CompanyReportBuilder("AAPL", repo_c, repo_f, Decimal("200.00")).with_financial_metrics()

    import asyncio
    r1, r2 = await asyncio.gather(b1.build(), b2.build())

    assert r1.company is not None   # b1 запрашивал basic_info
    assert r2.metrics is not None   # b2 запрашивал financial_metrics
    assert r1.metrics is None       # b1 не запрашивал метрики — они независимы


@pytest.mark.asyncio
async def test_builder_raises_for_unknown_ticker():
    builder = CompanyReportBuilder(
        ticker="UNKNOWN",
        company_repo=FakeCompanyRepo([]),
        financial_repo=FakeFinancialRepo(),
        current_price=Decimal("0"),
    )
    with pytest.raises(CompanyNotFoundError):
        await builder.with_basic_info().build()