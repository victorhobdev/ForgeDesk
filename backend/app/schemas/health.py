from typing import Literal

from pydantic import BaseModel


class HealthDependencyStatus(BaseModel):
    status: Literal["ok", "error", "disabled"] | str
    detail: str | None


class SweAfHealthResponse(BaseModel):
    status: Literal["ok", "error", "disabled"] | str
    detail: str | None
    control_plane: HealthDependencyStatus
    planner: HealthDependencyStatus
    fast: HealthDependencyStatus


class HealthResponse(BaseModel):
    status: Literal["ok", "degraded"]
    database: HealthDependencyStatus
    swe_af: SweAfHealthResponse
