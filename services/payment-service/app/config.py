from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    service_name: str = "payment-service"
    log_level: str = "INFO"

    database_url: str
    rabbitmq_url: str
    jwt_secret: str
    payment_failure_rate: float = Field(default=0.1, ge=0.0, le=1.0)
    consumer_enabled: bool = True

    otel_enabled: bool = False
    otel_exporter_otlp_endpoint: str = "http://otel-collector:4318"


@lru_cache
def get_settings() -> Settings:
    return Settings()
