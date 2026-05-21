from app.db.base_class import Base


from app.models.briefing import Briefing  # noqa: E402,F401
from app.models.change_control import (  # noqa: E402,F401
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
from app.models.default_autonomous_agent import DefaultAutonomousAgentInvocation  # noqa: E402,F401
from app.models.execution_intent import ExecutionApprovalRecord, ExecutionOperation, ExecutionRequest  # noqa: E402,F401
from app.models.execution_runtime import ExecutionArtifact, ExecutionAttempt, ExecutionLog, ExecutionResult  # noqa: E402,F401
from app.models.gate_decision import GateDecision  # noqa: E402,F401
from app.models.gate_state import GateState  # noqa: E402,F401
from app.models.idempotency_record import IdempotencyRecord  # noqa: E402,F401
from app.models.project import Project  # noqa: E402,F401
from app.models.task import Task  # noqa: E402,F401
from app.models.task_block import TaskBlock  # noqa: E402,F401
from app.models.task_event import TaskEvent  # noqa: E402,F401
from app.models.task_execution_plan import TaskExecutionPlan  # noqa: E402,F401
