from celery import Celery
from celery.schedules import crontab

from app.core.config import settings


celery_app = Celery(
    "forecast",
    broker=settings.rabbitmq_url,
    backend=settings.redis_url,
    include=["app.workers.tasks"],
)

celery_app.conf.update(
    task_serializer="json",
    result_serializer="json",
    accept_content=["json"],
    timezone="UTC",
    enable_utc=True,
    task_acks_late=True,
    task_reject_on_worker_lost=True,
    # Отдельная очередь: market-service использует очередь celery по умолчанию,
    # общий брокер не должен доставлять его задачи forecast-worker'у
    task_default_queue="forecast",
    beat_schedule={
        "weekly-retrain-active-models": {
            "task": "app.workers.tasks.retrain_active_models",
            "schedule": crontab(
                day_of_week=settings.CELERY_WEEKLY_RETRAIN_DAY,
                hour=settings.CELERY_WEEKLY_RETRAIN_HOUR,
                minute=0,
            ),
        },
        "retrain-after-new-bars": {
            "task": "app.workers.tasks.retrain_stale_models",
            "schedule": crontab(hour=4, minute=0),
        },
    },
)
