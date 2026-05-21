from __future__ import annotations

from pydantic import BaseModel


class AuditRetentionRecordResponse(BaseModel):
    table_name: str
    model_name: str
    critical: bool
    retention_status: str
    cascade_risk: bool
    tombstone_required_before_delete: bool


class AuditRetentionPolicyResponse(BaseModel):
    policy_version: str
    status: str
    critical_records: list[AuditRetentionRecordResponse]
    delete_routes_present: list[str]
    operational_delete_enabled: bool
    automatic_cleanup_enabled: bool
    worker_scheduler_queue_enabled: bool
    schema_change_deferred: bool
    blockers: list[str]
    warnings: list[str]
