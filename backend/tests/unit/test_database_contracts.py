import importlib

import pytest
from sqlalchemy import CheckConstraint, UniqueConstraint
from sqlalchemy.dialects.postgresql import UUID as PGUUID
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.db.base import Base
from app.models.briefing import Briefing
from app.models.change_control import (
    AgentAssignment,
    AgentConflict,
    GitDelivery,
    GitDeliveryRollback,
    LocalCheckRun,
    PatchApplication,
    PatchProposal,
    PatchReview,
    RemotePullRequest,
)
from app.models.default_autonomous_agent import DefaultAutonomousAgentInvocation
from app.models.execution_intent import ExecutionApprovalRecord, ExecutionOperation, ExecutionRequest
from app.models.execution_runtime import ExecutionArtifact, ExecutionAttempt, ExecutionLog, ExecutionResult
from app.models.gate_decision import GateDecision
from app.models.gate_state import GateState
from app.models.idempotency_record import IdempotencyRecord
from app.models.project import Project
from app.models.task import Task
from app.models.task_block import TaskBlock
from app.models.task_event import TaskEvent
from app.models.task_execution_plan import TaskExecutionPlan


def test_base_metadata_registers_vertical_slice_tables() -> None:
    assert set(Base.metadata.tables) == {
        "agent_assignments",
        "agent_conflicts",
        "git_deliveries",
        "git_delivery_rollbacks",
        "local_check_runs",
        "remote_pull_requests",
        "projects",
        "tasks",
        "briefings",
        "patch_applications",
        "patch_proposals",
        "patch_reviews",
        "execution_approval_records",
        "execution_artifacts",
        "execution_attempts",
        "execution_logs",
        "execution_operations",
        "execution_requests",
        "execution_results",
        "default_autonomous_agent_invocations",
        "gate_decisions",
        "gate_states",
        "idempotency_records",
        "task_blocks",
        "task_events",
        "task_execution_plans",
    }


