from uuid import UUID

from pydantic import BaseModel, Field

from app.schemas.message import MessageResponse


class AskRequest(BaseModel):
    project_id: UUID
    prompt: str = Field(min_length=1)
    file_paths: list[str] | None = None
    model: str | None = None


class AskResponse(BaseModel):
    user_message: MessageResponse
    assistant_message: MessageResponse
    provider: str | None
    used_context_files: list[str]
