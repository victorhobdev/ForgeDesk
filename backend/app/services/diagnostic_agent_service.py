from __future__ import annotations

from dataclasses import dataclass
from typing import Any


DIAGNOSTIC_AGENT_ID = "diagnostic_agent"
DIAGNOSTIC_AGENT_VERSION = "runtime-alpha-diagnostic-agent-v1"


@dataclass(frozen=True)
class DiagnosticAgentOutput:
    agent_id: str
    agent_version: str
    status: str
    context_hash: str
    summary: str
    findings: list[str]
    blockers: list[str]
    recommendations: list[str]


class DiagnosticAgentService:
    def run(
        self,
        *,
        context_snapshot: dict[str, Any],
        context_hash: str,
        context_summary: dict[str, Any],
    ) -> DiagnosticAgentOutput:
        findings: list[str] = []
        blockers: list[str] = []
        recommendations: list[str] = []

        briefing = context_snapshot.get("briefing")
        execution_plan = context_snapshot.get("execution_plan")
        task_blocks = context_snapshot.get("task_blocks")
        execution_readiness = context_snapshot.get("execution_readiness") or {}
        active_continue_gates = context_summary.get("active_continue_gates") or []

        if briefing is None:
            blockers.append("briefing_missing")
        else:
            findings.append("briefing_present")

        if not isinstance(task_blocks, list) or not task_blocks:
            blockers.append("task_blocks_missing")
        else:
            findings.append(f"task_blocks_present:{len(task_blocks)}")

        if execution_plan is None:
            blockers.append("execution_plan_missing")
        else:
            findings.append("execution_plan_present")

        if not execution_readiness.get("is_candidate"):
            blockers.append("execution_readiness_not_candidate")
        else:
            findings.append("execution_readiness_candidate")

        missing_gates = [
            gate
            for gate in ("briefing", "decomposition", "execution_strategy", "risk")
            if gate not in active_continue_gates
        ]
        for gate in missing_gates:
            blockers.append(f"{gate}_gate_not_continue")

        if blockers:
            recommendations.append("Revalidate the Control Plane before another Runtime Alpha attempt.")
        else:
            recommendations.append("Runtime Alpha diagnostic found no Control Plane blockers.")

        task_title = context_summary.get("task_title") or "task"
        return DiagnosticAgentOutput(
            agent_id=DIAGNOSTIC_AGENT_ID,
            agent_version=DIAGNOSTIC_AGENT_VERSION,
            status="succeeded" if not blockers else "blocked",
            context_hash=context_hash,
            summary=f"Diagnostic completed for {task_title}.",
            findings=findings,
            blockers=blockers,
            recommendations=recommendations,
        )
