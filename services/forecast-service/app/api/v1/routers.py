from fastapi import APIRouter

from app.api.v1.endpoints.backtests import router as backtests_router
from app.api.v1.endpoints.jobs import router as jobs_router
from app.api.v1.endpoints.models import router as models_router
from app.api.v1.endpoints.results import router as results_router
from app.api.v1.endpoints.roles import router as roles_router


api_router = APIRouter(prefix="/api/v1/forecast")
api_router.include_router(jobs_router)
api_router.include_router(results_router)
api_router.include_router(models_router)
api_router.include_router(backtests_router)
api_router.include_router(roles_router)
