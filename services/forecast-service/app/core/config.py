from __future__ import annotations

from pathlib import Path

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


ENV_FILE = Path(__file__).parent.parent.parent.parent.parent / ".env"


class Config(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=ENV_FILE if ENV_FILE.exists() else None,
        case_sensitive=True,
        extra="ignore",
    )

    # App
    APP_NAME: str = Field(default="forecast-service", validation_alias="APP_NAME")
    DEBUG: bool = Field(default=False, validation_alias="DEBUG")

    # PostgreSQL (forecast_db)
    POSTGRES_USER: str = Field(validation_alias="POSTGRES_USER")
    POSTGRES_PASSWORD: SecretStr = Field(validation_alias="POSTGRES_PASSWORD")
    POSTGRES_HOST: str = Field(validation_alias="POSTGRES_HOST")
    POSTGRES_PORT: int = Field(validation_alias="POSTGRES_PORT")
    POSTGRES_DB_NAME: str = Field(validation_alias="POSTGRES_FORECAST_DB")

    # Redis
    REDIS_PASSWORD: SecretStr = Field(validation_alias="REDIS_PASSWORD")
    REDIS_HOST: str = Field(validation_alias="REDIS_HOST")
    REDIS_PORT: str = Field(validation_alias="REDIS_PORT")
    REDIS_DB: str = Field(validation_alias="REDIS_FORECAST_DB")

    # RabbitMQ (публикация forecast.completed для notification-service)
    RABBITMQ_USER: str = Field(validation_alias="RABBITMQ_USER")
    RABBITMQ_PASSWORD: SecretStr = Field(validation_alias="RABBITMQ_PASSWORD")
    RABBITMQ_HOST: str = Field(validation_alias="RABBITMQ_HOST")
    RABBITMQ_PORT: int = Field(validation_alias="RABBITMQ_PORT")
    RABBITMQ_EXCHANGE: str = Field(
        default="forecast.events", validation_alias="RABBITMQ_EXCHANGE"
    )

    # JWT (проверка ролей на стороне сервиса; секрет тот же, что у auth-service)
    jwt_secret: SecretStr = Field(validation_alias="JWT_SECRET")
    jwt_algorithm: str = Field(validation_alias="JWT_ALGORITHM")

    # gRPC → market-service
    MARKET_SERVICE_HOST: str = Field(
        default="market-service", validation_alias="MARKET_SERVICE_HOST"
    )
    MARKET_SERVICE_PORT: int = Field(
        default=50051, validation_alias="MARKET_SERVICE_PORT"
    )
    GRPC_TIMEOUT: float = Field(default=10.0, validation_alias="GRPC_TIMEOUT")

    # ML / forecasting
    MIN_HISTORY_OBSERVATIONS: int = Field(
        default=250, validation_alias="FORECAST_MIN_HISTORY"
    )
    MAX_HORIZON_DAYS: int = Field(
        default=20, validation_alias="FORECAST_MAX_HORIZON"
    )
    MODEL_ARTIFACTS_DIR: str = Field(
        default="/app/models", validation_alias="MODEL_ARTIFACTS_DIR"
    )
    RETRAIN_NEW_CANDLES_THRESHOLD: int = Field(
        default=5, validation_alias="FORECAST_RETRAIN_THRESHOLD"
    )

    # Celery
    CELERY_RESULT_BACKEND_DB: str = Field(
        default="3", validation_alias="CELERY_RESULT_BACKEND_DB"
    )
    CELERY_RETRAIN_WEEKDAY: int = Field(
        default=6, validation_alias="CELERY_RETRAIN_WEEKDAY"
    )  # воскресенье
    CELERY_RETRAIN_HOUR: int = Field(
        default=3, validation_alias="CELERY_RETRAIN_HOUR"
    )

    # ── Computed URLs ──────────────────────────────────────────────────────────

    @property
    def db_async_url(self) -> str:
        return (
            f"postgresql+asyncpg://{self.POSTGRES_USER}:"
            f"{self.POSTGRES_PASSWORD.get_secret_value()}"
            f"@{self.POSTGRES_HOST}:{self.POSTGRES_PORT}/{self.POSTGRES_DB_NAME}"
        )

    @property
    def db_migrations_url(self) -> str:
        return (
            f"postgresql+psycopg2://{self.POSTGRES_USER}:"
            f"{self.POSTGRES_PASSWORD.get_secret_value()}"
            f"@{self.POSTGRES_HOST}:{self.POSTGRES_PORT}/{self.POSTGRES_DB_NAME}"
        )

    @property
    def db_migrations_url(self) -> str:
        return self.db_sync_url

    @property
    def redis_url(self) -> str:
        return (
            f"redis://:{self.REDIS_PASSWORD.get_secret_value()}"
            f"@{self.REDIS_HOST}:{self.REDIS_PORT}/{self.REDIS_DB}"
        )

    @property
    def redis_celery_url(self) -> str:
        return (
            f"redis://:{self.REDIS_PASSWORD.get_secret_value()}"
            f"@{self.REDIS_HOST}:{self.REDIS_PORT}/{self.CELERY_RESULT_BACKEND_DB}"
        )

    @property
    def rabbitmq_url(self) -> str:
        return (
            f"amqp://{self.RABBITMQ_USER}:"
            f"{self.RABBITMQ_PASSWORD.get_secret_value()}"
            f"@{self.RABBITMQ_HOST}:{self.RABBITMQ_PORT}/"
        )


settings = Config()  # type: ignore
