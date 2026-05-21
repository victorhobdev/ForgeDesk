from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_session
from app.core.config import Settings, get_settings
from app.schemas.health import (
    DiagnosticsCapabilities,
    DiagnosticsProviders,
    DiagnosticsResponse,
    HealthDependencyStatus,
    HealthResponse,
    ProviderDiagnostics,
)


router = APIRouter(tags=["health"])


def _safe_database_error_detail() -> str:
    return "database_unavailable"


async def _database_health(session: AsyncSession) -> HealthDependencyStatus:
    try:
        await session.execute(text("SELECT 1"))
    except Exception:
        return HealthDependencyStatus(status="error", detail=_safe_database_error_detail())

    return HealthDependencyStatus(status="ok", detail=None)


def _overall_health_status(*, database_status: str) -> Literal["ok", "degraded"]:
    if database_status == "ok":
        return "ok"
    return "degraded"


@router.get("/health", response_model=HealthResponse)
async def get_health(session: AsyncSession = Depends(get_session)) -> HealthResponse:
    database = await _database_health(session)
    return HealthResponse(
        status=_overall_health_status(database_status=database.status),
        database=database,
    )


@router.get("/diagnostics", response_model=DiagnosticsResponse)
async def get_diagnostics(
    session: AsyncSession = Depends(get_session),
    settings: Settings = Depends(get_settings),
) -> DiagnosticsResponse:
    database = await _database_health(session)
    omniroute_base_url_configured = bool(settings.omniroute_base_url)
    omniroute_credentials_configured = bool(settings.omniroute_api_key)
    return DiagnosticsResponse(
        status=_overall_health_status(database_status=database.status),
        app_env=settings.app_env,
        database=database,
        providers=DiagnosticsProviders(
            omniroute=ProviderDiagnostics(
                configured=omniroute_base_url_configured and omniroute_credentials_configured,
                base_url_configured=omniroute_base_url_configured,
                credentials_configured=omniroute_credentials_configured,
            )
        ),
        capabilities=DiagnosticsCapabilities(
            agents_runtime=True,
            execution_runtime=True,
            git_runtime=False,
            workers=False,
            scheduler=False,
        ),
    )
