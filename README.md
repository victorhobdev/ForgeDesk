# ForgeDesk

ForgeDesk is being reset from an old chat/ask/git console into a local-first task orchestration platform.

The official target direction is:

```text
Task -> Briefing -> Gates -> Agents -> Coordinated execution -> Review -> Delivery
```

## Current State

The active runtime is a Task Core / Control Plane with a narrow Runtime Alpha. It contains:

- FastAPI application shell;
- PostgreSQL connection and Alembic migrations;
- health endpoint;
- Project registration as repository/context metadata;
- Task, Briefing, TaskBlock and TaskExecutionPlan planning records;
- GateDecision history and GateState current-gate tracking;
- Task Context read model, TaskEvent audit visibility and basic idempotency;
- provider/agent registry with `diagnostic_agent` and deterministic local `reviewer_agent`;
- read-only health and diagnostics endpoints;
- Runtime Alpha attempts/results/logs/artifacts for `read_only` diagnostic runs in a temp sandbox;
- PatchProposal, PatchReview and PatchApplication with explicit approval, path guards, backup and rollback;
- AgentAssignment/AgentConflict for sequential ownership and basic conflict prevention;
- GitDelivery local branch/commit after controlled application;
- read-only governed delivery lineage, allowlisted local checks, local GitDelivery rollback by revert commit, remote PR readiness/validation, controlled RemotePullRequest push, remote PR creation, read-only PR status sync, governed remote PR merge and guided delivery flow read model;
- minimal Next.js Task Core UI.

It does not currently implement shell/code execution, deploy, queues, workers, schedulers, provider-backed runtime agents or distributed multiagent execution. Runtime Alpha cannot write to the real working tree; writes only happen through the PatchApplication flow after explicit approval. Remote mutation is limited to explicit controlled push, create-pr and governed merge endpoints.

`Task.status` is a macrostate. Current planning detail comes from GateState, TaskContext active gates and derived readiness. Readiness is informational, not authorization.

## Legacy Archives

Archived code is reference material only and must not be imported by new runtime code:

- `legacy/old-ask-build-swe/`: old Ask/Build/Execution/SWE-AF flow.
- `legacy/old-chat-ask-git-runtime/`: old Chat/Message/Ask/Git operational shell.

## Development

The stack may not represent a usable product flow yet.

```bash
docker compose up -d --build
```

For split local development outside Docker:

1. Start PostgreSQL with `docker compose up db`.
2. Install backend dependencies with `python -m pip install -e backend`.
3. Install frontend dependencies with `pnpm --dir frontend install`.
4. Run database migrations with `alembic upgrade head` from `backend/`.
5. Start the backend with `uvicorn app.main:app --host 127.0.0.1 --port 8000` from `backend/`.
6. Start the frontend with `pnpm --dir frontend dev`.

## Documentation

- `docs/FORGEDESK_PRODUCT_SPEC.md` is the product source of truth.
- `docs/WORKFLOW_CONTRACT.md` defines Task, Briefing, Gates, Agents, Review, and Delivery contracts.
- `docs/CURRENT_STATE.md` tracks the real implementation state and gaps.
- `docs/RUNTIME_ALPHA_CONTRACT.md` defines the current read-only sandboxed runtime.
- `docs/EXECUTION_PLANE_CONTRACT.md` defines the broader future Execution Plane beyond Runtime Alpha.
- `docs/APPROVAL_GATE_CONTRACT.md` defines execution approval eligibility without execution runtime.
- `docs/EXECUTION_OPERATION_MODEL.md` defines execution request/operation intent and Runtime Alpha attempt boundaries.
- `docs/DRY_RUN_EXECUTION_PLANNER.md` defines dry-run previews that list future steps and blockers without executing.
- `docs/TOOL_PERMISSION_MATRIX.md` defines tool permissions; only `read_only` is allowed in Runtime Alpha.
- `docs/PRE_EXECUTION_REVIEW_CHECKLIST.md` defines the checklist before any future runtime milestone.
- `docs/PROVIDER_AGENT_REGISTRY.md` documents the provider/agent registry skeleton.
- `docs/OPERATIONS_OBSERVABILITY.md` documents health, diagnostics and safe operational logs.
- `docs/PATCH_PROPOSAL_CONTRACT.md`, `docs/PATCH_APPLICATION_CONTRACT.md`, `docs/AGENT_COORDINATION_CONTRACT.md` and `docs/GIT_DELIVERY_CONTRACT.md` document the controlled change and local delivery flow.
- `docs/GOVERNED_DELIVERY_LINEAGE.md`, `docs/LOCAL_CHECKS_CONTRACT.md` and `docs/REMOTE_PR_READINESS_CONTRACT.md` document the read-only lineage, allowlisted checks and remote PR readiness preview.
- `docs/AUDIT_RETENTION_POLICY.md` defines the alpha retention policy for critical audit records.
