from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    service_name: str = "user-service"
    log_level: str = "INFO"

    database_url: str
    jwt_secret: str
    jwt_expire_minutes: int = 60
    bcrypt_rounds: int = 12

    # Only used by `python -m app.seed`
    admin_email: str | None = None
    admin_password: str | None = None

    otel_enabled: bool = False
    otel_exporter_otlp_endpoint: str = "http://otel-collector:4318"


@lru_cache
def get_settings() -> Settings:
    return Settings()
