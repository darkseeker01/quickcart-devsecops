from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    service_name: str = "order-service"
    log_level: str = "INFO"

    database_url: str
    rabbitmq_url: str
    jwt_secret: str
    internal_api_token: str
    product_service_url: str = "http://product-service:8002"
    http_timeout_seconds: float = 5.0
    consumer_enabled: bool = True

    otel_enabled: bool = False
    otel_exporter_otlp_endpoint: str = "http://otel-collector:4318"


@lru_cache
def get_settings() -> Settings:
    return Settings()
