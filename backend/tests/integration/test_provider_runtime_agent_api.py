from __future__ import annotations

import pytest
from httpx import ASGITransport, AsyncClient

from app.api.routes import provider_runtime_agent as provider_runtime_agent_routes
from app.core.config import get_settings
from app.main import app


class FakeProviderRuntimeClient:
    def __init__(self) -> None:
        self.calls: list[dict] = []

    async def run_structured(self, *, provider: str, agent_role: str, input_payload: dict) -> dict:
        self.calls.append({"provider": provider, "agent_role": agent_role, "input_payload": input_payload})
        return {
            "output_kind": "structured_review",
            "summary": "ready with super-secret-runtime-token",
            "findings": ["safe finding"],
            "recommendations": ["route output through PatchReview"],
        }


@pytest.fixture(autouse=True)
def clear_settings_cache():
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


@pytest.mark.asyncio
async def test_provider_runtime_agent_endpoint_blocks_without_runtime_client(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DATABASE_URL", "postgresql+asyncpg://test:test@localhost/test_db")
    monkeypatch.setenv("OMNIROUTE_API_KEY", "")
    provider_runtime_agent_routes.provider_runtime_agent_service.provider_client = None

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as client:
        response = await client.post(
            "/provider-runtime-agent/invocations",
            json={
                "confirm_provider_runtime": True,
                "agent_role": "provider_runtime_agent",
                "provider": "omniroute",
                "input": {"prompt": "safe"},
            },
        )

    assert response.status_code == 201, response.text
    body = response.json()
    assert body["status"] == "blocked"
    assert "provider_runtime_credentials_missing" in body["blockers"]
    assert "provider_runtime_client_unavailable" in body["blockers"]
    assert body["calls_provider"] is False
    assert body["applies_changes"] is False
    assert body["uses_shell"] is False
    assert body["deploy_enabled"] is False


@pytest.mark.asyncio
async def test_provider_runtime_agent_endpoint_uses_fake_client_without_leaking_secret(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("DATABASE_URL", "postgresql+asyncpg://test:test@localhost/test_db")
    monkeypatch.setenv("OMNIROUTE_API_KEY", "super-secret-runtime-token")
    fake_client = FakeProviderRuntimeClient()
    provider_runtime_agent_routes.provider_runtime_agent_service.provider_client = fake_client

    try:
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://testserver") as client:
            response = await client.post(
                "/provider-runtime-agent/invocations",
                json={
                    "confirm_provider_runtime": True,
                    "agent_role": "provider_runtime_agent",
                    "provider": "omniroute",
                    "input": {"prompt": "safe", "token": "do-not-return"},
                },
            )
    finally:
        provider_runtime_agent_routes.provider_runtime_agent_service.provider_client = None

    assert response.status_code == 201, response.text
    body = response.json()
    assert body["status"] == "succeeded"
    assert body["calls_provider"] is True
    assert body["requires_review"] is True
    assert body["applies_changes"] is False
    assert body["applies_patch"] is False
    assert body["operates_git"] is False
    assert body["merge_enabled"] is False
    assert body["deploy_enabled"] is False
    assert body["worker_scheduler_queue_enabled"] is False
    assert body["summary"] == "ready with <redacted>"
    assert "super-secret-runtime-token" not in response.text
    assert body["sanitized_input_summary"]["top_level_keys"] == ["prompt", "token"]
    assert len(fake_client.calls) == 1
