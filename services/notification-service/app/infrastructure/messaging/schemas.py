from dataclasses import dataclass

@dataclass
class AlertTriggeredEvent:
    event_id: str
    alert_id: str
    portfolio_id: str
    user_id: str
    ticker: str
    condition: str       # "above" | "below"
    target_price: str
    current_price: str
    occurred_at: str

    @classmethod
    def from_dict(cls, data: dict) -> "AlertTriggeredEvent":
        return cls(
            event_id=data["event_id"],
            alert_id=data["alert_id"],
            portfolio_id=data["portfolio_id"],
            user_id=data["user_id"],
            ticker=data["ticker"],
            condition=data["condition"],
            target_price=str(data["target_price"]),
            current_price=str(data["current_price"]),
            occurred_at=data["occurred_at"],
        )

@dataclass
class ReportPublishedEvent:
    # Событие fundamental-service: импортирован финансовый отчёт по тикеру.
    # Адресата (user_id) нет — рассылается всем подключённым клиентам
    ticker: str
    period: str
    fiscal_year: int
    source: str
    event_id: str = ""
    generated_at: str = ""

    @classmethod
    def from_dict(cls, data: dict) -> "ReportPublishedEvent":
        return cls(
            ticker=data["ticker"],
            period=data.get("period", ""),
            fiscal_year=int(data.get("fiscal_year", 0)),
            source=data.get("source", ""),
            event_id=data.get("event_id", ""),
            generated_at=data.get("generated_at", ""),
        )

@dataclass
class ForecastCompletedEvent:
    user_id: str
    job_id: str
    ticker: str
    status: str
    forecast_id: str = ""
    error: str = ""
    event_id: str = ""
    generated_at: str = ""

    @classmethod
    def from_dict(cls, data: dict) -> "ForecastCompletedEvent":
        return cls(
            user_id=data["user_id"],
            job_id=data["job_id"],
            ticker=data["ticker"],
            status=data["status"],
            forecast_id=data.get("forecast_id", ""),
            error=data.get("error", ""),
            event_id=data.get("event_id", ""),
            generated_at=data.get("generated_at", ""),
        )
