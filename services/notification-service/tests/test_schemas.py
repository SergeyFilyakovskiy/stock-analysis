import pytest

from app.infrastructure.messaging.schemas import AlertTriggeredEvent, ReportPublishedEvent


def test_alert_triggered_from_dict():
    data = {
        "event_id": "e1",
        "alert_id": "a1",
        "portfolio_id": "p1",
        "user_id": "u1",
        "ticker": "TSLA",
        "condition": "below",
        "target_price": "150.00",
        "current_price": "149.50",
        "occurred_at": "2025-01-01T12:00:00",
    }
    event = AlertTriggeredEvent.from_dict(data)
    assert event.ticker == "TSLA"
    assert event.condition == "below"
    assert event.user_id == "u1"


def test_report_published_from_dict():
    data = {
        "event_id": "e2",
        "ticker": "AAPL",
        "period": "2025FY",
        "fiscal_year": 2025,
        "source": "mock",
        "generated_at": "2025-01-01T08:00:00",
    }
    event = ReportPublishedEvent.from_dict(data)
    assert event.ticker == "AAPL"
    assert event.period == "2025FY"
    assert event.fiscal_year == 2025