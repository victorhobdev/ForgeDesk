from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


class GitStatusFile(BaseModel):
    path: str
    index_status: str
    worktree_status: str


class GitStatusResponse(BaseModel):
    branch: str | None
    upstream: str | None
    ahead: int
    behind: int
    is_dirty: bool
    short_text: str
    files: list[GitStatusFile]


class GitDiffResponse(BaseModel):
    stat: str
    diff: str


class GitCommandResponse(BaseModel):
    operation: Literal["commit", "pull_rebase", "push", "pr_create"]
    command: list[str]
    stdout: str
    stderr: str
    returncode: int
    commit_hash: str | None = None
    pr_url: str | None = None
    executed_at: datetime


class GitCommitRequest(BaseModel):
    message: str = Field(min_length=1)
    confirm: bool


class GitPullRebaseRequest(BaseModel):
    confirm: bool


class GitPushRequest(BaseModel):
    confirm: bool


class GitCreatePrRequest(BaseModel):
    title: str = Field(min_length=1)
    body: str = Field(min_length=1)
    base: str | None = None
    confirm: bool
