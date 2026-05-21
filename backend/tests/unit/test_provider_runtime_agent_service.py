from __future__ import annotations

from pathlib import Path

import pytest

from app.core.config import Settings
from app.services.provider_runtime_agent_service import ProviderRuntimeAgentService


REPO_ROOT = Path(__file__).resolve().parents[3]


class FakeProviderRuntimeClient:
    def __init__(self) -> None:
        self.calls: list[dict] = []

    async def run_structured(self, *, provider: str, agent_role: str, input_payload: dict) -> dict:
        self.calls.append({"provider": provider, "agent_role": agent_role, "input_payload": input_payload})
        return {
            "output_kind": "structured_review",
            "summary": "Provider analyzed input with super-secret-runtime-token",
            "findings": ["finding with super-secret-runtime-token"],
            "recommendations": ["create a PatchProposal for review"],
            "warnings": [],
        }


def _settings(api_key: str | None = None) -> Settings:
    return Settings(
        _env_file=None,
        database_url="postgresql+asyncpg://user:pass@localhost/db",
        omniroute_base_url="https://omniroute.example",
        omniroute_api_key=api_key,
    )


@pytest.mark.asyncio
async def test_provider_runtime_agent_blocks_without_credential_or_client() -> None:
    view = await ProviderRuntimeAgentService().run(
        settings=_settings(api_key=None),
        confirm_provider_runtime=True,
        agent_role="provider_runtime_agent",
        provider="omniroute",
        task_id=None,
        input_payload={"prompt": "safe"},
    )

    assert view.status == "blocked"
    assert "provider_runtime_credentials_missing" in view.blockers
    assert "provider_runtime_client_unavailable" in view.blockers
    assert view.calls_provider is False
    assert view.applies_changes is False
    assert view.uses_shell is False
    assert view.operates_git is False
    assert view.merge_enabled is False
    assert view.deploy_enabled is False


@pytest.mark.asyncio
async def test_provider_runtime_agent_fake_client_returns_sanitized_structured_review_only() -> None:
    client = FakeProviderRuntimeClient()
    view = await ProviderRuntimeAgentService(provider_client=client).run(
        settings=_settings(api_key="super-secret-runtime-token"),
        confirm_provider_runtime=True,
        agent_role="provider_runtime_agent",
        provider="omniroute",
        task_id=None,
        input_payload={"prompt": "contains token", "secret": "do-not-echo"},
    )

    assert view.status == "succeeded"
    assert view.calls_provider is True
    assert len(client.calls) == 1
    assert view.output_kind == "structured_review"
    assert view.requires_review is True
    assert view.applies_changes is False
    assert view.applies_patch is False
    assert view.writes_project_files is False
    assert view.uses_cli is False
    assert view.uses_shell is False
    assert view.operates_git is False
    assert view.worker_scheduler_queue_enabled is False
    assert "super-secret-runtime-token" not in repr(view)
    assert view.summary == "Provider analyzed input with <redacted>"
    assert view.findings == ["finding with <redacted>"]
    assert view.sanitized_input_summary["top_level_keys"] == ["prompt", "secret"]


def test_provider_runtime_agent_service_has_no_shell_git_or_http_client_calls() -> None:
    source = (REPO_ROOT / "backend" / "app" / "services" / "provider_runtime_agent_service.py").read_text()

    assert "httpx" not in source
    assert "requests" not in source
    assert "subprocess" not in source
    assert "shell=True" not in source
    assert "os.system" not in source
    assert "git push" not in source
    assert "git merge" not in source
