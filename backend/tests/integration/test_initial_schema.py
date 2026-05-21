from __future__ import annotations

from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[3]


def test_initial_migration_keeps_only_project_context_table() -> None:
    migration = REPO_ROOT / "backend" / "app" / "db" / "migrations" / "versions" / "0001_initial_schema.py"
    text = migration.read_text(encoding="utf-8")

    assert '"projects"' in text
    assert '"chats"' not in text
    assert '"messages"' not in text
    assert '"executions"' not in text


def test_task_core_migration_adds_only_first_core_tables() -> None:
    migration = REPO_ROOT / "backend" / "app" / "db" / "migrations" / "versions" / "0002_task_briefing_gate_core.py"
    text = migration.read_text(encoding="utf-8")

    assert '"tasks"' in text
    assert '"briefings"' in text
    assert '"gate_decisions"' in text
    assert '"chats"' not in text
    assert '"messages"' not in text
    assert '"executions"' not in text
    assert "safe_run" not in text


def test_ready_for_briefing_migration_updates_task_status_contract() -> None:
    migration = REPO_ROOT / "backend" / "app" / "db" / "migrations" / "versions" / "0003_ready_for_briefing_status.py"
    text = migration.read_text(encoding="utf-8")

    assert "ready_for_briefing" in text
    assert "ck_tasks_status" in text
    assert "executing" not in text
    assert "reviewing" not in text
    assert "delivered" not in text


def test_task_blocks_migration_adds_decomposition_without_execution_tables() -> None:
    migration = (
        REPO_ROOT
        / "backend"
        / "app"
        / "db"
        / "migrations"
        / "versions"
        / "0004_task_blocks_decomposition_gate.py"
    )
    text = migration.read_text(encoding="utf-8")

    assert '"task_blocks"' in text
    assert "decomposition" in text
    assert "planned" in text
    assert "running" not in text
    assert "completed" not in text
    assert "failed" not in text
    assert '"executions"' not in text
    assert "safe_run" not in text


def test_task_execution_plan_migration_adds_strategy_without_runtime_fields() -> None:
    migration = (
        REPO_ROOT
        / "backend"
        / "app"
        / "db"
        / "migrations"
        / "versions"
        / "0005_task_execution_plan_strategy_gate.py"
    )
    text = migration.read_text(encoding="utf-8")

    assert '"task_execution_plans"' in text
    assert "execution_strategy" in text
    assert "draft" in text
    assert "ready" in text
    assert "needs_revision" in text
    assert "blocked" in text
    assert "running" not in text
    assert "completed" not in text
    assert "failed" not in text
    assert "queued" not in text
    assert "submitted" not in text
    assert "executor_id" not in text
    assert "agent_id" not in text
    assert "execution_id" not in text
    assert "started_at" not in text
    assert "finished_at" not in text
    assert "output" not in text
    assert "logs" not in text
    assert '"executions"' not in text
    assert "safe_run" not in text


def test_gate_decision_status_migration_marks_historical_gate_validity() -> None:
    migration = (
        REPO_ROOT
        / "backend"
        / "app"
        / "db"
        / "migrations"
        / "versions"
        / "0006_gate_decision_status.py"
    )
    text = migration.read_text(encoding="utf-8")

    assert '"gate_decisions"' in text
    assert '"status"' in text
    assert '"superseded_at"' in text
    assert '"superseded_reason"' in text
    assert "active" in text
    assert "superseded" in text
    assert "ck_gate_decisions_status" in text
    assert '"executions"' not in text
    assert "agent_id" not in text


def test_gate_decision_context_snapshot_migration_adds_audit_payload() -> None:
    migration = (
        REPO_ROOT
        / "backend"
        / "app"
        / "db"
        / "migrations"
        / "versions"
        / "0007_gate_decision_context_snapshot.py"
    )
    text = migration.read_text(encoding="utf-8")

    assert '"gate_decisions"' in text
    assert '"context_snapshot"' in text
    assert "sa.JSON" in text
    assert '"executions"' not in text
    assert "agent_id" not in text


