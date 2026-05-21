from __future__ import annotations

from fastapi import APIRouter, Request

from app.schemas.audit_retention import AuditRetentionPolicyResponse, AuditRetentionRecordResponse
from app.services.audit_retention_service import AuditRetentionPolicyService, AuditRetentionPolicyView


router = APIRouter(tags=["audit-retention"])

audit_retention_service = AuditRetentionPolicyService()


def _policy_response(view: AuditRetentionPolicyView) -> AuditRetentionPolicyResponse:
    return AuditRetentionPolicyResponse(
        policy_version=view.policy_version,
        status=view.status,
        critical_records=[
            AuditRetentionRecordResponse(
                table_name=record.table_name,
                model_name=record.model_name,
                critical=record.critical,
                retention_status=record.retention_status,
                cascade_risk=record.cascade_risk,
                tombstone_required_before_delete=record.tombstone_required_before_delete,
            )
            for record in view.critical_records
        ],
        delete_routes_present=view.delete_routes_present,
        operational_delete_enabled=view.operational_delete_enabled,
        automatic_cleanup_enabled=view.automatic_cleanup_enabled,
        worker_scheduler_queue_enabled=view.worker_scheduler_queue_enabled,
        schema_change_deferred=view.schema_change_deferred,
        blockers=view.blockers,
        warnings=view.warnings,
    )


@router.get("/audit-retention/policy", response_model=AuditRetentionPolicyResponse)
async def get_audit_retention_policy(request: Request) -> AuditRetentionPolicyResponse:
    view = audit_retention_service.get_policy(list(request.app.router.routes))
    return _policy_response(view)
