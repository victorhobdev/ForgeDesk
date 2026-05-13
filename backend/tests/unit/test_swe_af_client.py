from __future__ import annotations

import httpx
import pytest

from app.core.config import Settings
from app.core.errors import ExternalServiceError
from app.services.swe_af_client import SweAfClient


def _settings() -> Settings:
    return Settings(database_url="postgresql+asyncpg://user:pass@localhost/db")


@pytest.mark.asyncio
async def test_health_returns_exact_aggregated_shape() -> None:
    async def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"ok": True})

    client = SweAfClient(
        settings=_settings(),
        http_client=httpx.AsyncClient(transport=httpx.MockTransport(handler)),
    )

    payload = await client.health()

    assert payload == {
        "status": "ok",
        "detail": None,
        "control_plane": {"status": "ok", "detail": None},
        "planner": {"status": "ok", "detail": None},
        "fast": {"status": "ok", "detail": None},
    }


@pytest.mark.asyncio
async def test_health_returns_disabled_shape_when_checks_disabled() -> None:
    client = SweAfClient(
        settings=Settings(
            database_url="postgresql+asyncpg://user:pass@localhost/db",
            swe_health_enabled=False,
        )
    )

    payload = await client.health()

    assert payload == {
        "status": "disabled",
        "detail": "SWE health checks disabled by configuration.",
        "control_plane": {"status": "disabled", "detail": "SWE health checks disabled by configuration."},
        "planner": {"status": "disabled", "detail": "SWE health checks disabled by configuration."},
        "fast": {"status": "disabled", "detail": "SWE health checks disabled by configuration."},
    }


@pytest.mark.asyncio
async def test_health_maps_dependency_errors() -> None:
    async def handler(request: httpx.Request) -> httpx.Response:
        if request.url.port == 8080:
            return httpx.Response(503, json={"detail": "down"})
        return httpx.Response(200, json={"ok": True})

    client = SweAfClient(
        settings=_settings(),
        http_client=httpx.AsyncClient(transport=httpx.MockTransport(handler)),
    )

    payload = await client.health()

    assert payload == {
        "status": "error",
        "detail": "One or more SWE-AF dependencies are unavailable.",
        "control_plane": {"status": "error", "detail": "HTTP 503"},
        "planner": {"status": "ok", "detail": None},
        "fast": {"status": "ok", "detail": None},
    }


@pytest.mark.asyncio
async def test_health_maps_http_client_errors_to_dependency_detail() -> None:
    async def handler(request: httpx.Request) -> httpx.Response:
        if request.url.port == 8003:
            raise httpx.ConnectError("planner offline", request=request)
        return httpx.Response(200, json={"ok": True})

    client = SweAfClient(
        settings=_settings(),
        http_client=httpx.AsyncClient(transport=httpx.MockTransport(handler)),
    )

    payload = await client.health()

    assert payload == {
        "status": "error",
        "detail": "One or more SWE-AF dependencies are unavailable.",
        "control_plane": {"status": "ok", "detail": None},
        "planner": {"status": "error", "detail": "planner offline"},
        "fast": {"status": "ok", "detail": None},
    }


@pytest.mark.asyncio
async def test_create_safe_run_sends_exact_payload_contract() -> None:
    captured: dict[str, object] = {}

    async def handler(request: httpx.Request) -> httpx.Response:
        captured["method"] = request.method
        captured["path"] = request.url.path
        captured["json"] = __import__("json").loads(request.content.decode())
        return httpx.Response(200, json={"execution_id": "remote-123", "status": "submitted"})

    client = SweAfClient(
        settings=_settings(),
        http_client=httpx.AsyncClient(transport=httpx.MockTransport(handler)),
    )

    payload = await client.create_safe_run(
        goal="Implement execution lifecycle",
        repo_path="/workspace/forgedesk",
        model="omniroute/cx/gpt-5.4",
    )

    assert payload == {"execution_id": "remote-123", "status": "submitted"}
    assert captured == {
        "method": "POST",
        "path": "/api/v1/execute/async/swe-planner.build",
        "json": {
            "input": {
                "goal": "Implement execution lifecycle",
                "repo_path": "/workspace/forgedesk",
                "config": {
                    "runtime": "open_code",
                    "models": {"default": "omniroute/cx/gpt-5.4"},
                    "enable_github_pr": False,
                    "check_ci": False,
                    "enable_learning": False,
                    "max_concurrent_issues": 1,
                },
            }
        },
    }


@pytest.mark.asyncio
async def test_get_execution_raises_external_service_error_on_non_2xx() -> None:
    async def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(502, json={"detail": "bad gateway"})

    client = SweAfClient(
        settings=_settings(),
        http_client=httpx.AsyncClient(transport=httpx.MockTransport(handler)),
    )

    with pytest.raises(ExternalServiceError, match="SWE-AF request failed with HTTP 502."):
        await client.get_execution("remote-123")
