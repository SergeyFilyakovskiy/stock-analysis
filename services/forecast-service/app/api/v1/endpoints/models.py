from uuid import UUID

from fastapi import APIRouter, Depends, Query, status

from app.api.v1.schemas.forecast import (
    ForecastModelListSchema,
    ForecastModelSchema,
    TaskAcceptedSchema,
    TrainModelSchema,
)
from app.api.v1.serializers import model_schema
from app.core.dependencies import get_repository, require_roles
from app.domain.entities import CurrentUser, ModelStatus
from app.domain.exceptions import ModelNotFoundError
from app.infrastructure.db.repositories.forecast_repo import ForecastRepository
from app.workers.tasks import train_models


router = APIRouter(tags=["forecast models"])


@router.get("/models", response_model=ForecastModelListSchema)
async def list_models(
    ticker: str | None = Query(None, max_length=10),
    model_type: str | None = Query(None, pattern="^(naive|arima|hgb)$"),
    status_filter: str | None = Query(None, alias="status", pattern="^(TRAINED|ACTIVE|ARCHIVED)$"),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    user: CurrentUser = Depends(require_roles("user", "analyst", "admin")),
    repository: ForecastRepository = Depends(get_repository),
) -> ForecastModelListSchema:
    items, total = await repository.list_models(
        ticker.upper() if ticker else None,
        model_type,
        status_filter,
        limit,
        offset,
    )
    return ForecastModelListSchema(
        items=[model_schema(item) for item in items],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.get("/compare", response_model=list[ForecastModelSchema])
async def compare_models(
    ticker: str = Query(min_length=1, max_length=10),
    user: CurrentUser = Depends(require_roles("analyst", "admin")),
    repository: ForecastRepository = Depends(get_repository),
) -> list[ForecastModelSchema]:
    items = await repository.active_models(ticker.upper())
    return [model_schema(await repository.get_model(item.id)) for item in items]


@router.post("/models/train", response_model=TaskAcceptedSchema, status_code=status.HTTP_202_ACCEPTED)
async def train_model(
    payload: TrainModelSchema,
    user: CurrentUser = Depends(require_roles("analyst", "admin")),
) -> TaskAcceptedSchema:
    task = train_models.delay(payload.ticker.upper(), payload.model_type)
    return TaskAcceptedSchema(task_id=task.id)


@router.post("/models/{model_id}/activate", response_model=ForecastModelSchema)
async def activate_model(
    model_id: UUID,
    user: CurrentUser = Depends(require_roles("admin")),
    repository: ForecastRepository = Depends(get_repository),
) -> ForecastModelSchema:
    model = await repository.get_model(model_id)
    if model is None:
        raise ModelNotFoundError(f"Model not found: {model_id}")
    await repository.set_model_status(model, ModelStatus.ACTIVE)
    return model_schema(model)


@router.post("/models/{model_id}/archive", response_model=ForecastModelSchema)
async def archive_model(
    model_id: UUID,
    user: CurrentUser = Depends(require_roles("admin")),
    repository: ForecastRepository = Depends(get_repository),
) -> ForecastModelSchema:
    model = await repository.get_model(model_id)
    if model is None:
        raise ModelNotFoundError(f"Model not found: {model_id}")
    await repository.set_model_status(model, ModelStatus.ARCHIVED)
    return model_schema(model)