def test_gate_decision_context_snapshot_hash_migration_adds_stable_identifier() -> None:
    migration = (
        REPO_ROOT
        / "backend"
        / "app"
        / "db"
        / "migrations"
        / "versions"
        / "0008_gate_decision_context_snapshot_hash.py"
    )
    text = migration.read_text(encoding="utf-8")

    assert '"gate_decisions"' in text
    assert '"context_snapshot_hash"' in text
    assert "sa.String(length=64)" in text
    assert '"executions"' not in text
    assert "agent_id" not in text


def test_gate_decision_source_metadata_migration_adds_technical_origin() -> None:
    migration = (
        REPO_ROOT
        / "backend"
        / "app"
        / "db"
        / "migrations"
        / "versions"
        / "0009_gate_decision_source_metadata.py"
    )
    text = migration.read_text(encoding="utf-8")

    assert '"gate_decisions"' in text
    assert '"source_type"' in text
    assert '"source_name"' in text
    assert '"source_metadata"' in text
    assert 'server_default="system"' in text
    assert "ck_gate_decisions_source_type" in text
    assert "manual" in text
    assert "internal_validator" in text
    assert "provider" in text
    assert "system" in text
    assert "future_agent" in text
    assert '"executions"' not in text
    assert "agent_id" not in text


def test_artifact_revisions_migration_adds_minimal_version_fields() -> None:
    migration = (
        REPO_ROOT
        / "backend"
        / "app"
        / "db"
        / "migrations"
        / "versions"
        / "0010_artifact_revisions.py"
    )
    text = migration.read_text(encoding="utf-8")

    assert 'down_revision = "0009_gate_decision_source_metadata"' in text
    assert '"briefings"' in text
    assert '"task_blocks"' in text
    assert '"task_execution_plans"' in text
    assert '"revision"' in text
    assert "sa.Integer()" in text
    assert "nullable=False" in text
    assert 'server_default="1"' in text
    assert '"executions"' not in text
    assert "agent_id" not in text


def test_gate_states_migration_adds_formal_current_gate_state() -> None:
    migration = (
        REPO_ROOT
        / "backend"
        / "app"
        / "db"
        / "migrations"
        / "versions"
        / "0011_gate_states.py"
    )
    text = migration.read_text(encoding="utf-8")

    assert 'down_revision = "0010_artifact_revisions"' in text
    assert '"gate_states"' in text
    assert '"current_decision_id"' in text
    assert '"current_decision"' in text
    assert '"state"' in text
    assert 'server_default="missing"' in text
    assert "uq_gate_states_task_id_gate" in text
    assert "ck_gate_states_state" in text
    assert "ondelete=\"SET NULL\"" in text
    assert '"executions"' not in text
    assert "agent_id" not in text


def test_task_events_migration_adds_control_plane_audit_log() -> None:
    migration = (
        REPO_ROOT
        / "backend"
        / "app"
        / "db"
        / "migrations"
        / "versions"
        / "0012_task_events.py"
    )
    text = migration.read_text(encoding="utf-8")

    assert 'down_revision = "0011_gate_states"' in text
    assert '"task_events"' in text
    assert '"event_type"' in text
    assert '"message"' in text
    assert '"entity_type"' in text
    assert '"entity_id"' in text
    assert '"metadata"' in text
    assert '"source_type"' in text
    assert '"source_name"' in text
    assert '"executions"' not in text
    assert "agent_id" not in text


def test_idempotency_records_migration_adds_gate_operation_replay_keys() -> None:
    migration = (
        REPO_ROOT
        / "backend"
        / "app"
        / "db"
        / "migrations"
        / "versions"
        / "0013_idempotency_records.py"
    )
    text = migration.read_text(encoding="utf-8")

    assert 'down_revision = "0012_task_events"' in text
    assert '"idempotency_records"' in text
    assert '"key"' in text
    assert '"operation"' in text
    assert '"request_hash"' in text
    assert '"response_ref_type"' in text
    assert '"response_ref_id"' in text
    assert "uq_idempotency_records_task_operation_key" in text
    assert '"executions"' not in text
    assert "agent_id" not in text


