"""
Реестр моделей: сохранение/загрузка артефактов и версионирование.

Файлы моделей — в постоянном Docker-томе model_artifacts (settings.MODEL_ARTIFACTS_DIR),
метаданные — в таблице forecast_models. Схемы artifact:
  naive: не требует файла (параметры в БД)
  arima: {"order": [p,d,q], "last_train_date": iso}  — обучаем заново при прогнозе из активного окна
  gbm:   {"models": {h: serialized}, "feature_names": [...]} в одном joblib-словаре
"""
from __future__ import annotations

import logging
import os
import uuid
from datetime import date, datetime

import joblib

from app.core.config import settings
from app.domain.exceptions import ModelNotFoundError
from app.domain.value_objects import ModelStatus, ModelType

logger = logging.getLogger(__name__)


def artifact_path(ticker: str, model_type: str, version: int) -> str:
    name = f"{ticker}_{model_type}_v{version}.joblib"
    return os.path.join(settings.MODEL_ARTIFACTS_DIR, ticker, name)


def save_artifact(bundle: dict, path: str) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = f"{path}.{uuid.uuid4().hex}.tmp"
    joblib.dump(bundle, tmp)
    os.replace(tmp, path)  # атомарная запись
    logger.info("Saved model artifact %s", path)


def load_artifact(path: str) -> dict:
    if not path or not os.path.exists(path):
        raise ModelNotFoundError("artifact", path or "<none>")
    return joblib.load(path)


async def next_version(session, ticker: str, model_type: str) -> int:
    from sqlalchemy import func, select

    from app.infrastructure.db.models import ForecastModelORM

    q = select(func.max(ForecastModelORM.version)).where(
        ForecastModelORM.ticker == ticker,
        ForecastModelORM.model_type == model_type,
    )
    current = (await session.execute(q)).scalar_one_or_none()
    return (current or 0) + 1


async def get_active_model(session, ticker: str, model_type: str):
    from sqlalchemy import select

    from app.infrastructure.db.models import ForecastModelORM

    q = (
        select(ForecastModelORM)
        .where(
            ForecastModelORM.ticker == ticker,
            ForecastModelORM.model_type == model_type,
            ForecastModelORM.status == ModelStatus.ACTIVE,
        )
        .order_by(ForecastModelORM.version.desc())
        .limit(1)
    )
    return (await session.execute(q)).scalar_one_or_none()


async def activate_model(session, model_id: uuid.UUID) -> None:
    """Транзакционная активация: старая active-версия -> archived."""
    from sqlalchemy import select, update

    from app.infrastructure.db.models import ForecastModelORM

    model = await session.get(ForecastModelORM, model_id)
    if model is None:
        raise ModelNotFoundError(model_id, "")
    await session.execute(
        update(ForecastModelORM)
        .where(
            ForecastModelORM.ticker == model.ticker,
            ForecastModelORM.model_type == model.model_type,
            ForecastModelORM.status == ModelStatus.ACTIVE,
            ForecastModelORM.id != model_id,
        )
        .values(status=ModelStatus.ARCHIVED)
    )
    model.status = ModelStatus.ACTIVE
    model.activated_at = datetime.utcnow()
    await session.flush()
