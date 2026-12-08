import csv
import io
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from fastapi.responses import StreamingResponse

from app.api.v1.schemas.forecast import ForecastHistorySchema, ForecastResultSchema
from app.api.v1.serializers import history_schema, result_schema
from app.core.dependencies import ensure_owner, get_current_user, get_repository
from app.domain.entities import CurrentUser
from app.domain.exceptions import ForecastNotFoundError
from app.infrastructure.db.repositories.forecast_repo import ForecastRepository


router = APIRouter(tags=["forecast results"])


async def _get_result(result_id: UUID, user: CurrentUser, repository: ForecastRepository):
    forecast = await repository.get_forecast(result_id)
    if forecast is None:
        forecast = await repository.get_forecast_by_job(result_id)
    if forecast is None:
        raise ForecastNotFoundError(f"Forecast not found: {result_id}")
    ensure_owner(forecast.user_id, user)
    return forecast


@router.get("/results/{result_id}", response_model=ForecastResultSchema)
async def get_result(
    result_id: UUID,
    user: CurrentUser = Depends(get_current_user),
    repository: ForecastRepository = Depends(get_repository),
) -> ForecastResultSchema:
    return result_schema(await _get_result(result_id, user, repository))


@router.get("/history", response_model=ForecastHistorySchema)
async def get_history(
    ticker: str | None = Query(None, max_length=10),
    model_type: str | None = Query(None, pattern="^(naive|arima|hgb)$"),
    status: str | None = Query(None, pattern="^(PENDING|RUNNING|COMPLETED|FAILED)$"),
    sort: str = Query("created_at", pattern="^(created_at|ticker|base_price)$"),
    order: str = Query("desc", pattern="^(asc|desc)$"),
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
    user: CurrentUser = Depends(get_current_user),
    repository: ForecastRepository = Depends(get_repository),
) -> ForecastHistorySchema:
    items, total = await repository.list_forecasts(
        None if user.role == "admin" else user.user_id,
        ticker.upper() if ticker else None,
        model_type,
        status,
        sort,
        order,
        limit,
        offset,
    )
    return ForecastHistorySchema(
        items=[history_schema(item) for item in items],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.get("/results/{result_id}/export")
async def export_result(
    result_id: UUID,
    user: CurrentUser = Depends(get_current_user),
    repository: ForecastRepository = Depends(get_repository),
) -> StreamingResponse:
    forecast = await _get_result(result_id, user, repository)
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["ticker", "model", "step", "date", "price", "lower", "upper"])
    for point in sorted(forecast.points, key=lambda item: item.step):
        writer.writerow([
            forecast.ticker,
            forecast.model_type,
            point.step,
            point.target_date.isoformat(),
            point.price,
            point.lower,
            point.upper,
        ])
    response = StreamingResponse(iter([output.getvalue()]), media_type="text/csv")
    response.headers["Content-Disposition"] = f'attachment; filename="forecast_{forecast.id}.csv"'
    return response
