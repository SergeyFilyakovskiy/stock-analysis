import logging
from app.infrastructure.messaging.schemas import AlertTriggeredEvent, ForecastCompletedEvent, ReportPublishedEvent
from app.websocket.connection_manager import manager

logger = logging.getLogger(__name__)

async def broadcast_alert(event: AlertTriggeredEvent) -> None:
    await manager.send(event.user_id, {
        "type": "price_alert",
        "data": {
            "alert_id":      event.alert_id,
            "portfolio_id":  event.portfolio_id,
            "ticker":        event.ticker,
            "condition":     event.condition,
            "target_price":  event.target_price,
            "current_price": event.current_price,
            "occurred_at":   event.occurred_at,
        },
    })

async def broadcast_report(event: ReportPublishedEvent) -> None:
    await manager.broadcast({
        "type": "report_published",
        "data": {
            "ticker":       event.ticker,
            "period":       event.period,
            "fiscal_year":  event.fiscal_year,
            "source":       event.source,
            "generated_at": event.generated_at,
        },
    })

async def broadcast_forecast(event: ForecastCompletedEvent) -> None:
    await manager.send(event.user_id, {
        "type": "forecast_completed",
        "data": {
            "job_id": event.job_id,
            "forecast_id": event.forecast_id,
            "ticker": event.ticker,
            "status": event.status,
            "error": event.error,
            "generated_at": event.generated_at,
        },
    })