def test_execution_intent_persistence_migration_adds_only_non_runtime_intent_tables() -> None:
    migration = (
        REPO_ROOT
        / "backend"
        / "app"
        / "db"
        / "migrations"
        / "versions"
        / "0014_execution_intent_persistence.py"
    )
    text = migration.read_text(encoding="utf-8")

    assert 'down_revision = "0013_idempotency_records"' in text
    assert '"execution_approval_records"' in text
    assert '"execution_requests"' in text
    assert '"execution_operations"' in text
    assert '"context_snapshot"' in text
    assert '"context_snapshot_hash"' in text
    assert '"approved_context_hash"' in text
    assert '"validity_status"' in text
    assert "uq_execution_operations_execution_request_id" in text
    assert "planning_only" in text
    assert "approved_for_planning" in text
    assert "current" in text
    assert "stale" in text
    for forbidden in (
        '"execution_attempts"',
        '"execution_results"',
        '"jobs"',
        '"queues"',
        '"workers"',
        '"schedulers"',
        "queued",
        "running",
        "completed",
        "failed",
        "needs_review",
        "executor_id",
        "agent_id",
        "dispatch",
    ):
        assert forbidden not in text


def test_runtime_alpha_audit_migration_adds_attempt_result_log_and_artifact_tables() -> None:
    migration = (
        REPO_ROOT
        / "backend"
        / "app"
        / "db"
        / "migrations"
        / "versions"
        / "0015_runtime_alpha_audit.py"
    )
    text = migration.read_text(encoding="utf-8")

    assert 'down_revision = "0014_execution_intent_persistence"' in text
    assert '"execution_attempts"' in text
    assert '"execution_results"' in text
    assert '"execution_logs"' in text
    assert '"execution_artifacts"' in text
    assert '"execution_request_id"' in text
    assert '"execution_operation_id"' in text
    assert '"current_context_hash"' in text
    assert '"sandbox_root"' in text
    assert "ck_execution_attempts_runtime_alpha_action" in text
    assert "requested_action_class = 'read_only'" in text
    assert "uq_execution_results_execution_attempt_id" in text
    for forbidden in (
        '"jobs"',
        '"queues"',
        '"workers"',
        '"schedulers"',
        "git_",
        "shell",
        "deploy",
    ):
        assert forbidden not in text


def test_remote_pull_requests_migration_adds_prepare_only_contract() -> None:
    migration = (
        REPO_ROOT
        / "backend"
        / "app"
        / "db"
        / "migrations"
        / "versions"
        / "0023_remote_pull_requests.py"
    )
    text = migration.read_text(encoding="utf-8")

    assert 'down_revision = "0022_git_delivery_rollbacks"' in text
    assert '"remote_pull_requests"' in text
    assert '"readiness_snapshot"' in text
    assert '"remote_url_sanitized"' in text
    assert '"credential_configured"' in text
    assert '"credential_validated_remotely"' in text
    assert '"remote_permission_validated"' in text
    assert '"push_performed"' in text
    assert '"pr_created"' in text
    assert "ready_for_remote_creation" in text
    assert "ck_remote_pull_requests_no_push_performed" in text
    assert "ck_remote_pull_requests_no_pr_created" in text
    assert "git push" not in text
    assert "httpx" not in text
    assert "import requests" not in text
    assert "shell=True" not in text


def test_remote_pr_read_only_validation_migration_adds_remote_snapshot_without_push() -> None:
    migration = (
        REPO_ROOT
        / "backend"
        / "app"
        / "db"
        / "migrations"
        / "versions"
        / "0024_remote_pr_read_only_validation.py"
    )
    text = migration.read_text(encoding="utf-8")

    assert 'down_revision = "0023_remote_pull_requests"' in text
    assert "target_branch_validated_remotely" in text
    assert "source_branch_conflict_checked" in text
    assert "remote_validation_scope" in text
    assert "remote_validation_status" in text
    assert "remote_validation_snapshot" in text
    assert "remote_validation_checked_at" in text
    assert "ck_remote_pull_requests_no_push_performed" not in text
    assert "git push" not in text
    assert "import requests" not in text
    assert "shell=True" not in text


