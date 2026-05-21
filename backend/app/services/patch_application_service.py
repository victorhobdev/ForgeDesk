from __future__ import annotations

import base64
import hashlib
import json
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from uuid import UUID, uuid4

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import ConflictError, NotFoundError
from app.models.change_control import PatchApplication, PatchProposal
from app.models.execution_runtime import ExecutionArtifact
from app.models.project import Project
from app.services.artifact_storage_service import ArtifactStorageService, StoredArtifact
from app.services.patch_diff_service import PatchDiffService, PatchFileChange
from app.services.task_context_service import TaskContextService, calculate_context_snapshot_hash


PATCH_APPLICATION_POLICY_VERSION = "patch-application-policy-v1"


@dataclass(frozen=True)
class PatchApplicationView:
    application: PatchApplication
    patch_artifact: ExecutionArtifact
    backup_artifact: ExecutionArtifact | None
    result_artifact: ExecutionArtifact | None
    rollback_artifact: ExecutionArtifact | None
    current_context_hash: str
    effective_stale: bool


class PatchApplicationService:
    def __init__(
        self,
        *,
        task_context_service: TaskContextService | None = None,
        patch_diff_service: PatchDiffService | None = None,
        artifact_storage_service: ArtifactStorageService | None = None,
    ):
        self.task_context_service = task_context_service or TaskContextService()
        self.patch_diff_service = patch_diff_service or PatchDiffService()
        self.artifact_storage_service = artifact_storage_service or ArtifactStorageService()

    async def apply_patch_proposal(
        self,
        session: AsyncSession,
        proposal_id: UUID,
        *,
        approved_for_application: bool,
        approved_by: str,
        source_metadata: dict | None = None,
    ) -> PatchApplicationView:
        proposal = await self._get_proposal(session, proposal_id)
        patch_artifact = await self._get_artifact(session, proposal.execution_artifact_id)
        project = await self._get_project(session, proposal.project_id)

        if not approved_for_application:
            await self._persist_blocked_application(
                session,
                proposal=proposal,
                patch_artifact=patch_artifact,
                approved_by=approved_by,
                reason="approval_required",
                source_metadata=source_metadata,
            )
            raise ConflictError("patch application blocked: approval_required")
        if proposal.status != "accepted_for_application_later":
            await self._persist_blocked_application(
                session,
                proposal=proposal,
                patch_artifact=patch_artifact,
                approved_by=approved_by,
                reason="proposal_not_accepted_for_application",
                source_metadata=source_metadata,
            )
            raise ConflictError("patch application blocked: proposal_not_accepted_for_application")
        if await self._has_active_application(session, proposal.id):
            await self._persist_blocked_application(
                session,
                proposal=proposal,
                patch_artifact=patch_artifact,
                approved_by=approved_by,
                reason="proposal_already_applied",
                source_metadata=source_metadata,
            )
            raise ConflictError("patch application blocked: proposal_already_applied")

        current_context_hash = await self._current_context_hash(session, proposal.task_id)
        if current_context_hash != proposal.context_hash:
            proposal.status = "stale"
            proposal.updated_at = datetime.now(timezone.utc)
            await self._persist_blocked_application(
                session,
                proposal=proposal,
                patch_artifact=patch_artifact,
                approved_by=approved_by,
                reason="context_stale",
                source_metadata=source_metadata,
            )
            raise ConflictError("patch application blocked: context_stale")

        try:
            unified_diff = self._read_text_artifact(patch_artifact)
        except ConflictError as exc:
            await self._persist_blocked_application(
                session,
                proposal=proposal,
                patch_artifact=patch_artifact,
                approved_by=approved_by,
                reason="patch_artifact_hash_mismatch",
                source_metadata=source_metadata,
            )
            raise ConflictError("patch application blocked: patch_artifact_hash_mismatch") from exc
        if hashlib.sha256(unified_diff.encode("utf-8")).hexdigest() != proposal.diff_sha256:
            await self._persist_blocked_application(
                session,
                proposal=proposal,
                patch_artifact=patch_artifact,
                approved_by=approved_by,
                reason="patch_artifact_hash_mismatch",
                source_metadata=source_metadata,
            )
            raise ConflictError("patch application blocked: patch_artifact_hash_mismatch")

        try:
            _parsed_patch, changes = self.patch_diff_service.build_application_plan(
                unified_diff=unified_diff,
                project_root=project.host_path,
                allowed_paths=proposal.allowed_paths,
            )
        except Exception as exc:
            await self._persist_blocked_application(
                session,
                proposal=proposal,
                patch_artifact=patch_artifact,
                approved_by=approved_by,
                reason="application_plan_invalid",
                source_metadata=source_metadata,
            )
            raise ConflictError("patch application blocked: application_plan_invalid") from exc
        application_id = uuid4()
        backup_stored = self._store_backup_artifact(application_id, changes)
        backup_artifact = self._execution_artifact(
            attempt_id=proposal.execution_attempt_id,
            task_id=proposal.task_id,
            project_id=proposal.project_id,
            kind="patch_application_backup",
            name="backup.json",
            stored=backup_stored,
            metadata={"proposal_id": str(proposal.id), "contains_secrets": False},
        )
        session.add(backup_artifact)
        await session.flush()

        status = "applied"
        error_message = None
        rollback_performed = False
        try:
            self.patch_diff_service.apply_changes(changes)
        except Exception as exc:
            status = "failed"
            error_message = type(exc).__name__
            rollback_performed = True

        result_stored = self._store_result_artifact(
            application_id,
            {
                "status": status,
                "error_message": error_message,
                "changed_paths": list(proposal.changed_paths),
                "rollback_performed": rollback_performed,
                "policy_version": PATCH_APPLICATION_POLICY_VERSION,
            },
        )
        result_artifact = self._execution_artifact(
            attempt_id=proposal.execution_attempt_id,
            task_id=proposal.task_id,
            project_id=proposal.project_id,
            kind="patch_application_result",
            name="application_result.json",
            stored=result_stored,
            metadata={"proposal_id": str(proposal.id), "contains_secrets": False},
        )
        session.add(result_artifact)
        await session.flush()

        application = PatchApplication(
            id=application_id,
            patch_proposal_id=proposal.id,
            task_id=proposal.task_id,
            project_id=proposal.project_id,
            execution_attempt_id=proposal.execution_attempt_id,
            execution_result_id=proposal.execution_result_id,
            patch_artifact_id=proposal.execution_artifact_id,
            backup_artifact_id=backup_artifact.id,
            result_artifact_id=result_artifact.id,
            rollback_artifact_id=None,
            context_hash=proposal.context_hash,
            status=status,
            approved_by=approved_by,
            changed_paths=list(proposal.changed_paths),
            rollback_available=status == "applied",
            rollback_performed=rollback_performed,
            application_metadata={
                "policy_version": PATCH_APPLICATION_POLICY_VERSION,
                "source_metadata_present": source_metadata is not None,
                "uses_git": False,
                "uses_shell": False,
                "deploys": False,
                "events": [
                    "application_approved",
                    "backup_artifact_persisted",
                    "patch_applied" if status == "applied" else "patch_application_failed_and_rolled_back",
                ],
                "error_message": error_message,
            },
        )
        session.add(application)
        await session.commit()
        await session.refresh(application)
        await session.refresh(backup_artifact)
        await session.refresh(result_artifact)
        return await self.get_patch_application(session, application.id)

    async def get_patch_application(
        self,
        session: AsyncSession,
        application_id: UUID,
    ) -> PatchApplicationView:
        application = await session.get(PatchApplication, application_id)
        if application is None:
            raise NotFoundError(f"patch application not found: {application_id}")
        return await self._view(session, application)

    async def rollback_patch_application(
        self,
        session: AsyncSession,
        application_id: UUID,
        *,
        approved_for_rollback: bool,
        approved_by: str,
    ) -> PatchApplicationView:
        application = await session.get(PatchApplication, application_id)
        if application is None:
            raise NotFoundError(f"patch application not found: {application_id}")
        if not approved_for_rollback:
            raise ConflictError("patch rollback blocked: approval_required")
        if application.status not in {"applied", "rollback_partial", "rollback_failed"} or not application.rollback_available:
            raise ConflictError("patch rollback blocked: rollback_not_available")

        project = await self._get_project(session, application.project_id)
        backup_artifact = await self._get_artifact(session, application.backup_artifact_id)
        try:
            backup_payload = json.loads(self._read_text_artifact(backup_artifact))
            rollback_report = self._restore_backup(project.host_path, backup_payload)
        except Exception as exc:
            rollback_report = {
                "status": "rollback_failed",
                "outcome": "failed_before_start",
                "error": type(exc).__name__,
                "files": [],
                "restored_count": 0,
                "failed_count": 1,
                "not_started_count": 0,
                "policy_version": PATCH_APPLICATION_POLICY_VERSION,
            }

        rollback_stored = self._store_result_artifact(
            application.id,
            {
                **rollback_report,
                "changed_paths": list(application.changed_paths),
                "approved_by": approved_by,
                "policy_version": PATCH_APPLICATION_POLICY_VERSION,
            },
            filename="rollback_result.json",
        )
        rollback_artifact = self._execution_artifact(
            attempt_id=application.execution_attempt_id,
            task_id=application.task_id,
            project_id=application.project_id,
            kind="patch_application_result",
            name="rollback_result.json",
            stored=rollback_stored,
            metadata={"application_id": str(application.id), "contains_secrets": False},
        )
        session.add(rollback_artifact)
        await session.flush()

        application.status = rollback_report["status"]
        application.rollback_available = rollback_report["status"] != "rolled_back"
        application.rollback_performed = True
        application.rollback_artifact_id = rollback_artifact.id
        application.updated_at = datetime.now(timezone.utc)
        metadata = dict(application.application_metadata or {})
        metadata["rollback"] = {
            "approved_by": approved_by,
            "status": rollback_report["status"],
            "outcome": rollback_report.get("outcome"),
            "restored_count": rollback_report.get("restored_count", 0),
            "failed_count": rollback_report.get("failed_count", 0),
            "not_started_count": rollback_report.get("not_started_count", 0),
        }
        application.application_metadata = metadata
        await session.commit()
        await session.refresh(application)
        await session.refresh(rollback_artifact)
        if rollback_report["status"] != "rolled_back":
            raise ConflictError(f"patch rollback failed: {rollback_report['status']}:{application.id}")
        return await self.get_patch_application(session, application.id)

    async def _persist_blocked_application(
        self,
        session: AsyncSession,
        *,
        proposal: PatchProposal,
        patch_artifact: ExecutionArtifact,
        approved_by: str,
        reason: str,
        source_metadata: dict | None,
    ) -> None:
        application = PatchApplication(
            patch_proposal_id=proposal.id,
            task_id=proposal.task_id,
            project_id=proposal.project_id,
            execution_attempt_id=proposal.execution_attempt_id,
            execution_result_id=proposal.execution_result_id,
            patch_artifact_id=patch_artifact.id,
            context_hash=proposal.context_hash,
            status="blocked",
            approved_by=approved_by,
            changed_paths=list(proposal.changed_paths),
            rollback_available=False,
            rollback_performed=False,
            application_metadata={
                "policy_version": PATCH_APPLICATION_POLICY_VERSION,
                "blocked_reason": reason,
                "source_metadata_present": source_metadata is not None,
                "writes_working_tree": False,
            },
        )
        session.add(application)
        await session.commit()

    async def _has_active_application(self, session: AsyncSession, proposal_id: UUID) -> bool:
        result = await session.execute(
            select(PatchApplication.id).where(
                PatchApplication.patch_proposal_id == proposal_id,
                PatchApplication.status == "applied",
            )
        )
        return bool(result.scalars().all())

    async def _view(self, session: AsyncSession, application: PatchApplication) -> PatchApplicationView:
        current_context_hash = await self._current_context_hash(session, application.task_id)
        return PatchApplicationView(
            application=application,
            patch_artifact=await self._get_artifact(session, application.patch_artifact_id),
            backup_artifact=await self._get_optional_artifact(session, application.backup_artifact_id),
            result_artifact=await self._get_optional_artifact(session, application.result_artifact_id),
            rollback_artifact=await self._get_optional_artifact(session, application.rollback_artifact_id),
            current_context_hash=current_context_hash,
            effective_stale=current_context_hash != application.context_hash,
        )

    async def _get_proposal(self, session: AsyncSession, proposal_id: UUID) -> PatchProposal:
        proposal = await session.get(PatchProposal, proposal_id)
        if proposal is None:
            raise NotFoundError(f"patch proposal not found: {proposal_id}")
        return proposal

    async def _get_project(self, session: AsyncSession, project_id: UUID) -> Project:
        project = await session.get(Project, project_id)
        if project is None:
            raise NotFoundError(f"project not found: {project_id}")
        return project

    async def _get_artifact(self, session: AsyncSession, artifact_id: UUID | None) -> ExecutionArtifact:
        if artifact_id is None:
            raise NotFoundError("execution artifact not found.")
        artifact = await session.get(ExecutionArtifact, artifact_id)
        if artifact is None:
            raise NotFoundError(f"execution artifact not found: {artifact_id}")
        return artifact

    async def _get_optional_artifact(
        self,
        session: AsyncSession,
        artifact_id: UUID | None,
    ) -> ExecutionArtifact | None:
        if artifact_id is None:
            return None
        return await self._get_artifact(session, artifact_id)

    async def _current_context_hash(self, session: AsyncSession, task_id: UUID) -> str:
        context_snapshot = await self.task_context_service.get_task_context_snapshot(session, task_id)
        context_hash = calculate_context_snapshot_hash(context_snapshot)
        if context_hash is None:
            raise NotFoundError(f"task context snapshot not found for task: {task_id}")
        return context_hash

    def _read_text_artifact(self, artifact: ExecutionArtifact) -> str:
        path = Path(artifact.path).expanduser().resolve()
        content = path.read_text(encoding="utf-8")
        if hashlib.sha256(content.encode("utf-8")).hexdigest() != artifact.sha256:
            raise ConflictError("artifact hash mismatch.")
        return content

    def _store_backup_artifact(
        self,
        application_id: UUID,
        changes: tuple[PatchFileChange, ...],
    ) -> StoredArtifact:
        backup_payload = {
            "application_id": str(application_id),
            "changes": [
                {
                    "relative_path": change.relative_path,
                    "operation": change.operation,
                    "existed": change.before_bytes is not None,
                    "before_base64": (
                        base64.b64encode(change.before_bytes).decode("ascii")
                        if change.before_bytes is not None
                        else None
                    ),
                }
                for change in changes
            ],
        }
        return self._store_result_artifact(application_id, backup_payload, filename="backup.json")

    def _store_result_artifact(
        self,
        application_id: UUID,
        payload: dict,
        *,
        filename: str = "application_result.json",
    ) -> StoredArtifact:
        return self.artifact_storage_service.store_text(
            namespace="patch-applications",
            owner_id=application_id,
            filename=filename,
            content=json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True),
        )

    def _execution_artifact(
        self,
        *,
        attempt_id: UUID,
        task_id: UUID,
        project_id: UUID,
        kind: str,
        name: str,
        stored: StoredArtifact,
        metadata: dict,
    ) -> ExecutionArtifact:
        return ExecutionArtifact(
            execution_attempt_id=attempt_id,
            task_id=task_id,
            project_id=project_id,
            kind=kind,
            name=name,
            path=str(stored.path),
            content_type="application/json",
            size_bytes=stored.size_bytes,
            sha256=stored.sha256,
            artifact_metadata={
                **metadata,
                **self.artifact_storage_service.lifecycle_metadata(
                    stored,
                    artifact_type=kind,
                    cleanup_eligible=False,
                ),
            },
        )

    def _restore_backup(self, project_root: str, backup_payload: dict) -> dict:
        file_reports = []
        restored_count = 0
        failed_count = 0
        not_started_count = 0
        stopped = False

        for item in backup_payload.get("changes", []):
            relative_path = item["relative_path"]
            if stopped:
                not_started_count += 1
                file_reports.append(
                    {
                        "relative_path": relative_path,
                        "status": "not_started",
                        "error": None,
                    }
                )
                continue

            try:
                target_path = self.patch_diff_service.path_guard.resolve_project_path(project_root, relative_path)
                before_base64 = item.get("before_base64")
                before_bytes = base64.b64decode(before_base64.encode("ascii")) if before_base64 else None
                self._restore_backup_file(target_path, before_bytes)
            except Exception as exc:
                failed_count += 1
                stopped = True
                file_reports.append(
                    {
                        "relative_path": relative_path,
                        "status": "failed",
                        "error": type(exc).__name__,
                    }
                )
                continue

            restored_count += 1
            file_reports.append(
                {
                    "relative_path": relative_path,
                    "status": "restored",
                    "error": None,
                }
            )

        if failed_count == 0:
            status = "rolled_back"
            outcome = "complete"
        elif restored_count == 0:
            status = "rollback_failed"
            outcome = "failed_before_start"
        else:
            status = "rollback_partial"
            outcome = "failed_after_restoring_some_files"

        return {
            "status": status,
            "outcome": outcome,
            "files": file_reports,
            "restored_count": restored_count,
            "failed_count": failed_count,
            "not_started_count": not_started_count,
            "policy_version": PATCH_APPLICATION_POLICY_VERSION,
        }

    def _restore_backup_file(self, target_path: Path, before_bytes: bytes | None) -> None:
        if before_bytes is None:
            if target_path.exists():
                target_path.unlink()
            return

        target_path.parent.mkdir(parents=True, exist_ok=True)
        target_path.write_bytes(before_bytes)
