from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from uuid import UUID, uuid4

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import ConflictError, NotFoundError, ValidationError
from app.models.change_control import PatchProposal, PatchReview
from app.models.execution_runtime import ExecutionArtifact
from app.models.project import Project
from app.services.artifact_storage_service import ArtifactStorageService, StoredArtifact
from app.services.patch_diff_service import PatchDiffService
from app.services.task_context_service import TaskContextService, calculate_context_snapshot_hash


PATCH_REVIEW_POLICY_VERSION = "patch-review-policy-v1"
REVIEWER_AGENT_ID = "reviewer_agent"


@dataclass(frozen=True)
class PatchReviewView:
    review: PatchReview
    proposal: PatchProposal
    review_artifact: ExecutionArtifact
    current_context_hash: str
    effective_stale: bool


class PatchReviewService:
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

    async def review_patch_proposal(
        self,
        session: AsyncSession,
        proposal_id: UUID,
        *,
        reviewer_role: str = REVIEWER_AGENT_ID,
        source_metadata: dict | None = None,
    ) -> PatchReviewView:
        if reviewer_role != REVIEWER_AGENT_ID:
            raise ValidationError("reviewer_role is not allowed.")
        proposal = await self._get_proposal(session, proposal_id)
        patch_artifact = await self._get_artifact(session, proposal.execution_artifact_id)
        project = await self._get_project(session, proposal.project_id)
        current_context_hash = await self._current_context_hash(session, proposal.task_id)
        unified_diff = patch_artifact.path and self._read_text_artifact(patch_artifact)

        decision = "approved"
        recommended_status = "accepted_for_application_later"
        findings: list[dict] = []
        if current_context_hash != proposal.context_hash or proposal.status == "stale":
            decision = "blocked"
            recommended_status = "stale"
            findings.append({"severity": "blocker", "code": "context_stale"})
        elif proposal.status == "rejected":
            decision = "rejected"
            recommended_status = "rejected"
            findings.append({"severity": "high", "code": "proposal_already_rejected"})
        elif proposal.file_count > 10:
            decision = "needs_human"
            recommended_status = "needs_review"
            findings.append({"severity": "medium", "code": "large_file_count"})
        else:
            self.patch_diff_service.parse_and_validate(
                unified_diff=unified_diff,
                project_root=project.host_path,
                allowed_paths=proposal.allowed_paths,
            )
            findings.append({"severity": "info", "code": "scoped_diff_validated"})

        review_id = uuid4()
        report_payload = {
            "review_id": str(review_id),
            "proposal_id": str(proposal.id),
            "reviewer_role": reviewer_role,
            "decision": decision,
            "recommended_proposal_status": recommended_status,
            "findings": findings,
            "policy_version": PATCH_REVIEW_POLICY_VERSION,
            "applies_patch": False,
            "uses_git": False,
            "uses_provider": False,
        }
        stored = self.artifact_storage_service.store_text(
            namespace="patch-reviews",
            owner_id=review_id,
            filename="review_report.json",
            content=json.dumps(report_payload, ensure_ascii=False, indent=2, sort_keys=True),
        )
        review_artifact = self._execution_artifact(
            attempt_id=proposal.execution_attempt_id,
            task_id=proposal.task_id,
            project_id=proposal.project_id,
            stored=stored,
            metadata={"proposal_id": str(proposal.id), "contains_secrets": False},
        )
        session.add(review_artifact)
        await session.flush()

        review = PatchReview(
            id=review_id,
            patch_proposal_id=proposal.id,
            task_id=proposal.task_id,
            project_id=proposal.project_id,
            execution_attempt_id=proposal.execution_attempt_id,
            execution_result_id=proposal.execution_result_id,
            review_artifact_id=review_artifact.id,
            context_hash=proposal.context_hash,
            reviewer_role=reviewer_role,
            decision=decision,
            recommended_proposal_status=recommended_status,
            findings=findings,
            review_metadata={
                "policy_version": PATCH_REVIEW_POLICY_VERSION,
                "source_metadata_present": source_metadata is not None,
                "deterministic": True,
                "uses_provider": False,
                "applies_patch": False,
            },
        )
        proposal.status = recommended_status
        proposal.updated_at = datetime.now(timezone.utc)
        session.add(review)
        await session.commit()
        await session.refresh(review)
        await session.refresh(review_artifact)
        await session.refresh(proposal)
        return PatchReviewView(
            review=review,
            proposal=proposal,
            review_artifact=review_artifact,
            current_context_hash=current_context_hash,
            effective_stale=current_context_hash != proposal.context_hash,
        )

    async def get_patch_review(self, session: AsyncSession, review_id: UUID) -> PatchReviewView:
        review = await session.get(PatchReview, review_id)
        if review is None:
            raise NotFoundError(f"patch review not found: {review_id}")
        proposal = await self._get_proposal(session, review.patch_proposal_id)
        review_artifact = await self._get_artifact(session, review.review_artifact_id)
        current_context_hash = await self._current_context_hash(session, proposal.task_id)
        return PatchReviewView(
            review=review,
            proposal=proposal,
            review_artifact=review_artifact,
            current_context_hash=current_context_hash,
            effective_stale=current_context_hash != review.context_hash,
        )

    async def _get_proposal(self, session: AsyncSession, proposal_id: UUID) -> PatchProposal:
        proposal = await session.get(PatchProposal, proposal_id)
        if proposal is None:
            raise NotFoundError(f"patch proposal not found: {proposal_id}")
        return proposal

    async def _get_artifact(self, session: AsyncSession, artifact_id: UUID) -> ExecutionArtifact:
        artifact = await session.get(ExecutionArtifact, artifact_id)
        if artifact is None:
            raise NotFoundError(f"execution artifact not found: {artifact_id}")
        return artifact

    async def _get_project(self, session: AsyncSession, project_id: UUID) -> Project:
        project = await session.get(Project, project_id)
        if project is None:
            raise NotFoundError(f"project not found: {project_id}")
        return project

    async def _current_context_hash(self, session: AsyncSession, task_id: UUID) -> str:
        context_snapshot = await self.task_context_service.get_task_context_snapshot(session, task_id)
        context_hash = calculate_context_snapshot_hash(context_snapshot)
        if context_hash is None:
            raise NotFoundError(f"task context snapshot not found for task: {task_id}")
        return context_hash

    def _read_text_artifact(self, artifact: ExecutionArtifact) -> str:
        artifact_path = Path(artifact.path)
        content = artifact_path.read_text(encoding="utf-8")
        content_hash = hashlib.sha256(content.encode("utf-8")).hexdigest()
        if content_hash != artifact.sha256:
            raise ConflictError("patch review blocked: artifact hash mismatch.")
        return content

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
            kind="patch_review_report",
            name="review_report.json",
            path=str(stored.path),
            content_type="application/json",
            size_bytes=stored.size_bytes,
            sha256=stored.sha256,
            artifact_metadata={
                **metadata,
                **self.artifact_storage_service.lifecycle_metadata(
                    stored,
                    artifact_type="patch_review_report",
                    cleanup_eligible=False,
                ),
            },
        )
