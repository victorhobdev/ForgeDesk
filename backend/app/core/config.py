from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_env: str = "local"
    app_host: str = "127.0.0.1"
    app_port: int = 9000
    database_url: str
    allowed_projects_root: str | None = None
    backend_cors_origin: str = "http://localhost:3000"
    omniroute_base_url: str | None = None
    omniroute_api_key: str | None = None
    default_qualification_model: str = "cx/gpt-5.4-mini"
    autonomous_agent_provider: str = "omniroute"
    autonomous_agent_model: str = "cx/gpt-5.4-mini"
    autonomous_agent_use_fake_provider: bool = False
    autonomous_agent_max_prompt_bytes: int = 20000
    autonomous_agent_max_provider_output_bytes: int = 200000
    autonomous_agent_provider_timeout_seconds: int = 30
    autonomous_agent_enabled: bool = True
    autonomous_agent_allow_file_write: bool = True
    autonomous_agent_allow_project_commands: bool = True
    autonomous_agent_allow_git_commit: bool = True
    autonomous_agent_allow_remote_pr: bool = True
    autonomous_agent_allow_merge: bool = False
    autonomous_agent_allow_deploy: bool = False
    autonomous_agent_max_iterations: int = 3
    autonomous_agent_command_timeout_seconds: int = 120
    autonomous_agent_output_limit_bytes: int = 20000
    autonomous_agent_max_files_read: int = 20
    autonomous_agent_max_files_changed: int = 10


@lru_cache
def get_settings() -> Settings:
    return Settings()
