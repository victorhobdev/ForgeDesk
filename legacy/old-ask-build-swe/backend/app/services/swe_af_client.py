from __future__ import annotations

from typing import Any

import httpx

from app.core.config import Settings, get_settings
from app.core.errors import ExternalServiceError


class SweAfClient:
    def __init__(self, settings: Settings | None = None, http_client: httpx.AsyncClient | None = None) -> None:
        self.settings = settings or get_settings()
        self._http_client = http_client

    async def health(self) -> dict[str, Any]:
        if not self.settings.swe_health_enabled:
            detail = "SWE health checks disabled by configuration."
            return {
                "status": "disabled",
                "detail": detail,
                "control_plane": {"status": "disabled", "detail": detail},
                "planner": {"status": "disabled", "detail": detail},
                "fast": {"status": "disabled", "detail": detail},
            }

        async with self._client() as client:
            control_plane = await self._get_health_dependency(client, f"{self.settings.swe_af_base_url}/health")
            planner = await self._get_health_dependency(client, self.settings.swe_planner_health_url)
            fast = await self._get_health_dependency(client, self.settings.swe_fast_health_url)

        status = "ok" if all(item["status"] == "ok" for item in (control_plane, planner, fast)) else "error"
        detail = None if status == "ok" else "One or more SWE-AF dependencies are unavailable."
        return {
            "status": status,
            "detail": detail,
            "control_plane": control_plane,
            "planner": planner,
            "fast": fast,
        }

    async def create_safe_run(self, *, goal: str, repo_path: str, model: str) -> dict[str, Any]:
        payload = {
            "input": {
                "goal": goal,
                "repo_path": repo_path,
                "config": {
                    "runtime": "open_code",
                    "models": {"default": model},
                    "enable_github_pr": False,
                    "check_ci": False,
                    "enable_learning": False,
                    "max_concurrent_issues": 1,
                },
            }
        }
        async with self._client() as client:
            return await self._request_json(
                client,
                "POST",
                f"{self.settings.swe_af_base_url}/api/v1/execute/async/swe-planner.build",
                json=payload,
            )

    async def get_execution(self, execution_id: str) -> dict[str, Any]:
        async with self._client() as client:
            return await self._request_json(
                client,
                "GET",
                f"{self.settings.swe_af_base_url}/api/v1/executions/{execution_id}",
            )

    async def _get_health_dependency(self, client: httpx.AsyncClient, url: str) -> dict[str, str | None]:
        try:
            response = await client.get(url)
            if 200 <= response.status_code < 300:
                return {"status": "ok", "detail": None}
            return {"status": "error", "detail": f"HTTP {response.status_code}"}
        except httpx.HTTPError as exc:
            return {"status": "error", "detail": self._format_http_error(exc)}

    async def _request_json(
        self,
        client: httpx.AsyncClient,
        method: str,
        url: str,
        **kwargs: Any,
    ) -> dict[str, Any]:
        try:
            response = await client.request(method, url, **kwargs)
        except httpx.HTTPError as exc:
            raise ExternalServiceError(self._format_http_error(exc)) from exc

        if not 200 <= response.status_code < 300:
            raise ExternalServiceError(f"SWE-AF request failed with HTTP {response.status_code}.")

        return response.json()

    def _client(self):
        if self._http_client is not None:
            return _AsyncClientContext(self._http_client)
        return httpx.AsyncClient(timeout=httpx.Timeout(3.0))

    def _format_http_error(self, exc: httpx.HTTPError) -> str:
        message = str(exc).strip()
        return message or exc.__class__.__name__


class _AsyncClientContext:
    def __init__(self, client: httpx.AsyncClient) -> None:
        self._client = client

    async def __aenter__(self) -> httpx.AsyncClient:
        return self._client

    async def __aexit__(self, exc_type, exc, tb) -> bool:
        return False
