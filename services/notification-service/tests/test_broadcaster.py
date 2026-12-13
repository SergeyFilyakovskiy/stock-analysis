import pytest
from unittest.mock import AsyncMock, patch

from app.infrastructure.messaging.schemas import AlertTriggeredEvent, ReportPublishedEvent
from app.websocket import broadcaster


ALERT_EVENT = AlertTriggeredEvent(
    event_id="evt-1",
    alert_id="alert-42",
    portfolio_id="port-7",
    user_id="user_1",
    ticker="AAPL",
    condition="above",
    target_price="200.00",
    current_price="201.50",
    occurred_at="2025-01-01T10:00:00",
)

REPORT_EVENT = ReportPublishedEvent(
    event_id="evt-2",
    ticker="AAPL",
    period="2025FY",
    fiscal_year=2025,
    source="mock",
    generated_at="2025-01-01T08:00:00",
)


@pytest.mark.asyncio
async def test_broadcast_alert_sends_correct_payload():
    with patch.object(broadcaster.manager, "send", new_callable=AsyncMock) as mock_send:
        await broadcaster.broadcast_alert(ALERT_EVENT)

    mock_send.assert_awaited_once()
    user_id, payload = mock_send.call_args.args
    assert user_id == "user_1"
    assert payload["type"] == "price_alert"
    assert payload["data"]["ticker"] == "AAPL"
    assert payload["data"]["condition"] == "above"


@pytest.mark.asyncio
async def test_broadcast_report_sends_correct_payload():
    with patch.object(broadcaster.manager, "broadcast", new_callable=AsyncMock) as mock_broadcast:
        await broadcaster.broadcast_report(REPORT_EVENT)

    mock_broadcast.assert_awaited_once()
    (payload,) = mock_broadcast.call_args.args
    assert payload["type"] == "report_published"
    assert payload["data"]["ticker"] == "AAPL"
    assert payload["data"]["period"] == "2025FY"