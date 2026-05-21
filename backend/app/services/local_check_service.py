from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from pathlib import Path
from uuid import UUID, uuid4

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import ConflictError, NotFoundError, ValidationError
from app.models.change_control import GitDelivery, LocalCheckRun, PatchApplication
from app.models.execution_runtime import ExecutionArtifact
from app.services.artifact_storage_service import ArtifactStorageService, StoredArtifact
from app.services.task_context_service import TaskContextService, calculate_context_snapshot_hash


LOCAL_CHECK_POLICY_VERSION = "local-check-policy-v1"
PATCH_APPLICATION_CHECKS = {"patch_application_artifacts_intact", "patch_application_scope_intact"}
GIT_DELIVERY_CHECKS = {"git_delivery_scope_intact"}


@dataclass(frozen=True)
class LocalCheckRunView:
    check_run: LocalCheckRun
    artifact: ExecutionArtifact
    current_context_hash: str
    effective_stale: bool


class LocalCheckService:
    def __init__(
        self,
        *,
        task_context_service: TaskContextService | None = None,
        artifact_storage_service: ArtifactStorageService | None = None,
    ):
        self.task_context_service = task_context_service or TaskContextService()
        self.artifact_storage_service = artifact_storage_service or ArtifactStorageService()

    async def run_for_patch_application(
        self,
        session: AsyncSession,
        application_id: UUID,
        *,
        check_name: str,
        source_metadata: dict | None = None,
    ) -> LocalCheckRunView:
        if check_name not in PATCH_APPLICATION_CHECKS:
            raise ValidationError("local check is not allowlisted for patch applications.")
        application = await self._get_application(session, application_id)
        current_context_hash = await self._current_context_hash(session, application.task_id)
        if current_context_hash != application.context_hash:
            return await self._persist_run(
                session,
                target_type="patch_application",
                check_name=check_name,
                task_id=application.task_id,
                project_id=application.project_id,
                execution_attempt_id=application.execution_attempt_id,
                execution_result_id=application.execution_result_id,
                context_hash=application.context_hash,
                patch_application_id=application.id,
                git_delivery_id=None,
                report={
                    "status": "blocked",
                    "summary": "Patch application context is stale.",
                    "blockers": ["context_stale"],
                    "findings": [],
                },
                source_metadata=source_metadata,
            )

        if check_name == "patch_application_artifacts_intact":
            report = await self._check_application_artifacts(session, application)
        else:
            report = self._check_application_scope(application)

        return await self._persist_run(
            session,
            target_type="patch_application",
            check_name=check_name,
            task_id=application.task_id,
            project_id=application.project_id,
            execution_attempt_id=application.execution_attempt_id,
            execution_result_id=application.execution_result_id,
            context_hash=application.context_hash,
            patch_application_id=application.id,
            git_delivery_id=None,
            report=report,
            source_metadata=source_metadata,
        )

    async def run_for_git_delivery(
        self,
        session: AsyncSession,
        delivery_id: UUID,
        *,
        check_name: str,
        source_metadata: dict | None = None,
    ) -> LocalCheckRunView:
        if check_name not in GIT_DELIVERY_CHECKS:
            raise ValidationError("local check is not allowlisted for git deliveries.")
        delivery = await self._get_delivery(session, delivery_id)
        application = await self._get_application(session, delivery.patch_application_id)
        current_context_hash = await self._current_context_hash(session, delivery.task_id)
        if current_context_hash != delivery.context_hash:
            report = {
                "status": "blocked",
                "summary": "Git delivery context is stale.",
                "blockers": ["context_stale"],
                "findings": [],
            }
        else:
            report = self._check_git_delivery_scope(delivery, application)

        return await self._persist_run(
            session,
            target_type="git_delivery",
            check_name=check_name,
            task_id=delivery.task_id,
            project_id=delivery.project_id,
            execution_attempt_id=application.execution_attempt_id,
            execution_result_id=application.execution_result_id,
            context_hash=delivery.context_hash,
            patch_application_id=application.id,
            git_delivery_id=delivery.id,
            report=report,
            source_metadata=source_metadata,
        )

    async def get_check_run(self, session: AsyncSession, check_run_id: UUID) -> LocalCheckRunView:
        check_run = await session.get(LocalCheckRun, check_run_id)
        if check_run is None:
            raise NotFoundError(f"local check run not found: {check_run_id}")
        artifact = await self._get_artifact(session, check_run.check_artifact_id)
        current_context_hash = await self._current_context_hash(session, check_run.task_id)
        return LocalCheckRunView(
            check_run=check_run,
            artifact=artifact,
            current_context_hash=current_context_hash,
            effective_stale=current_context_hash != check_run.context_hash,
        )

    async def _check_application_artifacts(self, session: AsyncSession, application: PatchApplication) -> dict:
        findings = []
        artifact_ids = [
            application.patch_artifact_id,
            application.backup_artifact_id,
            application.result_artifact_id,
            application.rollback_artifact_id,
        ]
        for artifact_id in [artifact_id for artifact_id in artifact_ids if artifact_id is not None]:
            artifact = await self._get_artifact(session, artifact_id)
            path = self.artifact_storage_service.managed_path(artifact.path)
            exists = path.is_file()
            content = path.read_bytes() if exists else b""
            content_hash = hashlib.sha256(content).hexdigest() if exists else None
            findings.append(
                {
                    "artifact_id": str(artifact.id),
                    "kind": artifact.kind,
                    "exists": exists,
                    "size_matches": exists and len(content) == artifact.size_bytes,
                    "hash_matches": exists and content_hash == artifact.sha256,
                }
            )
        failed = [
            finding
            for finding in findings
            if not finding["exists"] or not finding["size_matches"] or not finding["hash_matches"]
        ]
        return {
            "status": "failed" if failed else "succeeded",
            "summary": "Application artifact integrity check finished.",
            "blockers": ["artifact_integrity_failed"] if failed else [],
            "findings": findings,
        }

    def _check_application_scope(self, application: PatchApplication) -> dict:
        changed_paths = list(application.changed_paths or [])
        failed = any(path.startswith("/") or "\\" in path or ".." in path.split("/") for path in changed_paths)
        return {
            "status": "failed" if failed else "succeeded",
            "summary": "Patch application scope check finished.",
            "blockers": ["changed_path_outside_scope"] if failed else [],
            "findings": [{"changed_paths": changed_paths, "path_count": len(changed_paths)}],
        }

    def _check_git_delivery_scope(self, delivery: GitDelivery, application: PatchApplication) -> dict:
        delivery_paths = set(delivery.changed_paths or [])
        application_paths = set(application.changed_paths or [])
        blockers = []
        if delivery.status != "committed":
            blockers.append("git_delivery_not_committed")
        if application.status != "applied":
            blockers.append("application_not_applied")
        if not delivery.commit_sha:
            blockers.append("commit_sha_missing")
        if not delivery_paths.issubset(application_paths):
            blockers.append("changed_paths_exceed_application_scope")
        metadata = delivery.delivery_metadata or {}
        if metadata.get("pushes") or metadata.get("remote_pr_created") or metadata.get("deploys"):
            blockers.append("remote_or_deploy_side_effect_detected")
        return {
            "status": "failed" if blockers else "succeeded",
            "summary": "Git delivery scope check finished.",
            "blockers": blockers,
            "findings": [
                {
                    "branch_name": delivery.branch_name,
                    "commit_sha_present": bool(delivery.commit_sha),
                    "delivery_paths": sorted(delivery_paths),
                    "application_paths": sorted(application_paths),
                }
            ],
        }

    async def _persist_run(
        self,
        session: AsyncSession,
        *,
        target_type: str,
        check_name: str,
        task_id: UUID,
        project_id: UUID,
        execution_attempt_id: UUID,
        execution_result_id: UUID,
        context_hash: str,
        patch_application_id: UUID | None,
        git_delivery_id: UUID | None,
        report: dict,
        source_metadata: dict | None,
    ) -> LocalCheckRunView:
        run_id = uuid4()
        status = report["status"]
        report_payload = {
            "id": str(run_id),
            "target_type": target_type,
            "check_name": check_name,
            "policy_version": LOCAL_CHECK_POLICY_VERSION,
            "uses_shell": False,
            "uses_git": False,
            **report,
        }
        stored = self.artifact_storage_service.store_text(
            namespace="local-checks",
            owner_id=run_id,
            filename="local_check_report.json",
            content=json.dumps(report_payload, ensure_ascii=False, indent=2, sort_keys=True),
        )
        artifact = self._execution_artifact(
            attempt_id=execution_attempt_id,
            task_id=task_id,
            project_id=project_id,
            stored=stored,
            metadata={
                "local_check_run_id": str(run_id),
                "target_type": target_type,
                "check_name": check_name,
                "contains_secrets": False,
            },
        )
        session.add(artifact)
        await session.flush()

        check_run = LocalCheckRun(
            id=run_id,
            task_id=task_id,
            project_id=project_id,
            patch_application_id=patch_application_id,
            git_delivery_id=git_delivery_id,
            execution_attempt_id=execution_attempt_id,
            execution_result_id=execution_result_id,
            check_artifact_id=artifact.id,
            context_hash=context_hash,
            target_type=target_type,
            check_name=check_name,
            status=status,
            summary=report["summary"],
            check_metadata={
                "policy_version": LOCAL_CHECK_POLICY_VERSION,
                "source_metadata_present": source_metadata is not None,
                "blockers": report.get("blockers", []),
                "uses_shell": False,
                "uses_git": False,
            },
        )
        session.add(check_run)
        await session.commit()
        await session.refresh(check_run)
        await session.refresh(artifact)
        return await self.get_check_run(session, check_run.id)

    async def _get_application(self, session: AsyncSession, application_id: UUID) -> PatchApplication:
        application = await session.get(PatchApplication, application_id)
        if application is None:
            raise NotFoundError(f"patch application not found: {application_id}")
        return application

    async def _get_delivery(self, session: AsyncSession, delivery_id: UUID) -> GitDelivery:
        delivery = await session.get(GitDelivery, delivery_id)
        if delivery is None:
            raise NotFoundError(f"git delivery not found: {delivery_id}")
        return delivery

    async def _get_artifact(self, session: AsyncSession, artifact_id: UUID) -> ExecutionArtifact:
        artifact = await session.get(ExecutionArtifact, artifact_id)
        if artifact is None:
            raise NotFoundError(f"execution artifact not found: {artifact_id}")
        return artifact

    async def _current_context_hash(self, session: AsyncSession, task_id: UUID) -> str:
        context_snapshot = await self.task_context_service.get_task_context_snapshot(session, task_id)
        context_hash = calculate_context_snapshot_hash(context_snapshot)
        if context_hash is None:
            raise NotFoundError(f"task context snapshot not found for task: {task_id}")
        return context_hash

    def _execution_artifact(
        self,
        *,
        attempt_id: UUID,
        task_id: UUID,
        project_id: UUID,
        stored: StoredArtifact,
        metadata: dict,
    ) -> ExecutionArtifact:
        return ExecutionArtifact(
            execution_attempt_id=attempt_id,
            task_id=task_id,
            project_id=project_id,
            kind="local_check_report",
            name="local_check_report.json",
            path=str(stored.path),
            content_type="application/json",
            size_bytes=stored.size_bytes,
            sha256=stored.sha256,
            artifact_metadata={
                **metadata,
                **self.artifact_storage_service.lifecycle_metadata(
                    stored,
                    artifact_type="local_check_report",
                    cleanup_eligible=False,
                ),
            },
        )
