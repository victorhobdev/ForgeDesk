from __future__ import annotations

import json

import pytest
from httpx import ASGITransport, AsyncClient

from app.core.config import get_settings
from app.main import app


@pytest.fixture(autouse=True)
def clear_settings_cache():
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


@pytest.mark.asyncio
async def test_provider_registry_reports_safe_configuration_booleans(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DATABASE_URL", "postgresql+asyncpg://test:test@localhost/test_db")
    monkeypatch.setenv("OMNIROUTE_BASE_URL", "https://omniroute.example")
    monkeypatch.setenv("OMNIROUTE_API_KEY", "super-secret-key")

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as client:
        response = await client.get("/registry/providers")

    assert response.status_code == 200
    providers = response.json()
    assert providers == [
        {
            "id": "omniroute",
            "name": "OmniRoute",
            "kind": "llm_gateway",
            "base_url_configured": True,
            "credentials_configured": True,
            "supports_chat": True,
            "supports_json": True,
            "supports_images": False,
            "enabled": True,
            "current_use": "qualification_only",
            "notes": "Used only by the official qualification flow; this registry never calls the provider.",
        }
    ]
    serialized = json.dumps(providers).lower()
    assert "super-secret-key" not in serialized
    assert "omniroute_api_key" not in serialized


@pytest.mark.asyncio
async def test_agent_role_registry_is_catalog_only_without_runtime_enabled(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DATABASE_URL", "postgresql+asyncpg://test:test@localhost/test_db")

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as client:
        response = await client.get("/registry/agent-roles")

    assert response.status_code == 200
    roles = {role["id"]: role for role in response.json()}
    assert set(roles) == {
        "diagnostic_agent",
        "reviewer_agent",
        "provider_runtime_agent",
        "coordinator_agent",
        "control_agent",
        "reviewer",
        "future_execution_agent",
    }
    assert roles["diagnostic_agent"]["enabled"] is True
    assert roles["diagnostic_agent"]["runtime_enabled"] is True
    assert roles["diagnostic_agent"]["allowed_actions"] == ["read_only"]
    assert roles["reviewer_agent"]["enabled"] is True
    assert roles["reviewer_agent"]["runtime_enabled"] is True
    assert roles["reviewer_agent"]["allowed_actions"] == ["read_only"]
    assert all(
        role["runtime_enabled"] is False
        for role_id, role in roles.items()
        if role_id not in {"diagnostic_agent", "reviewer_agent"}
    )
    assert all(role["requires_policy"] is True for role in roles.values())
    assert roles["control_agent"]["category"] == "control"
    assert roles["reviewer_agent"]["category"] == "review"
    assert roles["reviewer"]["category"] == "review"
    assert roles["provider_runtime_agent"]["enabled"] is False
    assert roles["provider_runtime_agent"]["runtime_enabled"] is False
    assert roles["provider_runtime_agent"]["allowed_actions"] == ["read_only"]
    assert roles["coordinator_agent"]["enabled"] is False
    assert roles["coordinator_agent"]["runtime_enabled"] is False
    assert roles["coordinator_agent"]["allowed_actions"] == ["read_only"]
    assert roles["future_execution_agent"]["category"] == "execution"
    assert roles["future_execution_agent"]["status"] == "disabled"
    assert "write_project_files" in roles["future_execution_agent"]["forbidden_actions"]
    assert roles["future_execution_agent"]["allowed_actions"] == []
