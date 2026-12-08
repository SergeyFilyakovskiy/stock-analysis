from uuid import UUID

from fastapi import APIRouter, Depends, status

from app.api.v1.schemas.forecast import BacktestAcceptedSchema, BacktestSchema, CreateBacktestSchema, ModelMetricSchema
from app.core.dependencies import ensure_owner, get_db_session, get_repository, require_roles
from app.domain.entities import CurrentUser
from app.domain.exceptions import ForecastNotFoundError
from app.infrastructure.db.models import BacktestRunModel
from app.infrastructure.db.repositories.forecast_repo import ForecastRepository
from app.workers.tasks import run_backtest


router = APIRouter(prefix="/backtests", tags=["backtesting"])


@router.post("", response_model=BacktestAcceptedSchema, status_code=status.HTTP_202_ACCEPTED)
async def create_backtest(
    payload: CreateBacktestSchema,
    user: CurrentUser = Depends(require_roles("analyst", "admin")),
    session=Depends(get_db_session),
) -> BacktestAcceptedSchema:
    repository = ForecastRepository(session)
    run = await repository.create_backtest(BacktestRunModel(
        user_id=user.user_id,
        ticker=payload.ticker.upper(),
        model_type=payload.model_type,
        horizon=payload.horizon,
        origins=payload.origins,
    ))
    await session.commit()
    task = run_backtest.delay(str(run.id))
    return BacktestAcceptedSchema(id=run.id, task_id=task.id, status=run.status)


@router.get("/{run_id}", response_model=BacktestSchema)
async def get_backtest(
    run_id: UUID,
    user: CurrentUser = Depends(require_roles("analyst", "admin")),
    repository: ForecastRepository = Depends(get_repository),
) -> BacktestSchema:
    run = await repository.get_backtest(run_id)
    if run is None:
        raise ForecastNotFoundError(f"Backtest not found: {run_id}")
    ensure_owner(run.user_id, user)
    metrics = await repository.backtest_metrics(run.id)
    return BacktestSchema(
        id=run.id,
        ticker=run.ticker,
        model_type=run.model_type,
        horizon=run.horizon,
        origins=run.origins,
        status=run.status,
        error=run.error,
        period_start=run.period_start,
        period_end=run.period_end,
        created_at=run.created_at,
        completed_at=run.completed_at,
        metrics=[ModelMetricSchema.model_validate(metric) for metric in metrics],
    )
