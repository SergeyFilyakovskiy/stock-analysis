from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from prometheus_fastapi_instrumentator import Instrumentator

from app.api.v1.routers import api_router
from app.core.config import settings
from app.domain.exceptions import (
    AccessDeniedError,
    ForecastNotFoundError,
    ForecastServiceError,
    InsufficientHistoryError,
    InvalidOHLCVError,
    JobNotFoundError,
    MarketServiceError,
    ModelNotFoundError,
    ModelTrainingError,
)
from app.infrastructure.db.session import engine


@asynccontextmanager
async def lifespan(app: FastAPI):
    yield
    await engine.dispose()


app = FastAPI(
    version="1.0.0",
    title=settings.APP_NAME,
    lifespan=lifespan,
    docs_url="/api/v1/forecast/docs",
    openapi_url="/api/v1/forecast/openapi.json",
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)
app.include_router(api_router)
Instrumentator().instrument(app).expose(app)


@app.exception_handler(InsufficientHistoryError)
async def insufficient_history(request: Request, error: InsufficientHistoryError):
    return JSONResponse(status_code=422, content={"detail": str(error), "code": error.code})


@app.exception_handler(ForecastNotFoundError)
@app.exception_handler(JobNotFoundError)
@app.exception_handler(ModelNotFoundError)
async def not_found(request: Request, error: ForecastServiceError):
    return JSONResponse(status_code=404, content={"detail": str(error)})


@app.exception_handler(AccessDeniedError)
async def access_denied(request: Request, error: AccessDeniedError):
    return JSONResponse(status_code=403, content={"detail": str(error)})


@app.exception_handler(MarketServiceError)
async def market_unavailable(request: Request, error: MarketServiceError):
    return JSONResponse(status_code=503, content={"detail": str(error)})


@app.exception_handler(InvalidOHLCVError)
@app.exception_handler(ModelTrainingError)
async def invalid_data(request: Request, error: ForecastServiceError):
    return JSONResponse(status_code=422, content={"detail": str(error)})


@app.get("/health", tags=["health"])
@app.get("/api/v1/forecast/health", tags=["health"])
async def health():
    return {"status": "healthy", "service": settings.APP_NAME}
