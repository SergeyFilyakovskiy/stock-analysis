# tests/unit/infrastructure/test_publisher.py
import pytest
import json
from unittest.mock import AsyncMock

from app.infrastructure.messaging.publisher import ReportPublisher


@pytest.fixture
def publisher():
    pub = ReportPublisher.__new__(ReportPublisher)
    pub._connection = AsyncMock()

    fake_exchange = AsyncMock()
    fake_exchange.publish = AsyncMock()

    pub._channel = AsyncMock()
    # get_exchange — async, вызывается через await, возвращает fake_exchange
    pub._channel.get_exchange = AsyncMock(return_value=fake_exchange)

    return pub


def _get_exchange(publisher):
    """Хелпер: синхронно достаём exchange из return_value, без await."""
    return publisher._channel.get_exchange.return_value


@pytest.mark.asyncio
async def test_publish_report_imported(publisher):
    await publisher.publish_report_imported(
        ticker="AAPL", period="2024", fiscal_year=2024, source="polygon",
    )
    _get_exchange(publisher).publish.assert_called_once()


@pytest.mark.asyncio
async def test_publish_sends_correct_routing_key(publisher):
    await publisher.publish_report_imported(
        ticker="MSFT", period="2024", fiscal_year=2024, source="polygon",
    )
    call_kwargs = _get_exchange(publisher).publish.call_args
    routing_key = call_kwargs.kwargs.get("routing_key") or call_kwargs.args[1]
    assert routing_key is not None


@pytest.mark.asyncio
async def test_publish_message_contains_ticker(publisher):
    await publisher.publish_report_imported(
        ticker="TSLA", period="2024", fiscal_year=2024, source="alpha_vantage",
    )
    call_args = _get_exchange(publisher).publish.call_args
    body = json.loads(call_args.args[0].body.decode())
    assert body["ticker"] == "TSLA"


@pytest.mark.asyncio
async def test_publish_message_contains_required_fields(publisher):
    await publisher.publish_report_imported(
        ticker="GOOGL", period="2023", fiscal_year=2023, source="polygon",
    )
    call_args = _get_exchange(publisher).publish.call_args
    body = json.loads(call_args.args[0].body.decode())
    for field in ("ticker", "period", "fiscal_year", "source"):
        assert field in body


@pytest.mark.asyncio
async def test_close_connection(publisher):
    await publisher.close()
    publisher._connection.close.assert_called_once()