from typing import Literal

from pydantic import BaseModel


class HealthDependencyStatus(BaseModel):
    status: Literal["ok", "error", "disabled"] | str
    detail: str | None


class HealthResponse(BaseModel):
    status: Literal["ok", "degraded"]
    database: HealthDependencyStatus


class ProviderDiagnostics(BaseModel):
    configured: bool
    base_url_configured: bool
    credentials_configured: bool


class DiagnosticsProviders(BaseModel):
    omniroute: ProviderDiagnostics


class DiagnosticsCapabilities(BaseModel):
    agents_runtime: bool
    execution_runtime: bool
    git_runtime: bool
    workers: bool
    scheduler: bool


class DiagnosticsResponse(BaseModel):
    status: Literal["ok", "degraded"]
    app_env: str
    database: HealthDependencyStatus
    providers: DiagnosticsProviders
    capabilities: DiagnosticsCapabilities
