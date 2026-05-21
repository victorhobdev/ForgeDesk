from __future__ import annotations

import hashlib
from dataclasses import dataclass
from datetime import datetime, timezone
from uuid import UUID, uuid4

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import ConflictError, NotFoundError, ValidationError
from app.models.change_control import PatchProposal
from app.models.execution_runtime import ExecutionArtifact, ExecutionAttempt, ExecutionResult
from app.models.project import Project
from app.services.artifact_storage_service import ArtifactStorageService
from app.services.patch_diff_service import PatchDiffService
from app.services.task_context_service import TaskContextService, calculate_context_snapshot_hash


PATCH_PROPOSAL_POLICY_VERSION = "patch-proposal-policy-v1"


@dataclass(frozen=True)
class PatchProposalView:
    proposal: PatchProposal
    artifact: ExecutionArtifact
    current_context_hash: str
    effective_stale: bool


class PatchProposalService:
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

    async def create_patch_proposal(
        self,
        session: AsyncSession,
        attempt_id: UUID,
        *,
        title: str,
        summary: str,
        unified_diff: str,
        allowed_paths: list[str] | None = None,
        source_metadata: dict | None = None,
    ) -> PatchProposalView:
        attempt = await self._get_attempt(session, attempt_id)
        result = await self._get_result_for_attempt(session, attempt_id)
        project = await self._get_project(session, attempt.project_id)
        self._ensure_attempt_eligible(attempt, result)

        current_context_hash = await self._current_context_hash(session, attempt.task_id)
        if current_context_hash != attempt.current_context_hash:
            raise ConflictError("patch proposal blocked: context_stale")

        parsed_patch = self.patch_diff_service.parse_and_validate(
            unified_diff=unified_diff,
            project_root=project.host_path,
            allowed_paths=allowed_paths,
        )
        effective_allowed_paths = list(allowed_paths or parsed_patch.changed_paths)
        self.patch_diff_service.parse_and_validate(
            unified_diff=unified_diff,
            project_root=project.host_path,
            allowed_paths=effective_allowed_paths,
        )

        proposal_id = uuid4()
        stored_artifact = self.artifact_storage_service.store_text(
            namespace="patch-proposals",
            owner_id=proposal_id,
            filename="proposal.diff",
            content=unified_diff,
        )
        artifact = ExecutionArtifact(
            execution_attempt_id=attempt.id,
            task_id=attempt.task_id,
            project_id=attempt.project_id,
            kind="patch_proposal_diff",
            name="proposal.diff",
            path=str(stored_artifact.path),
            content_type="text/x-diff",
            size_bytes=stored_artifact.size_bytes,
            sha256=stored_artifact.sha256,
            artifact_metadata={
                "proposal_id": str(proposal_id),
                "context_hash": current_context_hash,
                "changed_paths": list(parsed_patch.changed_paths),
                **self.artifact_storage_service.lifecycle_metadata(
                    stored_artifact,
                    artifact_type="patch_proposal_diff",
                    cleanup_eligible=False,
                ),
                "contains_secrets": False,
            },
        )
        session.add(artifact)
        await session.flush()

        proposal = PatchProposal(
            id=proposal_id,
            task_id=attempt.task_id,
            project_id=attempt.project_id,
            execution_request_id=attempt.execution_request_id,
            execution_operation_id=attempt.execution_operation_id,
            execution_attempt_id=attempt.id,
            execution_result_id=result.id,
            execution_artifact_id=artifact.id,
            context_hash=current_context_hash,
            status="proposed",
            title=title,
            summary=summary,
            diff_sha256=hashlib.sha256(unified_diff.encode("utf-8")).hexdigest(),
            diff_size_bytes=parsed_patch.size_bytes,
            file_count=len(parsed_patch.changed_paths),
            changed_paths=list(parsed_patch.changed_paths),
            allowed_paths=effective_allowed_paths,
            proposal_metadata={
                "policy_version": PATCH_PROPOSAL_POLICY_VERSION,
                "diff_policy_version": parsed_patch.policy_version,
                "source_metadata_present": source_metadata is not None,
                "applies_patch": False,
                "writes_working_tree": False,
                "uses_git": False,
                "review_required": True,
            },
        )
        session.add(proposal)
        try:
            await session.commit()
        except Exception:
            await session.rollback()
            raise

        await session.refresh(artifact)
        await session.refresh(proposal)
        return PatchProposalView(
            proposal=proposal,
            artifact=artifact,
            current_context_hash=current_context_hash,
            effective_stale=False,
        )

    async def list_patch_proposals_for_attempt(
        self,
        session: AsyncSession,
        attempt_id: UUID,
    ) -> list[PatchProposalView]:
        result = await session.execute(
            select(PatchProposal).where(PatchProposal.execution_attempt_id == attempt_id)
        )
        proposals = result.scalars().all()
        views = []
        for proposal in proposals:
            views.append(await self._view(session, proposal))
        return sorted(views, key=lambda view: (view.proposal.created_at, str(view.proposal.id)))

    async def get_patch_proposal(self, session: AsyncSession, proposal_id: UUID) -> PatchProposalView:
        proposal = await session.get(PatchProposal, proposal_id)
        if proposal is None:
            raise NotFoundError(f"patch proposal not found: {proposal_id}")
        return await self._view(session, proposal)

    async def update_review_status(
        self,
        session: AsyncSession,
        proposal_id: UUID,
        *,
        status: str,
        reason: str | None = None,
    ) -> PatchProposalView:
        if status not in {"needs_review", "rejected", "accepted_for_application_later"}:
            raise ValidationError("patch proposal review status is not allowed.")
        proposal = await session.get(PatchProposal, proposal_id)
        if proposal is None:
            raise NotFoundError(f"patch proposal not found: {proposal_id}")
        view = await self._view(session, proposal)
        if view.effective_stale:
            proposal.status = "stale"
            proposal.updated_at = datetime.now(timezone.utc)
            await session.commit()
            raise ConflictError("patch proposal blocked: context_stale")

        proposal.status = status
        proposal.updated_at = datetime.now(timezone.utc)
        metadata = dict(proposal.proposal_metadata or {})
        metadata["last_review_status_reason"] = reason
        proposal.proposal_metadata = metadata
        await session.commit()
        await session.refresh(proposal)
        return await self._view(session, proposal)

    async def refresh_staleness(self, session: AsyncSession, proposal_id: UUID) -> PatchProposalView:
        proposal = await session.get(PatchProposal, proposal_id)
        if proposal is None:
            raise NotFoundError(f"patch proposal not found: {proposal_id}")
        view = await self._view(session, proposal)
        if view.effective_stale and proposal.status != "stale":
            proposal.status = "stale"
            proposal.updated_at = datetime.now(timezone.utc)
            await session.commit()
            await session.refresh(proposal)
            return await self._view(session, proposal)
        return view

    async def _view(self, session: AsyncSession, proposal: PatchProposal) -> PatchProposalView:
        artifact = await session.get(ExecutionArtifact, proposal.execution_artifact_id)
        if artifact is None:
            raise NotFoundError(f"patch proposal artifact not found: {proposal.execution_artifact_id}")
        current_context_hash = await self._current_context_hash(session, proposal.task_id)
        return PatchProposalView(
            proposal=proposal,
            artifact=artifact,
            current_context_hash=current_context_hash,
            effective_stale=current_context_hash != proposal.context_hash or proposal.status == "stale",
        )

    async def _current_context_hash(self, session: AsyncSession, task_id: UUID) -> str:
        context_snapshot = await self.task_context_service.get_task_context_snapshot(session, task_id)
        context_hash = calculate_context_snapshot_hash(context_snapshot)
        if context_hash is None:
            raise NotFoundError(f"task context snapshot not found for task: {task_id}")
        return context_hash

    async def _get_attempt(self, session: AsyncSession, attempt_id: UUID) -> ExecutionAttempt:
        attempt = await session.get(ExecutionAttempt, attempt_id)
        if attempt is None:
            raise NotFoundError(f"execution attempt not found: {attempt_id}")
        return attempt

    async def _get_result_for_attempt(self, session: AsyncSession, attempt_id: UUID) -> ExecutionResult:
        result = await session.execute(
            select(ExecutionResult).where(ExecutionResult.execution_attempt_id == attempt_id)
        )
        results = result.scalars().all()
        if not results:
            raise ConflictError("patch proposal requires an execution result.")
        if len(results) > 1:
            raise ConflictError("execution attempt has multiple results.")
        return results[0]

    async def _get_project(self, session: AsyncSession, project_id: UUID) -> Project:
        project = await session.get(Project, project_id)
        if project is None:
            raise NotFoundError(f"project not found: {project_id}")
        return project

    def _ensure_attempt_eligible(self, attempt: ExecutionAttempt, result: ExecutionResult) -> None:
        if attempt.requested_action_class != "read_only":
            raise ConflictError("patch proposal requires a read_only runtime attempt.")
        if attempt.status != "succeeded" or result.status != "succeeded":
            raise ConflictError("patch proposal requires a succeeded runtime attempt.")