@pytest.mark.asyncio
async def test_get_db_session_yields_async_session_instance(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DATABASE_URL", "postgresql+asyncpg://user:pass@localhost/test_db")
    session_module = importlib.import_module("app.db.session")
    session_module = importlib.reload(session_module)

    assert isinstance(session_module.SessionLocal, async_sessionmaker)

    session_generator = session_module.get_db_session()
    session = await anext(session_generator)

    try:
        assert isinstance(session, AsyncSession)
        assert session.sync_session.expire_on_commit is False
    finally:
        await session_generator.aclose()


def test_database_foundation_modules_are_wired_for_postgresql_only(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DATABASE_URL", "postgresql+asyncpg://user:pass@localhost/test_db")
    session_module = importlib.import_module("app.db.session")
    session_module = importlib.reload(session_module)

    assert session_module.engine.url.drivername == "postgresql+asyncpg"
    assert isinstance(Project.__table__.c.id.type, PGUUID)
    assert isinstance(Task.__table__.c.id.type, PGUUID)
    assert isinstance(TaskBlock.__table__.c.id.type, PGUUID)
    assert isinstance(TaskExecutionPlan.__table__.c.id.type, PGUUID)
    assert isinstance(Briefing.__table__.c.id.type, PGUUID)
    assert isinstance(PatchApplication.__table__.c.id.type, PGUUID)
    assert isinstance(PatchProposal.__table__.c.id.type, PGUUID)
    assert isinstance(PatchReview.__table__.c.id.type, PGUUID)
    assert isinstance(AgentAssignment.__table__.c.id.type, PGUUID)
    assert isinstance(AgentConflict.__table__.c.id.type, PGUUID)
    assert isinstance(GitDelivery.__table__.c.id.type, PGUUID)
    assert isinstance(LocalCheckRun.__table__.c.id.type, PGUUID)
    assert isinstance(GitDeliveryRollback.__table__.c.id.type, PGUUID)
    assert isinstance(RemotePullRequest.__table__.c.id.type, PGUUID)
    assert isinstance(DefaultAutonomousAgentInvocation.__table__.c.id.type, PGUUID)
    assert isinstance(ExecutionApprovalRecord.__table__.c.id.type, PGUUID)
    assert isinstance(ExecutionRequest.__table__.c.id.type, PGUUID)
    assert isinstance(ExecutionOperation.__table__.c.id.type, PGUUID)
    assert isinstance(ExecutionAttempt.__table__.c.id.type, PGUUID)
    assert isinstance(ExecutionResult.__table__.c.id.type, PGUUID)
    assert isinstance(ExecutionLog.__table__.c.id.type, PGUUID)
    assert isinstance(ExecutionArtifact.__table__.c.id.type, PGUUID)
    assert isinstance(GateDecision.__table__.c.id.type, PGUUID)
    assert isinstance(GateState.__table__.c.id.type, PGUUID)
    assert isinstance(IdempotencyRecord.__table__.c.id.type, PGUUID)
    assert isinstance(TaskEvent.__table__.c.id.type, PGUUID)
    assert Briefing.__table__.c.revision.nullable is False
    assert Briefing.__table__.c.revision.default.arg == 1
    assert TaskBlock.__table__.c.revision.nullable is False
    assert TaskBlock.__table__.c.revision.default.arg == 1
    assert TaskExecutionPlan.__table__.c.revision.nullable is False
    assert TaskExecutionPlan.__table__.c.revision.default.arg == 1
    assert GateDecision.__table__.c.status.default.arg == "active"
    assert GateDecision.__table__.c.superseded_at.nullable is True
    assert GateDecision.__table__.c.superseded_reason.nullable is True
    assert GateDecision.__table__.c.context_snapshot.nullable is True
    assert GateDecision.__table__.c.context_snapshot_hash.nullable is True
    assert GateDecision.__table__.c.context_snapshot_hash.type.length == 64
    assert GateDecision.__table__.c.source_type.nullable is False
    assert GateDecision.__table__.c.source_type.default.arg == "system"
    assert GateDecision.__table__.c.source_name.nullable is True
    assert GateDecision.__table__.c.source_metadata.nullable is True
    assert GateState.__table__.c.current_decision_id.nullable is True
    assert GateState.__table__.c.current_decision.nullable is True
    assert GateState.__table__.c.state.nullable is False
    assert GateState.__table__.c.state.default.arg == "missing"
    assert IdempotencyRecord.__table__.c.task_id.nullable is False
    assert IdempotencyRecord.__table__.c.key.nullable is False
    assert IdempotencyRecord.__table__.c.operation.nullable is False
    assert IdempotencyRecord.__table__.c.request_hash.nullable is True
    assert TaskEvent.__table__.c.task_id.nullable is False
    assert TaskEvent.__table__.c.project_id.nullable is True
    assert TaskEvent.__table__.c.event_type.nullable is False
    assert TaskEvent.__table__.c.metadata.nullable is True
    assert ExecutionApprovalRecord.__table__.c.approval_scope.default.arg == "planning_only"
    assert ExecutionApprovalRecord.__table__.c.context_snapshot.nullable is False
    assert ExecutionApprovalRecord.__table__.c.context_snapshot_hash.type.length == 64
    assert ExecutionApprovalRecord.__table__.c.validity_status.default.arg == "current"
    assert ExecutionRequest.__table__.c.status.default.arg == "requested"
    assert ExecutionRequest.__table__.c.validity_status.default.arg == "current"
    assert ExecutionRequest.__table__.c.approved_context_hash.type.length == 64
    assert ExecutionOperation.__table__.c.status.default.arg == "requested"
    assert ExecutionOperation.__table__.c.validity_status.default.arg == "current"
    assert ExecutionOperation.__table__.c.approved_context_hash.type.length == 64
    assert ExecutionOperation.__table__.c.dry_run_snapshot.nullable is True
    assert ExecutionAttempt.__table__.c.requested_action_class.nullable is False
    assert ExecutionAttempt.__table__.c.approved_context_hash.type.length == 64
    assert ExecutionAttempt.__table__.c.current_context_hash.type.length == 64
    assert ExecutionAttempt.__table__.c.runtime_policy_version.nullable is False
    assert ExecutionAttempt.__table__.c.sandbox_root.nullable is False
    assert ExecutionAttempt.__table__.c.status.default.arg == "created"
    assert ExecutionResult.__table__.c.status.nullable is False
    assert ExecutionLog.__table__.c.sequence.nullable is False
    assert ExecutionArtifact.__table__.c.kind.nullable is False
    assert ExecutionArtifact.__table__.c.sha256.type.length == 64
    assert PatchProposal.__table__.c.context_hash.type.length == 64
    assert PatchProposal.__table__.c.execution_artifact_id.nullable is False
    assert PatchProposal.__table__.c.status.default.arg == "proposed"
    assert PatchApplication.__table__.c.context_hash.type.length == 64
    assert PatchApplication.__table__.c.patch_proposal_id.nullable is False
    assert PatchApplication.__table__.c.rollback_available.default.arg is False
    assert PatchReview.__table__.c.context_hash.type.length == 64
    assert PatchReview.__table__.c.review_artifact_id.nullable is False
    assert AgentAssignment.__table__.c.context_hash.type.length == 64
    assert AgentAssignment.__table__.c.status.default.arg == "assigned"
    assert AgentConflict.__table__.c.status.default.arg == "open"
    assert GitDelivery.__table__.c.context_hash.type.length == 64
    assert GitDelivery.__table__.c.patch_application_id.nullable is False
    assert LocalCheckRun.__table__.c.context_hash.type.length == 64
    assert LocalCheckRun.__table__.c.check_artifact_id.nullable is False
    assert GitDeliveryRollback.__table__.c.context_hash.type.length == 64
    assert GitDeliveryRollback.__table__.c.git_delivery_id.nullable is False
    assert GitDeliveryRollback.__table__.c.rollback_artifact_id.nullable is True
    assert RemotePullRequest.__table__.c.context_hash.type.length == 64
    assert RemotePullRequest.__table__.c.git_delivery_id.nullable is False
    assert RemotePullRequest.__table__.c.readiness_snapshot.nullable is False
    assert RemotePullRequest.__table__.c.remote_validation_status.default.arg == "not_checked"
    assert RemotePullRequest.__table__.c.remote_validation_snapshot.nullable is True
    assert RemotePullRequest.__table__.c.remote_validation_checked_at.nullable is True
    assert RemotePullRequest.__table__.c.target_branch_validated_remotely.default.arg is False
    assert RemotePullRequest.__table__.c.source_branch_conflict_checked.default.arg is False
    assert RemotePullRequest.__table__.c.push_performed.default.arg is False
    assert RemotePullRequest.__table__.c.pushed_at.nullable is True
    assert RemotePullRequest.__table__.c.remote_branch.nullable is True
    assert RemotePullRequest.__table__.c.remote_commit_sha.nullable is True
    assert RemotePullRequest.__table__.c.push_status.default.arg == "not_pushed"
    assert RemotePullRequest.__table__.c.remote_branch_residual.default.arg is False
    assert RemotePullRequest.__table__.c.push_artifact_id.nullable is True
    assert RemotePullRequest.__table__.c.provider.nullable is True
    assert RemotePullRequest.__table__.c.pr_created.default.arg is False
    assert RemotePullRequest.__table__.c.pr_created_at.nullable is True
    assert RemotePullRequest.__table__.c.pr_title.nullable is True
    assert RemotePullRequest.__table__.c.pr_body_artifact_id.nullable is True
    assert RemotePullRequest.__table__.c.pr_creation_status.default.arg == "not_started"
    assert RemotePullRequest.__table__.c.pr_remote_state.nullable is True
    assert RemotePullRequest.__table__.c.pr_merged.default.arg is False
    assert RemotePullRequest.__table__.c.pr_review_status.nullable is True
    assert RemotePullRequest.__table__.c.pr_checks_status.nullable is True
    assert RemotePullRequest.__table__.c.pr_status_snapshot.nullable is True
    assert RemotePullRequest.__table__.c.pr_status_checked_at.nullable is True
    assert RemotePullRequest.__table__.c.reconciliation_status.default.arg == "not_checked"
    assert RemotePullRequest.__table__.c.reconciliation_snapshot.nullable is True
    assert RemotePullRequest.__table__.c.reconciliation_checked_at.nullable is True
    assert RemotePullRequest.__table__.c.reconciliation_remote_branch_exists.nullable is True
    assert RemotePullRequest.__table__.c.manual_resolution_note.nullable is True
    assert RemotePullRequest.__table__.c.manual_resolved_at.nullable is True
    assert RemotePullRequest.__table__.c.manual_resolved_by.nullable is True
    assert RemotePullRequest.__table__.c.merge_status.default.arg == "merge_not_ready"
    assert RemotePullRequest.__table__.c.merge_method.nullable is True
    assert RemotePullRequest.__table__.c.merge_commit_sha.nullable is True
    assert RemotePullRequest.__table__.c.merged_at.nullable is True
    assert RemotePullRequest.__table__.c.merge_snapshot.nullable is True
    assert RemotePullRequest.__table__.c.merge_checked_at.nullable is True
    assert RemotePullRequest.__table__.c.merge_artifact_id.nullable is True
    assert DefaultAutonomousAgentInvocation.__table__.c.context_hash.type.length == 64
    assert DefaultAutonomousAgentInvocation.__table__.c.plan.nullable is False
    assert DefaultAutonomousAgentInvocation.__table__.c.permissions.nullable is False
    assert DefaultAutonomousAgentInvocation.__table__.c.files_read.nullable is False
    assert DefaultAutonomousAgentInvocation.__table__.c.file_candidates.nullable is False
    assert DefaultAutonomousAgentInvocation.__table__.c.files_changed.nullable is False
    assert DefaultAutonomousAgentInvocation.__table__.c.command_runs.nullable is False
    assert DefaultAutonomousAgentInvocation.__table__.c.iterations_detail.nullable is False
    assert DefaultAutonomousAgentInvocation.__table__.c.retry_decisions.nullable is False
    assert DefaultAutonomousAgentInvocation.__table__.c.review.nullable is False
    assert DefaultAutonomousAgentInvocation.__table__.c.final_result.nullable is False
    assert DefaultAutonomousAgentInvocation.__table__.c.logs.nullable is False
    assert DefaultAutonomousAgentInvocation.__table__.c.artifacts.nullable is False
    check_constraints = {
        constraint.name
        for table in (
            PatchApplication.__table__,
            PatchReview.__table__,
            GitDelivery.__table__,
            LocalCheckRun.__table__,
            GitDeliveryRollback.__table__,
            RemotePullRequest.__table__,
            DefaultAutonomousAgentInvocation.__table__,
        )
        for constraint in table.constraints
        if isinstance(constraint, CheckConstraint)
    }
    assert "ck_patch_applications_applied_artifacts" in check_constraints
    assert "ck_patch_reviews_recommended_status" in check_constraints
    assert "ck_git_deliveries_committed_sha" in check_constraints
    assert "ck_local_check_runs_target_reference" in check_constraints
    assert "ck_git_delivery_rollbacks_audit_artifact" in check_constraints
    assert "ck_remote_pull_requests_pr_creation_status" in check_constraints
    assert "ck_remote_pull_requests_reconciliation_status" in check_constraints
    assert "ck_remote_pull_requests_merge_status" in check_constraints
    assert "ck_default_autonomous_agent_invocations_status" in check_constraints
    operation_request_unique_constraints = [
        constraint
        for constraint in ExecutionOperation.__table__.constraints
        if isinstance(constraint, UniqueConstraint)
        and constraint.name == "uq_execution_operations_execution_request_id"
    ]
    assert len(operation_request_unique_constraints) == 1
    assert [column.name for column in operation_request_unique_constraints[0].columns] == ["execution_request_id"]
    result_attempt_unique_constraints = [
        constraint
        for constraint in ExecutionResult.__table__.constraints
        if isinstance(constraint, UniqueConstraint)
        and constraint.name == "uq_execution_results_execution_attempt_id"
    ]
    assert len(result_attempt_unique_constraints) == 1
    assert [column.name for column in result_attempt_unique_constraints[0].columns] == ["execution_attempt_id"]
    assert Base.metadata.tables["agent_assignments"] is not None
    assert Base.metadata.tables["agent_conflicts"] is not None
    assert Base.metadata.tables["git_deliveries"] is not None
    assert Base.metadata.tables["git_delivery_rollbacks"] is not None
    assert Base.metadata.tables["local_check_runs"] is not None
    assert Base.metadata.tables["projects"] is not None
    assert Base.metadata.tables["tasks"] is not None
    assert Base.metadata.tables["task_blocks"] is not None
    assert Base.metadata.tables["task_execution_plans"] is not None
    assert Base.metadata.tables["briefings"] is not None
    assert Base.metadata.tables["patch_applications"] is not None
    assert Base.metadata.tables["patch_proposals"] is not None
    assert Base.metadata.tables["patch_reviews"] is not None
    assert Base.metadata.tables["gate_decisions"] is not None
    assert Base.metadata.tables["gate_states"] is not None
    assert Base.metadata.tables["idempotency_records"] is not None
    assert Base.metadata.tables["task_events"] is not None
    assert Base.metadata.tables["execution_approval_records"] is not None
    assert Base.metadata.tables["execution_requests"] is not None
    assert Base.metadata.tables["execution_operations"] is not None
    assert Base.metadata.tables["execution_attempts"] is not None
    assert Base.metadata.tables["execution_results"] is not None
    assert Base.metadata.tables["execution_logs"] is not None
    assert Base.metadata.tables["execution_artifacts"] is not None
    assert "chats" not in Base.metadata.tables
    assert "messages" not in Base.metadata.tables
    assert "executions" not in Base.metadata.tables
    assert "jobs" not in Base.metadata.tables
    assert "queues" not in Base.metadata.tables
    assert "workers" not in Base.metadata.tables
    assert "schedulers" not in Base.metadata.tables
