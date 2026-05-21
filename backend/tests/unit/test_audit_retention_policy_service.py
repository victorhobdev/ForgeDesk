from __future__ import annotations

from app.api.router import api_router
from app.services.audit_retention_service import AuditRetentionPolicyService


def test_audit_retention_policy_lists_critical_records_and_no_operational_delete() -> None:
    view = AuditRetentionPolicyService().get_policy(list(api_router.routes))
    tables = {record.table_name for record in view.critical_records}

    assert view.policy_version == "audit-retention-beta-v1"
    assert view.operational_delete_enabled is False
    assert view.delete_routes_present == []
    assert view.automatic_cleanup_enabled is False
    assert view.worker_scheduler_queue_enabled is False
    assert view.schema_change_deferred is True
    assert {
        "execution_attempts",
        "execution_results",
        "execution_logs",
        "execution_artifacts",
        "patch_proposals",
        "patch_applications",
        "patch_reviews",
        "agent_assignments",
        "agent_conflicts",
        "git_deliveries",
        "git_delivery_rollbacks",
        "local_check_runs",
        "remote_pull_requests",
    }.issubset(tables)
    assert all(record.tombstone_required_before_delete for record in view.critical_records)
    assert all(record.retention_status == "retain_until_explicit_cleanup" for record in view.critical_records)


def test_audit_retention_policy_surfaces_known_cascade_risk_without_schema_mutation() -> None:
    view = AuditRetentionPolicyService().get_policy(list(api_router.routes))
    cascade_tables = {record.table_name for record in view.critical_records if record.cascade_risk}

    assert "critical_records_still_have_cascade_foreign_keys" in view.warnings
    assert "remote_pull_requests" in cascade_tables
    assert "execution_artifacts" in cascade_tables
    assert view.blockers == []
