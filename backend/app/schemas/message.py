from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field, model_validator

from app.schemas.common import ExecutionMode, MessageRole
from app.schemas.execution import ExecutionResponse


class CreateMessageExecutionRequest(BaseModel):
    mode: ExecutionMode
    model: str | None = None


class CreateMessageRequest(BaseModel):
    role: MessageRole
    content: str = Field(min_length=1)
    create_execution: bool = False
    execution: CreateMessageExecutionRequest | None = None

    @model_validator(mode="after")
    def validate_execution_pairing(self) -> "CreateMessageRequest":
        if self.create_execution and self.execution is None:
            raise ValueError("execution is required when create_execution is true")
        if not self.create_execution and self.execution is not None:
            raise ValueError("execution must be omitted when create_execution is false")
        return self


class MessageResponse(BaseModel):
    id: UUID
    chat_id: UUID
    role: MessageRole
    content: str
    metadata_json: dict[str, object] | None
    created_at: datetime


class CreateMessageResponse(BaseModel):
    message: MessageResponse
    execution: ExecutionResponse | None
