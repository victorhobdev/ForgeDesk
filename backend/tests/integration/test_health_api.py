from __future__ import annotations

from uuid import uuid4

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient

from app.api.deps import get_session
from app.core.config import get_settings
from app.main import app
from app.schemas.health import HealthDependencyStatus, SweAfHealthResponse
from app.services.swe_af_client import SweAfClient


class FailingSession:
    async def execute(self, statement):
        raise RuntimeError("database unavailable")

    async def close(self) -> None:
        return None


@pytest_asyncio.fixture
async def api_client(memory_db_session, monkeypatch: pytest.MonkeyPatch):
    original_execute = memory_db_session.execute

    async def execute_with_health_support(statement):
        if statement.__class__.__name__ == "TextClause":
            return object()
        return await original_execute(statement)

    async def override_get_session():
        yield memory_db_session

    monkeypatch.setenv("DATABASE_URL", "postgresql+asyncpg://test:test@localhost/test_db")
    get_settings.cache_clear()
    memory_db_session.execute = execute_with_health_support
    app.dependency_overrides[get_session] = override_get_session

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as client:
        yield client

    app.dependency_overrides.clear()
    get_settings.cache_clear()


def _healthy_swe_af_payload() -> dict[str, object]:
    return SweAfHealthResponse(
        status="ok",
        detail=None,
        control_plane=HealthDependencyStatus(status="ok", detail=None),
        planner=HealthDependencyStatus(status="ok", detail=None),
        fast=HealthDependencyStatus(status="ok", detail=None),
    ).model_dump(mode="json")


@pytest.mark.asyncio
async def test_health_returns_ok_when_database_and_swe_af_are_healthy(
    api_client: AsyncClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def fake_health(self) -> dict[str, object]:
        return _healthy_swe_af_payload()

    monkeypatch.setattr(SweAfClient, "health", fake_health)

    response = await api_client.get("/health")

    assert response.status_code == 200
    assert response.json() == {
        "status": "ok",
        "database": {"status": "ok", "detail": None},
        "swe_af": _healthy_swe_af_payload(),
    }


@pytest.mark.asyncio
async def test_health_returns_degraded_when_database_check_fails(monkeypatch: pytest.MonkeyPatch) -> None:
    failing_session = FailingSession()

    async def override_get_session():
        yield failing_session

    async def fake_health(self) -> dict[str, object]:
        return _healthy_swe_af_payload()

    monkeypatch.setenv("DATABASE_URL", "postgresql+asyncpg://test:test@localhost/test_db")
    get_settings.cache_clear()
    monkeypatch.setattr(SweAfClient, "health", fake_health)
    app.dependency_overrides[get_session] = override_get_session

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as client:
        response = await client.get("/health")

    app.dependency_overrides.clear()
    get_settings.cache_clear()

    assert response.status_code == 200
    assert response.json() == {
        "status": "degraded",
        "database": {"status": "error", "detail": "database unavailable"},
        "swe_af": _healthy_swe_af_payload(),
    }


@pytest.mark.asyncio
async def test_health_returns_degraded_when_swe_af_is_degraded(
    api_client: AsyncClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def fake_health(self) -> dict[str, object]:
        return {
            "status": "error",
            "detail": "One or more SWE-AF dependencies are unavailable.",
            "control_plane": {"status": "ok", "detail": None},
            "planner": {"status": "error", "detail": "planner offline"},
            "fast": {"status": "ok", "detail": None},
        }

    monkeypatch.setattr(SweAfClient, "health", fake_health)

    response = await api_client.get("/health")

    assert response.status_code == 200
    assert response.json() == {
        "status": "degraded",
        "database": {"status": "ok", "detail": None},
        "swe_af": {
            "status": "error",
            "detail": "One or more SWE-AF dependencies are unavailable.",
            "control_plane": {"status": "ok", "detail": None},
            "planner": {"status": "error", "detail": "planner offline"},
            "fast": {"status": "ok", "detail": None},
        },
    }


@pytest.mark.asyncio
async def test_health_response_shape_and_request_validation_normalization(
    api_client: AsyncClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def fake_health(self) -> dict[str, object]:
        return _healthy_swe_af_payload()

    monkeypatch.setattr(SweAfClient, "health", fake_health)

    response = await api_client.get("/health")

    assert response.status_code == 200
    body = response.json()
    assert set(body) == {"status", "database", "swe_af"}
    assert set(body["database"]) == {"status", "detail"}
    assert set(body["swe_af"]) == {"status", "detail", "control_plane", "planner", "fast"}
    assert set(body["swe_af"]["control_plane"]) == {"status", "detail"}
    assert set(body["swe_af"]["planner"]) == {"status", "detail"}
    assert set(body["swe_af"]["fast"]) == {"status", "detail"}

    validation_response = await api_client.post(
        f"/chats/{uuid4()}/messages",
        json={"role": "user", "content": "hello", "create_execution": True},
    )

    assert validation_response.status_code == 422
    assert validation_response.json() == {
        "code": "validation_error",
        "detail": "Value error, execution is required when create_execution is true",
    }
