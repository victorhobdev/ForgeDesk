from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_env: str = "local"
    app_host: str = "127.0.0.1"
    app_port: int = 9000
    database_url: str
    swe_af_base_url: str = "http://localhost:8080"
    swe_planner_health_url: str = "http://localhost:8003/health"
    swe_fast_health_url: str = "http://localhost:8004/health"
    swe_health_enabled: bool = True
    default_runtime: str = "open_code"
    default_model: str = "omniroute/cx/gpt-5.4"
    omniroute_base_url: str | None = None
    omniroute_api_key: str | None = None
    default_ask_model: str = "cx/gpt-5.4"
    ask_context_max_bytes: int = 24000
    allowed_projects_root: str | None = None
    backend_cors_origin: str = "http://localhost:3000"


@lru_cache
def get_settings() -> Settings:
    return Settings()
