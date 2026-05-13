from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field

from app.schemas.common import ExecutionMode, ExecutionStatus


class CreateExecutionRequest(BaseModel):
    chat_id: UUID
    project_id: UUID
    mode: ExecutionMode
    goal: str = Field(min_length=1)
    model: str | None = None


class ExecutionResponse(BaseModel):
    id: UUID
    chat_id: UUID
    project_id: UUID
    swe_execution_id: str | None
    mode: ExecutionMode
    goal: str
    status: ExecutionStatus
    model: str
    config_json: dict[str, object]
    remote_payload_json: dict[str, object] | None
    remote_status_json: dict[str, object] | None
    started_at: datetime | None
    finished_at: datetime | None
    final_summary: str | None
    error_message: str | None
    created_at: datetime
    updated_at: datetime