def test_remote_pr_controlled_push_migration_adds_push_audit_without_pr_creation() -> None:
    migration = (
        REPO_ROOT
        / "backend"
        / "app"
        / "db"
        / "migrations"
        / "versions"
        / "0025_remote_pr_controlled_push.py"
    )
    text = migration.read_text(encoding="utf-8")

    assert 'down_revision = "0024_remote_pr_read_only_validation"' in text
    assert "ck_remote_pull_requests_no_push_performed" in text
    assert "push_performed" in text
    assert "pushed_at" in text
    assert "remote_branch" in text
    assert "remote_commit_sha" in text
    assert "push_status" in text
    assert "remote_branch_residual" in text
    assert "push_artifact_id" in text
    assert "remote_pr_push_report" in text
    assert "push_uncertain" in text
    assert "push_failed" in text
    assert "ck_remote_pull_requests_no_pr_created" not in text
    assert "shell=True" not in text
    assert "git merge" not in text
    assert "deploy" not in text


def test_remote_pr_creation_migration_allows_pr_audit_without_merge_or_deploy() -> None:
    migration = (
        REPO_ROOT
        / "backend"
        / "app"
        / "db"
        / "migrations"
        / "versions"
        / "0026_remote_pr_creation.py"
    )
    text = migration.read_text(encoding="utf-8")

    assert 'down_revision = "0025_remote_pr_controlled_push"' in text
    assert "ck_remote_pull_requests_no_pr_created" in text
    assert "provider" in text
    assert "pr_created_at" in text
    assert "pr_title" in text
    assert "pr_body_artifact_id" in text
    assert "pr_creation_status" in text
    assert "remote_pr_creation_report" in text
    assert "pr_created" in text
    assert "pr_already_exists" in text
    assert "shell=True" not in text
    assert "git merge" not in text
    assert "deploy" not in text


def test_remote_pr_status_sync_migration_adds_read_only_status_snapshot() -> None:
    migration = (
        REPO_ROOT
        / "backend"
        / "app"
        / "db"
        / "migrations"
        / "versions"
        / "0027_remote_pr_status_sync.py"
    )
    text = migration.read_text(encoding="utf-8")

    assert 'down_revision = "0026_remote_pr_creation"' in text
    assert "pr_remote_state" in text
    assert "pr_merged" in text
    assert "pr_review_status" in text
    assert "pr_checks_status" in text
    assert "pr_status_snapshot" in text
    assert "pr_status_checked_at" in text
    assert "shell=True" not in text
    assert "git merge" not in text
    assert "deploy" not in text


def test_remote_pr_reconciliation_migration_adds_read_only_manual_resolution_contract() -> None:
    migration = (
        REPO_ROOT
        / "backend"
        / "app"
        / "db"
        / "migrations"
        / "versions"
        / "0028_remote_pr_reconciliation.py"
    )
    text = migration.read_text(encoding="utf-8")

    assert 'down_revision = "0027_remote_pr_status_sync"' in text
    assert "reconciliation_status" in text
    assert "reconciliation_snapshot" in text
    assert "reconciliation_checked_at" in text
    assert "reconciliation_remote_branch_exists" in text
    assert "manual_resolution_note" in text
    assert "manual_resolved_at" in text
    assert "manual_resolved_by" in text
    assert "ck_remote_pull_requests_reconciliation_status" in text
    assert "manual_resolved" in text
    assert "shell=True" not in text
    assert "git merge" not in text
    assert "git push" not in text
    assert "deploy" not in text


def test_remote_pr_merge_governance_migration_adds_governed_merge_audit_contract() -> None:
    migration = (
        REPO_ROOT
        / "backend"
        / "app"
        / "db"
        / "migrations"
        / "versions"
        / "0029_remote_pr_merge_governance.py"
    )
    text = migration.read_text(encoding="utf-8")

    assert 'down_revision = "0028_remote_pr_reconciliation"' in text
    assert "merge_status" in text
    assert "merge_method" in text
    assert "merge_commit_sha" in text
    assert "merged_at" in text
    assert "merge_snapshot" in text
    assert "merge_checked_at" in text
    assert "merge_artifact_id" in text
    assert "remote_pr_merge_report" in text
    assert "ck_remote_pull_requests_merge_status" in text
    assert "merged" in text
    assert "shell=True" not in text
    assert "git reset" not in text
    assert "git checkout" not in text
    assert "git clean" not in text
    assert "deploy" not in text
