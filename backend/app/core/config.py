"""Runtime configuration. Defaults are for the local demo only."""

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "postgresql+psycopg://fraudpulse:fraudpulse@127.0.0.1:5432/fraudpulse"
    redis_url: str = "redis://127.0.0.1:6379/0"
    jwt_secret: str = "demo-only-not-a-production-secret"
    jwt_expire_minutes: int = 720
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"
    rate_limit_per_minute: int = 300
    login_rate_limit_per_minute: int = 20
    explain_poller: bool = True
    auto_seed: bool = True
    operational_timezone: str = "UTC"
    daily_alert_cap: int = 100

    @property
    def cors_origin_list(self) -> list[str]:
        return [item.strip() for item in self.cors_origins.split(",") if item.strip()]


settings = Settings()
