from uuid import uuid4

from app.schemas.task import CreateGateDecisionRequest
from app.services.gate_decision_factory import (
    BRIEFING_VALIDATION_SOURCE_NAME,
    MANUAL_GATE_SOURCE_NAME,
    OMNIROUTE_QUALIFICATION_PROVIDER_SOURCE_NAME,
    QUALIFICATION_PROVIDER_FAILURE_FALLBACK_SOURCE_NAME,
    GateDecisionFactory,
)
from app.services.task_context_service import calculate_context_snapshot_hash


def test_gate_decision_factory_creates_manual_decision_without_snapshot() -> None:
    factory = GateDecisionFactory()
    task_id = uuid4()

    gate_decision = factory.create_manual(
        task_id=task_id,
        data=CreateGateDecisionRequest(
            gate="qualification",
            decision="ask_user",
            questions="Qual detalhe falta?",
        ),
    )

    assert gate_decision.task_id == task_id
    assert gate_decision.status == "active"
    assert gate_decision.context_snapshot is None
    assert gate_decision.context_snapshot_hash is None
    assert gate_decision.source_type == "manual"
    assert gate_decision.source_name == MANUAL_GATE_SOURCE_NAME
    assert gate_decision.source_metadata is None


def test_gate_decision_factory_hashes_internal_validator_snapshot() -> None:
    factory = GateDecisionFactory()
    snapshot = {
        "task": {"id": str(uuid4()), "status": "ready_for_briefing"},
        "readiness": {"has_briefing": True},
    }

    gate_decision = factory.create_internal_validator(
        task_id=uuid4(),
        data=CreateGateDecisionRequest(
            gate="briefing",
            decision="continue",
            reason="Briefing complete.",
        ),
        source_name=BRIEFING_VALIDATION_SOURCE_NAME,
        context_snapshot=snapshot,
    )

    assert gate_decision.status == "active"
    assert gate_decision.context_snapshot == snapshot
    assert gate_decision.context_snapshot_hash == calculate_context_snapshot_hash(snapshot)
    assert gate_decision.source_type == "internal_validator"
    assert gate_decision.source_name == BRIEFING_VALIDATION_SOURCE_NAME


def test_gate_decision_factory_creates_provider_and_system_decisions() -> None:
    factory = GateDecisionFactory()
    provider_decision = factory.create_provider(
        task_id=uuid4(),
        data=CreateGateDecisionRequest(
            gate="qualification",
            decision="continue",
            reason="Task is clear.",
        ),
        source_name=OMNIROUTE_QUALIFICATION_PROVIDER_SOURCE_NAME,
    )
    system_decision = factory.create_system(
        task_id=uuid4(),
        data=CreateGateDecisionRequest(
            gate="qualification",
            decision="needs_human",
            reason="Provider failed.",
        ),
        source_name=QUALIFICATION_PROVIDER_FAILURE_FALLBACK_SOURCE_NAME,
    )

    assert provider_decision.status == "active"
    assert provider_decision.source_type == "provider"
    assert provider_decision.source_name == OMNIROUTE_QUALIFICATION_PROVIDER_SOURCE_NAME
    assert provider_decision.context_snapshot_hash is None
    assert system_decision.status == "active"
    assert system_decision.source_type == "system"
    assert system_decision.source_name == QUALIFICATION_PROVIDER_FAILURE_FALLBACK_SOURCE_NAME
    assert system_decision.context_snapshot_hash is None
