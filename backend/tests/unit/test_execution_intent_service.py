from pathlib import Path
from uuid import uuid4

import pytest
from pydantic import ValidationError as PydanticValidationError

from app.core.errors import ConflictError
from app.models.execution_intent import (
    ExecutionApprovalRecord,
    ExecutionOperation,
    ExecutionRequest,
)
from app.schemas.execution import ExecutionRequestResponse
from app.services.execution_intent_service import ExecutionIntentService
from app.services.task_context_service import calculate_context_snapshot_hash


REPO_ROOT = Path(__file__).resolve().parents[3]


def test_execution_intent_models_reject_runtime_statuses() -> None:
    common = {
        "task_id": uuid4(),
        "project_id": uuid4(),
        "requested_action_class": "read_only",
        "approved_context_hash": "a" * 64,
    }

    with pytest.raises(ValueError):
        ExecutionRequest(
            **common,
            execution_approval_record_id=uuid4(),
            status="running",
        )

    with pytest.raises(ValueError):
        ExecutionOperation(
            **common,
            execution_request_id=uuid4(),
            execution_approval_record_id=uuid4(),
            status="queued",
        )


def test_execution_intent_schema_rejects_runtime_statuses() -> None:
    with pytest.raises(PydanticValidationError):
        ExecutionRequestResponse(
            id=uuid4(),
            task_id=uuid4(),
            project_id=uuid4(),
            execution_approval_record_id=uuid4(),
            requested_action_class="read_only",
            approved_context_hash="a" * 64,
            status="completed",
            validity_status="current",
            source_type="system",
            source_name="test",
            source_metadata=None,
            created_at="2026-05-18T00:00:00Z",
            updated_at="2026-05-18T00:00:00Z",
        )


def test_execution_approval_record_stores_snapshot_hash_and_planning_only_scope() -> None:
    snapshot = {"task": {"id": str(uuid4())}, "execution_readiness": {"is_candidate": True}}
    snapshot_hash = calculate_context_snapshot_hash(snapshot)

    record = ExecutionApprovalRecord(
        task_id=uuid4(),
        project_id=uuid4(),
        requested_action_class="read_only",
        decision="approved_for_planning",
        approval_scope="planning_only",
        permission_decision="allowed_for_planning",
        permission_policy_version="p29-tool-permission-matrix-v1",
        context_snapshot=snapshot,
        context_snapshot_hash=snapshot_hash,
        missing_requirements=[],
        blocking_reasons=[],
    )

    assert record.approval_scope == "planning_only"
    assert record.context_snapshot == snapshot
    assert record.context_snapshot_hash == snapshot_hash


def test_execution_approval_record_rejects_non_planning_scope() -> None:
    with pytest.raises(ValueError):
        ExecutionApprovalRecord(
            task_id=uuid4(),
            project_id=uuid4(),
            requested_action_class="read_only",
            decision="approved_for_planning",
            approval_scope="runtime",
            permission_decision="allowed_for_planning",
            permission_policy_version="p29-tool-permission-matrix-v1",
            context_snapshot={"task": {"id": str(uuid4())}},
            context_snapshot_hash="a" * 64,
            missing_requirements=[],
            blocking_reasons=[],
        )


def test_execution_intent_stale_detection_uses_current_context_hash() -> None:
    task_id = uuid4()
    project_id = uuid4()
    approval_id = uuid4()
    request_id = uuid4()
    approved_hash = "a" * 64
    current_hash = "b" * 64
    service = ExecutionIntentService()
    approval_record = ExecutionApprovalRecord(
        id=approval_id,
        task_id=task_id,
        project_id=project_id,
        requested_action_class="read_only",
        decision="approved_for_planning",
        approval_scope="planning_only",
        permission_decision="allowed_for_planning",
        permission_policy_version="p29-tool-permission-matrix-v1",
        context_snapshot={"task": {"id": str(task_id)}},
        context_snapshot_hash=approved_hash,
        missing_requirements=[],
        blocking_reasons=[],
        validity_status="current",
    )
    execution_request = ExecutionRequest(
        id=request_id,
        task_id=task_id,
        project_id=project_id,
        execution_approval_record_id=approval_id,
        requested_action_class="read_only",
        approved_context_hash=approved_hash,
        status="approved_for_planning",
        validity_status="current",
    )
    operation = ExecutionOperation(
        task_id=task_id,
        project_id=project_id,
        execution_request_id=request_id,
        execution_approval_record_id=approval_id,
        requested_action_class="read_only",
        approved_context_hash=approved_hash,
        status="approved_for_planning",
        validity_status="current",
    )

    view = service._view(
        approval_record,
        execution_request,
        operation,
        current_context_hash=current_hash,
    )

    assert view.stale_flags.approval_record_stale is True
    assert view.stale_flags.request_stale is True
    assert view.stale_flags.operation_stale is True
    assert view.stale_flags.effective_stale is True


def test_execution_intent_rejects_action_class_mismatch_in_audit_trail() -> None:
    task_id = uuid4()
    project_id = uuid4()
    approval_id = uuid4()
    request_id = uuid4()
    approved_hash = "a" * 64
    service = ExecutionIntentService()
    approval_record = ExecutionApprovalRecord(
        id=approval_id,
        task_id=task_id,
        project_id=project_id,
        requested_action_class="read_only",
        decision="approved_for_planning",
        approval_scope="planning_only",
        permission_decision="allowed_for_planning",
        permission_policy_version="p29-tool-permission-matrix-v1",
        context_snapshot={"task": {"id": str(task_id)}},
        context_snapshot_hash=approved_hash,
        missing_requirements=[],
        blocking_reasons=[],
        validity_status="current",
    )
    execution_request = ExecutionRequest(
        id=request_id,
        task_id=task_id,
        project_id=project_id,
        execution_approval_record_id=approval_id,
        requested_action_class="read_only",
        approved_context_hash=approved_hash,
        status="approved_for_planning",
        validity_status="current",
    )
    operation = ExecutionOperation(
        task_id=task_id,
        project_id=project_id,
        execution_request_id=request_id,
        execution_approval_record_id=approval_id,
        requested_action_class="write_project_files",
        approved_context_hash=approved_hash,
        status="approved_for_planning",
        validity_status="current",
    )

    with pytest.raises(ConflictError, match="internally inconsistent"):
        service._view(
            approval_record,
            execution_request,
            operation,
            current_context_hash=approved_hash,
        )


def test_execution_intent_service_reuses_task_context_hash_function() -> None:
    source = (REPO_ROOT / "backend" / "app" / "services" / "execution_intent_service.py").read_text()

    assert "calculate_context_snapshot_hash" in source
    assert "hashlib" not in source


def test_execution_intent_service_has_no_runtime_or_orchestration_calls() -> None:
    source = (REPO_ROOT / "backend" / "app" / "services" / "execution_intent_service.py").read_text()

    for forbidden in (
        "subprocess",
        "os.system",
        "Popen",
        "asyncio.create_subprocess",
        "git_service",
        "celery",
        "rq",
        "agent.run",
        "executor",
        "queue",
        "worker",
        "scheduler",
    ):
        assert forbidden not in source
