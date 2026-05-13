from uuid import UUID

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import ConflictError, NotFoundError
from app.models.project import Project
from app.schemas.project import CreateProjectRequest
from app.services.path_service import PathService


class ProjectService:
    def __init__(self, path_service: PathService | None = None):
        self.path_service = path_service or PathService()

    async def list_projects(self, session: AsyncSession) -> list[Project]:
        result = await session.execute(select(Project).order_by(Project.created_at.asc(), Project.id.asc()))
        return list(result.scalars().all())

    async def get_project(self, session: AsyncSession, project_id: UUID) -> Project:
        project = await session.get(Project, project_id)
        if project is None:
            raise NotFoundError(f"project not found: {project_id}")
        return project

    async def create_project(self, session: AsyncSession, data: CreateProjectRequest) -> Project:
        project = Project(
            name=data.name,
            host_path=data.host_path,
            container_path=self.path_service.ensure_container_path_present(data.container_path),
            repo_url=data.repo_url,
            default_branch=data.default_branch,
            default_model=data.default_model,
            description=data.description,
        )

        session.add(project)
        try:
            await session.commit()
        except IntegrityError as exc:
            await session.rollback()
            raise ConflictError(f"host_path is already registered: {data.host_path}") from exc

        await session.refresh(project)
        return project
