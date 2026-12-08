from pathlib import Path

from pydantic import Field
from pydantic.types import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


ENV_FILE = Path(__file__).parent.parent.parent.parent.parent / ".env"


class Config(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=ENV_FILE if ENV_FILE.exists() else None,
        case_sensitive=True,
        extra="ignore",
    )

    APP_NAME: str = Field(default="forecast-service", validation_alias="APP_NAME")
    DEBUG: bool = Field(default=False, validation_alias="DEBUG")

    POSTGRES_USER: str = Field(validation_alias="POSTGRES_USER")
    POSTGRES_PASSWORD: SecretStr = Field(validation_alias="POSTGRES_PASSWORD")
    POSTGRES_HOST: str = Field(validation_alias="POSTGRES_HOST")
    POSTGRES_PORT: int = Field(validation_alias="POSTGRES_PORT")
    POSTGRES_DB_NAME: str = Field(default="forecast_db", validation_alias="POSTGRES_FORECAST_DB")

    REDIS_PASSWORD: SecretStr = Field(validation_alias="REDIS_PASSWORD")
    REDIS_HOST: str = Field(validation_alias="REDIS_HOST")
    REDIS_PORT: str = Field(validation_alias="REDIS_PORT")
    REDIS_DB: str = Field(default="6", validation_alias="REDIS_FORECAST_DB")

    RABBITMQ_USER: str = Field(validation_alias="RABBITMQ_USER")
    RABBITMQ_PASSWORD: SecretStr = Field(validation_alias="RABBITMQ_PASSWORD")
    RABBITMQ_HOST: str = Field(validation_alias="RABBITMQ_HOST")
    RABBITMQ_PORT: int = Field(validation_alias="RABBITMQ_PORT")

    MARKET_SERVICE_HOST: str = Field(default="market-service", validation_alias="MARKET_SERVICE_HOST")
    MARKET_SERVICE_PORT: int = Field(default=50051, validation_alias="MARKET_SERVICE_PORT")
    GRPC_TIMEOUT: float = Field(default=15.0, validation_alias="GRPC_TIMEOUT")

    MODEL_STORAGE_PATH: str = Field(default="/data/models", validation_alias="MODEL_STORAGE_PATH")
    MIN_HISTORY_LENGTH: int = Field(default=250, validation_alias="FORECAST_MIN_HISTORY")
    MAX_HORIZON: int = Field(default=20, validation_alias="FORECAST_MAX_HORIZON")
    HISTORY_YEARS: int = Field(default=4, validation_alias="FORECAST_HISTORY_YEARS")
    RETRAIN_NEW_BARS: int = Field(default=5, validation_alias="FORECAST_RETRAIN_NEW_BARS")
    CELERY_WEEKLY_RETRAIN_DAY: str = Field(default="sun", validation_alias="FORECAST_RETRAIN_DAY")
    CELERY_WEEKLY_RETRAIN_HOUR: int = Field(default=3, validation_alias="FORECAST_RETRAIN_HOUR")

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
    def redis_url(self) -> str:
        return (
            f"redis://:{self.REDIS_PASSWORD.get_secret_value()}"
            f"@{self.REDIS_HOST}:{self.REDIS_PORT}/{self.REDIS_DB}"
        )

    @property
    def rabbitmq_url(self) -> str:
        return (
            f"amqp://{self.RABBITMQ_USER}:"
            f"{self.RABBITMQ_PASSWORD.get_secret_value()}"
            f"@{self.RABBITMQ_HOST}:{self.RABBITMQ_PORT}/"
        )


settings = Config()  # type: ignore
