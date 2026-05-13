from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_session
from app.schemas.health import HealthDependencyStatus, HealthResponse, SweAfHealthResponse
from app.services.swe_af_client import SweAfClient


router = APIRouter(tags=["health"])


def _trimmed_error_detail(exc: Exception) -> str:
    detail = str(exc).strip()
    return detail or exc.__class__.__name__


async def _database_health(session: AsyncSession) -> HealthDependencyStatus:
    try:
        await session.execute(text("SELECT 1"))
    except Exception as exc:
        return HealthDependencyStatus(status="error", detail=_trimmed_error_detail(exc))

    return HealthDependencyStatus(status="ok", detail=None)


def _overall_health_status(*, database_status: str, swe_af_status: str) -> Literal["ok", "degraded"]:
    if database_status == "ok" and swe_af_status in {"ok", "disabled"}:
        return "ok"
    return "degraded"


async def _swe_af_health() -> SweAfHealthResponse:
    try:
        return SweAfHealthResponse.model_validate(await SweAfClient().health())
    except Exception as exc:
        detail = _trimmed_error_detail(exc)
        dependency_error = HealthDependencyStatus(status="error", detail="health check failed")
        return SweAfHealthResponse(
            status="error",
            detail=detail,
            control_plane=dependency_error,
            planner=dependency_error,
            fast=dependency_error,
        )


@router.get("/health", response_model=HealthResponse)
async def get_health(session: AsyncSession = Depends(get_session)) -> HealthResponse:
    database = await _database_health(session)
    swe_af = await _swe_af_health()
    return HealthResponse(
        status=_overall_health_status(database_status=database.status, swe_af_status=swe_af.status),
        database=database,
        swe_af=swe_af,
    )
