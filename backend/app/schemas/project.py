from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field


class CreateProjectRequest(BaseModel):
    name: str = Field(min_length=1)
    host_path: str = Field(min_length=1)
    container_path: str = Field(min_length=1)
    repo_url: str | None = None
    default_branch: str | None = None
    default_model: str | None = None
    description: str | None = None


class ProjectResponse(BaseModel):
    id: UUID
    name: str
    host_path: str
    container_path: str
    repo_url: str | None
    default_branch: str | None
    default_model: str | None
    description: str | None
    created_at: datetime
    updated_at: datetime
