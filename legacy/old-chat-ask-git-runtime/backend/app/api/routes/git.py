from uuid import UUID

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_session
from app.schemas.common import ErrorResponse
from app.schemas.git import (
    GitCommandResponse,
    GitCommitRequest,
    GitCreatePrRequest,
    GitDiffResponse,
    GitPullRebaseRequest,
    GitPushRequest,
    GitStatusResponse,
)
from app.services.git_service import GitService


router = APIRouter(tags=["git"])


def get_git_service() -> GitService:
    return GitService()


@router.get(
    "/projects/{project_id}/git/status",
    response_model=GitStatusResponse,
    responses={404: {"model": ErrorResponse}, 422: {"model": ErrorResponse}},
)
async def get_git_status(project_id: UUID, session: AsyncSession = Depends(get_session)) -> GitStatusResponse:
    return await get_git_service().get_status(session, project_id)


@router.get(
    "/projects/{project_id}/git/diff",
    response_model=GitDiffResponse,
    responses={404: {"model": ErrorResponse}, 422: {"model": ErrorResponse}},
)
async def get_git_diff(project_id: UUID, session: AsyncSession = Depends(get_session)) -> GitDiffResponse:
    return await get_git_service().get_diff(session, project_id)


@router.post(
    "/projects/{project_id}/git/commit",
    response_model=GitCommandResponse,
    responses={404: {"model": ErrorResponse}, 422: {"model": ErrorResponse}, 502: {"model": ErrorResponse}},
)
async def commit_git(
    project_id: UUID,
    payload: GitCommitRequest,
    session: AsyncSession = Depends(get_session),
) -> GitCommandResponse:
    return await get_git_service().commit(session, project_id, payload)


@router.post(
    "/projects/{project_id}/git/pull-rebase",
    response_model=GitCommandResponse,
    responses={404: {"model": ErrorResponse}, 422: {"model": ErrorResponse}, 502: {"model": ErrorResponse}},
)
async def pull_rebase_git(
    project_id: UUID,
    payload: GitPullRebaseRequest,
    session: AsyncSession = Depends(get_session),
) -> GitCommandResponse:
    return await get_git_service().pull_rebase(session, project_id, payload)


@router.post(
    "/projects/{project_id}/git/push",
    response_model=GitCommandResponse,
    responses={404: {"model": ErrorResponse}, 422: {"model": ErrorResponse}, 502: {"model": ErrorResponse}},
)
async def push_git(
    project_id: UUID,
    payload: GitPushRequest,
    session: AsyncSession = Depends(get_session),
) -> GitCommandResponse:
    return await get_git_service().push(session, project_id, payload)


@router.post(
    "/projects/{project_id}/git/pr",
    response_model=GitCommandResponse,
    responses={404: {"model": ErrorResponse}, 422: {"model": ErrorResponse}, 502: {"model": ErrorResponse}},
)
async def create_pull_request(
    project_id: UUID,
    payload: GitCreatePrRequest,
    session: AsyncSession = Depends(get_session),
) -> GitCommandResponse:
    return await get_git_service().create_pr(session, project_id, payload)
