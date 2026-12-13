from app.api.v1.schemas.forecast import (
    ForecastHistoryItemSchema,
    ForecastJobSchema,
    ForecastModelSchema,
    ForecastPointSchema,
    ForecastResultSchema,
)
from app.infrastructure.db.models import ForecastJobModel, ForecastModelModel, ForecastResultModel


def job_schema(job: ForecastJobModel, forecast_id=None) -> ForecastJobSchema:
    return ForecastJobSchema(
        id=job.id,
        ticker=job.ticker,
        model_type=job.model_type,
        horizon=job.horizon,
        status=job.status,
        forecast_id=forecast_id,
        error=job.error,
        created_at=job.created_at,
        started_at=job.started_at,
        completed_at=job.completed_at,
    )


def result_schema(forecast: ForecastResultModel) -> ForecastResultSchema:
    points = sorted(forecast.points, key=lambda point: point.step)
    final_price = float(points[-1].price)
    base_price = float(forecast.base_price)
    return ForecastResultSchema(
        id=forecast.id,
        job_id=forecast.job_id,
        ticker=forecast.ticker,
        model_type=forecast.model_type,
        horizon=forecast.horizon,
        base_date=forecast.base_date,
        base_price=base_price,
        final_price=final_price,
        absolute_change=final_price - base_price,
        percent_change=(final_price - base_price) / base_price * 100,
        points=[ForecastPointSchema.model_validate(point) for point in points],
        created_at=forecast.created_at,
    )


def history_schema(forecast: ForecastResultModel) -> ForecastHistoryItemSchema:
    final_point = max(forecast.points, key=lambda point: point.step)
    change = (float(final_point.price) - float(forecast.base_price)) / float(forecast.base_price) * 100
    return ForecastHistoryItemSchema(
        id=forecast.id,
        job_id=forecast.job_id,
        ticker=forecast.ticker,
        model_type=forecast.model_type,
        horizon=forecast.horizon,
        base_date=forecast.base_date,
        base_price=float(forecast.base_price),
        final_price=float(final_point.price),
        percent_change=change,
        created_at=forecast.created_at,
    )


def model_schema(model: ForecastModelModel) -> ForecastModelSchema:
    return ForecastModelSchema.model_validate(model)
