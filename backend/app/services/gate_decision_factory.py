from __future__ import annotations

from typing import Any
from uuid import UUID

from app.models.gate_decision import GateDecision
from app.schemas.task import CreateGateDecisionRequest
from app.services.task_context_service import calculate_context_snapshot_hash


MANUAL_GATE_SOURCE_NAME = "manual_gate_decision_endpoint"
BRIEFING_VALIDATION_SOURCE_NAME = "briefing_validation_service"
DECOMPOSITION_VALIDATION_SOURCE_NAME = "decomposition_validation_service"
EXECUTION_STRATEGY_VALIDATION_SOURCE_NAME = "execution_strategy_validation_service"
RISK_VALIDATION_SOURCE_NAME = "risk_validation_service"
OMNIROUTE_QUALIFICATION_PROVIDER_SOURCE_NAME = "omniroute_qualification_provider"
QUALIFICATION_PROVIDER_FAILURE_FALLBACK_SOURCE_NAME = "qualification_provider_failure_fallback"


class GateDecisionFactory:
    def create_manual(
        self,
        *,
        task_id: UUID,
        data: CreateGateDecisionRequest,
    ) -> GateDecision:
        return self._create(
            task_id=task_id,
            data=data,
            source_type="manual",
            source_name=MANUAL_GATE_SOURCE_NAME,
        )

    def create_internal_validator(
        self,
        *,
        task_id: UUID,
        data: CreateGateDecisionRequest,
        source_name: str,
        context_snapshot: dict[str, Any],
        source_metadata: dict[str, Any] | None = None,
    ) -> GateDecision:
        return self._create(
            task_id=task_id,
            data=data,
            context_snapshot=context_snapshot,
            source_type="internal_validator",
            source_name=source_name,
            source_metadata=source_metadata,
        )

    def create_provider(
        self,
        *,
        task_id: UUID,
        data: CreateGateDecisionRequest,
        source_name: str = OMNIROUTE_QUALIFICATION_PROVIDER_SOURCE_NAME,
        source_metadata: dict[str, Any] | None = None,
    ) -> GateDecision:
        return self._create(
            task_id=task_id,
            data=data,
            source_type="provider",
            source_name=source_name,
            source_metadata=source_metadata,
        )

    def create_system(
        self,
        *,
        task_id: UUID,
        data: CreateGateDecisionRequest,
        source_name: str,
        source_metadata: dict[str, Any] | None = None,
    ) -> GateDecision:
        return self._create(
            task_id=task_id,
            data=data,
            source_type="system",
            source_name=source_name,
            source_metadata=source_metadata,
        )

    def _create(
        self,
        *,
        task_id: UUID,
        data: CreateGateDecisionRequest,
        source_type: str,
        source_name: str | None,
        context_snapshot: dict[str, Any] | None = None,
        source_metadata: dict[str, Any] | None = None,
    ) -> GateDecision:
        return GateDecision(
            task_id=task_id,
            gate=data.gate,
            decision=data.decision,
            reason=data.reason or "",
            questions=data.questions or "",
            evidence=data.evidence or "",
            status="active",
            context_snapshot=context_snapshot,
            context_snapshot_hash=calculate_context_snapshot_hash(context_snapshot),
            source_type=source_type,
            source_name=source_name,
            source_metadata=source_metadata,
        )
