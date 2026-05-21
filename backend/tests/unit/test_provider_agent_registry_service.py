from pathlib import Path

from app.core.config import Settings
from app.services.provider_agent_registry_service import ProviderAgentRegistryService


REPO_ROOT = Path(__file__).resolve().parents[3]


def test_provider_registry_uses_safe_booleans_without_secret_values() -> None:
    service = ProviderAgentRegistryService()
    settings = Settings(
        _env_file=None,
        database_url="postgresql+asyncpg://user:pass@localhost/db",
        omniroute_base_url="https://omniroute.example",
        omniroute_api_key="secret-value",
    )

    providers = service.list_providers(settings)

    assert len(providers) == 1
    provider = providers[0]
    assert provider.id == "omniroute"
    assert provider.current_use == "qualification_only"
    assert provider.base_url_configured is True
    assert provider.credentials_configured is True
    assert provider.enabled is True
    assert "secret-value" not in provider.model_dump_json()


def test_agent_registry_exposes_only_diagnostic_agent_as_runtime_enabled() -> None:
    service = ProviderAgentRegistryService()

    roles = {role.id: role for role in service.list_agent_roles()}

    assert set(roles) == {
        "diagnostic_agent",
        "reviewer_agent",
        "provider_runtime_agent",
        "coordinator_agent",
        "control_agent",
        "reviewer",
        "future_execution_agent",
    }
    assert roles["diagnostic_agent"].enabled is True
    assert roles["diagnostic_agent"].runtime_enabled is True
    assert roles["diagnostic_agent"].allowed_actions == ["read_only"]
    assert roles["reviewer_agent"].enabled is True
    assert roles["reviewer_agent"].runtime_enabled is True
    assert roles["reviewer_agent"].allowed_actions == ["read_only"]
    assert all(
        role.runtime_enabled is False
        for role_id, role in roles.items()
        if role_id not in {"diagnostic_agent", "reviewer_agent"}
    )
    assert roles["provider_runtime_agent"].enabled is False
    assert roles["provider_runtime_agent"].allowed_actions == ["read_only"]
    assert roles["coordinator_agent"].enabled is False
    assert roles["coordinator_agent"].allowed_actions == ["read_only"]
    assert roles["future_execution_agent"].category == "execution"
    assert roles["future_execution_agent"].status == "disabled"
    assert roles["future_execution_agent"].allowed_actions == []


def test_registry_service_has_no_runtime_provider_or_git_calls() -> None:
    source = (REPO_ROOT / "backend" / "app" / "services" / "provider_agent_registry_service.py").read_text()

    assert "httpx" not in source
    assert "requests" not in source
    assert "subprocess" not in source
    assert "Popen" not in source
    assert "asyncio.create_subprocess" not in source
    assert "git_service" not in source
