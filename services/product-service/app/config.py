from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    service_name: str = "product-service"
    log_level: str = "INFO"

    database_url: str
    redis_url: str
    jwt_secret: str
    # Shared secret for service-to-service calls (order-service -> reserve/release).
    internal_api_token: str
    product_cache_ttl_seconds: int = 60

    otel_enabled: bool = False
    otel_exporter_otlp_endpoint: str = "http://otel-collector:4318"


@lru_cache
def get_settings() -> Settings:
    return Settings()
