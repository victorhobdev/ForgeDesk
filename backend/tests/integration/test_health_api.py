from __future__ import annotations

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient

from app.api.deps import get_session
from app.core.config import get_settings
from app.main import app


class FailingSession:
    def __init__(self, message: str = "database unavailable"):
        self.message = message

    async def execute(self, statement):
        raise RuntimeError(self.message)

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


@pytest.mark.asyncio
async def test_health_returns_ok_when_database_is_healthy(api_client: AsyncClient) -> None:
    response = await api_client.get("/health")

    assert response.status_code == 200
    assert response.json() == {
        "status": "ok",
        "database": {"status": "ok", "detail": None},
    }


@pytest.mark.asyncio
async def test_health_returns_degraded_when_database_check_fails(monkeypatch: pytest.MonkeyPatch) -> None:
    failing_session = FailingSession(
        "could not connect to postgresql://user:password@db.internal:5432/forgedesk"
    )

    async def override_get_session():
        yield failing_session

    monkeypatch.setenv("DATABASE_URL", "postgresql+asyncpg://test:test@localhost/test_db")
    get_settings.cache_clear()
    app.dependency_overrides[get_session] = override_get_session

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as client:
        response = await client.get("/health")

    app.dependency_overrides.clear()
    get_settings.cache_clear()

    assert response.status_code == 200
    assert response.json() == {
        "status": "degraded",
        "database": {"status": "error", "detail": "database_unavailable"},
    }
    serialized = str(response.json()).lower()
    assert "password" not in serialized
    assert "db.internal" not in serialized
    assert "postgresql://" not in serialized


@pytest.mark.asyncio
async def test_health_response_shape(api_client: AsyncClient) -> None:
    response = await api_client.get("/health")

    assert response.status_code == 200
    body = response.json()
    assert set(body) == {"status", "database"}
    assert set(body["database"]) == {"status", "detail"}


@pytest.mark.asyncio
async def test_diagnostics_returns_read_only_status_without_secrets(
    api_client: AsyncClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("OMNIROUTE_BASE_URL", "https://omniroute.example")
    monkeypatch.setenv("OMNIROUTE_API_KEY", "super-secret-key")
    get_settings.cache_clear()

    response = await api_client.get("/diagnostics")

    assert response.status_code == 200
    body = response.json()
    assert body == {
        "status": "ok",
        "app_env": "local",
        "database": {"status": "ok", "detail": None},
        "providers": {
            "omniroute": {
                "configured": True,
                "base_url_configured": True,
                "credentials_configured": True,
            }
        },
        "capabilities": {
            "agents_runtime": True,
            "execution_runtime": True,
            "git_runtime": False,
            "workers": False,
            "scheduler": False,
        },
    }
    serialized = str(body).lower()
    assert "super-secret-key" not in serialized
    assert "omniroute_api_key" not in serialized


@pytest.mark.asyncio
async def test_diagnostics_returns_degraded_when_database_check_fails(monkeypatch: pytest.MonkeyPatch) -> None:
    failing_session = FailingSession(
        "driver error for postgresql://user:secret@db.internal:5432/forgedesk during SELECT 1"
    )

    async def override_get_session():
        yield failing_session

    monkeypatch.setenv("DATABASE_URL", "postgresql+asyncpg://test:test@localhost/test_db")
    get_settings.cache_clear()
    app.dependency_overrides[get_session] = override_get_session

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as client:
        response = await client.get("/diagnostics")

    app.dependency_overrides.clear()
    get_settings.cache_clear()

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "degraded"
    assert body["database"] == {"status": "error", "detail": "database_unavailable"}
    serialized = str(body).lower()
    assert "secret" not in serialized
    assert "db.internal" not in serialized
    assert "postgresql://" not in serialized
    assert "select 1" not in serialized
