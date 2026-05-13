from uuid import UUID

from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_session
from app.core.config import get_settings
from app.schemas.common import ErrorResponse
from app.schemas.project import CreateProjectRequest, ProjectResponse
from app.services.path_service import PathService
from app.services.project_service import ProjectService


router = APIRouter(tags=["projects"])

project_service = ProjectService()
path_service = PathService()


@router.get("/projects", response_model=list[ProjectResponse])
async def list_projects(session: AsyncSession = Depends(get_session)) -> list[ProjectResponse]:
    return [ProjectResponse.model_validate(project, from_attributes=True) for project in await project_service.list_projects(session)]


@router.post(
    "/projects",
    response_model=ProjectResponse,
    status_code=status.HTTP_201_CREATED,
    responses={409: {"model": ErrorResponse}, 422: {"model": ErrorResponse}},
)
async def create_project(
    payload: CreateProjectRequest,
    session: AsyncSession = Depends(get_session),
) -> ProjectResponse:
    settings = get_settings()
    path_service.validate_project_paths(
        host_path=payload.host_path,
        container_path=payload.container_path,
        allowed_projects_root=settings.allowed_projects_root,
    )
    project = await project_service.create_project(session, payload)
    return ProjectResponse.model_validate(project, from_attributes=True)


@router.get(
    "/projects/{project_id}",
    response_model=ProjectResponse,
    responses={404: {"model": ErrorResponse}},
)
async def get_project(project_id: UUID, session: AsyncSession = Depends(get_session)) -> ProjectResponse:
    project = await project_service.get_project(session, project_id)
    return ProjectResponse.model_validate(project, from_attributes=True)
