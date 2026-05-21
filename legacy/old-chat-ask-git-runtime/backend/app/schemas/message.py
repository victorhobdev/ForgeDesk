from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.common import MessageRole


class CreateMessageRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    role: MessageRole
    content: str = Field(min_length=1)


class MessageResponse(BaseModel):
    id: UUID
    chat_id: UUID
    role: MessageRole
    content: str
    metadata_json: dict[str, object] | None
    created_at: datetime


class CreateMessageResponse(BaseModel):
    message: MessageResponse
