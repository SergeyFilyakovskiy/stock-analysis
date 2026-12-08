from uuid import UUID

from fastapi import APIRouter, Depends, Header, Query, status

from app.api.v1.schemas.forecast import CreateForecastJobSchema, ForecastJobListSchema, ForecastJobSchema
from app.api.v1.serializers import job_schema
from app.application.commands.create_forecast_job import CreateForecastJobCommand, CreateForecastJobHandler
from app.core.dependencies import ensure_owner, get_current_user, get_db_session, get_repository, require_roles
from app.domain.entities import CurrentUser
from app.domain.exceptions import JobNotFoundError
from app.infrastructure.db.repositories.forecast_repo import ForecastRepository


router = APIRouter(prefix="/jobs", tags=["forecast jobs"])


@router.post("", response_model=ForecastJobSchema, status_code=status.HTTP_202_ACCEPTED)
async def create_job(
    payload: CreateForecastJobSchema,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key", max_length=100),
    user: CurrentUser = Depends(get_current_user),
    session=Depends(get_db_session),
) -> ForecastJobSchema:
    job = await CreateForecastJobHandler(session).handle(CreateForecastJobCommand(
        user_id=user.user_id,
        ticker=payload.ticker,
        model_type=payload.model_type,
        horizon=payload.horizon,
        idempotency_key=idempotency_key,
    ))
    return job_schema(job)


@router.get("", response_model=ForecastJobListSchema)
async def list_jobs(
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
    user: CurrentUser = Depends(require_roles("admin")),
    repository: ForecastRepository = Depends(get_repository),
) -> ForecastJobListSchema:
    jobs, total = await repository.list_jobs(limit, offset)
    return ForecastJobListSchema(
        items=[job_schema(job) for job in jobs],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.get("/{job_id}", response_model=ForecastJobSchema)
async def get_job(
    job_id: UUID,
    user: CurrentUser = Depends(get_current_user),
    repository: ForecastRepository = Depends(get_repository),
) -> ForecastJobSchema:
    job = await repository.get_job(job_id)
    if job is None:
        raise JobNotFoundError(f"Forecast job not found: {job_id}")
    ensure_owner(job.user_id, user)
    forecast = await repository.get_forecast_by_job(job.id)
    return job_schema(job, forecast.id if forecast else None)
