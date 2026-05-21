from __future__ import annotations

from dataclasses import dataclass

from fastapi.routing import APIRoute
from sqlalchemy import ForeignKey

from app.db.base import Base


AUDIT_RETENTION_POLICY_VERSION = "audit-retention-beta-v1"


@dataclass(frozen=True)
class AuditRetentionRecord:
    table_name: str
    model_name: str
    critical: bool
    retention_status: str
    cascade_risk: bool
    tombstone_required_before_delete: bool


@dataclass(frozen=True)
class AuditRetentionPolicyView:
    policy_version: str
    status: str
    critical_records: list[AuditRetentionRecord]
    delete_routes_present: list[str]
    operational_delete_enabled: bool
    automatic_cleanup_enabled: bool
    worker_scheduler_queue_enabled: bool
    schema_change_deferred: bool
    blockers: list[str]
    warnings: list[str]


class AuditRetentionPolicyService:
    critical_models = {
        "ExecutionAttempt": "execution_attempts",
        "ExecutionResult": "execution_results",
        "ExecutionLog": "execution_logs",
        "ExecutionArtifact": "execution_artifacts",
        "PatchProposal": "patch_proposals",
        "PatchApplication": "patch_applications",
        "PatchReview": "patch_reviews",
        "AgentAssignment": "agent_assignments",
        "AgentConflict": "agent_conflicts",
        "GitDelivery": "git_deliveries",
        "GitDeliveryRollback": "git_delivery_rollbacks",
        "LocalCheckRun": "local_check_runs",
        "RemotePullRequest": "remote_pull_requests",
    }

    def get_policy(self, routes: list[APIRoute]) -> AuditRetentionPolicyView:
        delete_routes = sorted(route.path for route in routes if "DELETE" in getattr(route, "methods", set()))
        records = [
            AuditRetentionRecord(
                table_name=table_name,
                model_name=model_name,
                critical=True,
                retention_status="retain_until_explicit_cleanup",
                cascade_risk=self._table_has_cascade_fk(table_name),
                tombstone_required_before_delete=True,
            )
            for model_name, table_name in sorted(self.critical_models.items())
        ]
        cascade_tables = sorted(record.table_name for record in records if record.cascade_risk)
        warnings = []
        if cascade_tables:
            warnings.append("critical_records_still_have_cascade_foreign_keys")
        if delete_routes:
            warnings.append("delete_routes_present")
        return AuditRetentionPolicyView(
            policy_version=AUDIT_RETENTION_POLICY_VERSION,
            status="protected_by_operational_policy",
            critical_records=records,
            delete_routes_present=delete_routes,
            operational_delete_enabled=bool(delete_routes),
            automatic_cleanup_enabled=False,
            worker_scheduler_queue_enabled=False,
            schema_change_deferred=True,
            blockers=[],
            warnings=warnings,
        )

    def _table_has_cascade_fk(self, table_name: str) -> bool:
        table = Base.metadata.tables[table_name]
        for column in table.columns:
            for foreign_key in column.foreign_keys:
                if self._is_cascade(foreign_key):
                    return True
        return False

    def _is_cascade(self, foreign_key: ForeignKey) -> bool:
        return str(foreign_key.ondelete or "").upper() == "CASCADE"
