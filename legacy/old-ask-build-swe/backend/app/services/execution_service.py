from __future__ import annotations

from datetime import datetime, timezone
from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings, get_settings
from app.core.errors import ConflictError, ExternalServiceError, NotFoundError
from app.models.chat import Chat
from app.models.execution import ACTIVE_EXECUTION_STATUSES, Execution
from app.models.project import Project
from app.schemas.common import ExecutionMode, ExecutionStatus
from app.services.swe_af_client import SweAfClient


TERMINAL_EXECUTION_STATUSES = {
    ExecutionStatus.COMPLETED,
    ExecutionStatus.FAILED,
    ExecutionStatus.CANCELLED,
    ExecutionStatus.UNKNOWN,
}


class ExecutionService:
    def __init__(self, swe_af_client: SweAfClient | None = None, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()
        self.swe_af_client = swe_af_client or SweAfClient(self.settings)

    async def create_execution(
        self,
        session: AsyncSession,
        *,
        chat_id: UUID,
        project_id: UUID,
        mode: ExecutionMode,
        goal: str,
        model: str | None,
    ) -> Execution:
        chat = await session.get(Chat, chat_id)
        if chat is None:
            raise NotFoundError(f"chat not found: {chat_id}")

        project = await session.get(Project, project_id)
        if project is None:
            raise NotFoundError(f"project not found: {project_id}")

        if chat.project_id != project_id:
            raise ConflictError("chat does not belong to the specified project.")

        if mode is not ExecutionMode.SAFE_RUN:
            raise ConflictError("Only safe_run execution mode is supported.")

        await self.ensure_no_active_execution_for_chat(session, chat_id)

        resolved_model = model or project.default_model or self.settings.default_model
        config_json = self.build_execution_config(model=resolved_model)
        execution = Execution(
            chat_id=chat_id,
            project_id=project_id,
            swe_execution_id=None,
            mode=mode.value,
            goal=goal,
            status=ExecutionStatus.CREATED.value,
            model=resolved_model,
            config_json=config_json,
            remote_payload_json=None,
            remote_status_json=None,
            started_at=None,
            finished_at=None,
            final_summary=None,
            error_message=None,
        )
        session.add(execution)
        await session.flush()

        try:
            remote_payload = await self.swe_af_client.create_safe_run(
                goal=goal,
                repo_path=project.container_path,
                model=resolved_model,
            )
        except ExternalServiceError as exc:
            execution.status = ExecutionStatus.FAILED.value
            execution.error_message = exc.detail
            execution.finished_at = self._utcnow()
            await session.commit()
            await session.refresh(execution)
            raise

        execution.remote_payload_json = remote_payload
        execution.status = self.normalize_remote_status(remote_payload).value
        execution.swe_execution_id = self.extract_remote_execution_id(remote_payload)
        await session.commit()
        await session.refresh(execution)
        return execution

    async def get_execution(self, session: AsyncSession, execution_id: UUID) -> Execution:
        execution = await session.get(Execution, execution_id)
        if execution is None:
            raise NotFoundError(f"execution not found: {execution_id}")
        return execution

    async def list_chat_executions(self, session: AsyncSession, chat_id: UUID) -> list[Execution]:
        if await session.get(Chat, chat_id) is None:
            raise NotFoundError(f"chat not found: {chat_id}")

        result = await session.execute(
            select(Execution)
            .where(Execution.chat_id == chat_id)
            .order_by(Execution.created_at.desc(), Execution.id.desc())
        )
        return list(result.scalars().all())

    async def get_latest_chat_execution(self, session: AsyncSession, chat_id: UUID) -> Execution | None:
        executions = await self.list_chat_executions(session, chat_id)
        return executions[0] if executions else None

    async def refresh_execution(self, session: AsyncSession, execution_id: UUID) -> Execution:
        execution = await self.get_execution(session, execution_id)
        if not execution.swe_execution_id:
            raise ConflictError("Execution cannot be refreshed because swe_execution_id is missing.")

        remote_payload = await self.swe_af_client.get_execution(execution.swe_execution_id)
        normalized_status = self.normalize_remote_status(remote_payload)

        execution.remote_status_json = remote_payload
        execution.status = normalized_status.value
        execution.final_summary = self._extract_first_string(
            remote_payload.get("final_summary"),
            remote_payload.get("summary"),
            remote_payload.get("data", {}).get("final_summary") if isinstance(remote_payload.get("data"), dict) else None,
        )
        execution.error_message = self._extract_first_string(
            remote_payload.get("error"),
            remote_payload.get("error_message"),
            remote_payload.get("data", {}).get("error_message") if isinstance(remote_payload.get("data"), dict) else None,
        )
        if normalized_status in TERMINAL_EXECUTION_STATUSES:
            execution.finished_at = execution.finished_at or self._utcnow()

        await session.commit()
        await session.refresh(execution)
        return execution

    async def ensure_no_active_execution_for_chat(self, session: AsyncSession, chat_id: UUID) -> None:
        result = await session.execute(
            select(Execution).where(
                Execution.chat_id == chat_id,
                Execution.status.in_(ACTIVE_EXECUTION_STATUSES),
            )
        )
        if result.scalars().all():
            raise ConflictError("An active execution already exists for this chat.")

    def normalize_remote_status(self, remote_payload: dict[str, Any]) -> ExecutionStatus:
        raw = None
        if isinstance(remote_payload.get("status"), str):
            raw = remote_payload["status"]
        elif isinstance(remote_payload.get("data"), dict) and isinstance(remote_payload["data"].get("status"), str):
            raw = remote_payload["data"]["status"]

        if raw is None:
            return ExecutionStatus.UNKNOWN

        value = raw.strip().lower()
        mapping = {
            "created": ExecutionStatus.CREATED,
            "submitted": ExecutionStatus.SUBMITTED,
            "queued": ExecutionStatus.QUEUED,
            "pending": ExecutionStatus.QUEUED,
            "running": ExecutionStatus.RUNNING,
            "in_progress": ExecutionStatus.RUNNING,
            "completed": ExecutionStatus.COMPLETED,
            "succeeded": ExecutionStatus.COMPLETED,
            "failed": ExecutionStatus.FAILED,
            "error": ExecutionStatus.FAILED,
            "cancelled": ExecutionStatus.CANCELLED,
            "canceled": ExecutionStatus.CANCELLED,
        }
        return mapping.get(value, ExecutionStatus.UNKNOWN)

    def extract_remote_execution_id(self, remote_payload: dict[str, Any]) -> str | None:
        data = remote_payload.get("data")
        candidates = [
            remote_payload.get("execution_id"),
            remote_payload.get("id"),
            data.get("execution_id") if isinstance(data, dict) else None,
            data.get("id") if isinstance(data, dict) else None,
        ]
        for candidate in candidates:
            if isinstance(candidate, str) and candidate.strip():
                return candidate
        return None

    def build_execution_config(self, *, model: str) -> dict[str, object]:
        return {
            "runtime": self.settings.default_runtime,
            "models": {"default": model},
            "enable_github_pr": False,
            "check_ci": False,
            "enable_learning": False,
            "max_concurrent_issues": 1,
        }

    def _extract_first_string(self, *values: object) -> str | None:
        for value in values:
            if isinstance(value, str) and value.strip():
                return value
        return None

    def _utcnow(self) -> datetime:
        return datetime.now(timezone.utc)
