# ForgeDesk

ForgeDesk is a local-first operator console for running a FastAPI backend, a Next.js frontend, PostgreSQL persistence, and SWE-AF-backed `safe_run` executions against repositories on your machine.

The current runnable slice supports:

- registering a local Git repository as a project
- creating chats and messages for that project
- asking fast read-only questions through Ask / Read-only
- creating and refreshing `safe_run` executions through the backend
- inspecting Git status and diff through backend routes
- triggering backend-mediated `git commit`, `git pull --rebase`, `git push`, and `gh pr create` with explicit confirmation

## Runtime Boundaries

- The backend is the only process that talks to local Git, the `gh` CLI, the filesystem repository path, or SWE-AF HTTP endpoints.
- The frontend only calls backend routes. UI actions for Git status, diff, commit, pull, push, and PR creation do not shell out locally from the browser.
- Ask / Read-only is the default chat mode. It is prompt-first, only reads allowed text files inside the registered project path when context is supplied, persists the user prompt plus assistant answer, and never creates a SWE-AF execution.
- If the Ask provider is not configured, the chat still records the Ask turn and the assistant reply is exactly `Ask provider is not configured.`.
- Build is the explicit execution mode. It keeps using the existing SWE-AF `safe_run` execution flow and can change repository files.
- `git push` and `gh pr create` are never auto-triggered. They only run after an explicit UI or API request with confirmation.
- `git push` and `gh pr create` still require local authentication that is valid for your machine and repository. ForgeDesk does not bypass Git or GitHub credentials.

## Applications

- `backend/`: FastAPI application package exposed as `from app.main import app`
- `frontend/`: Next.js application package with the app entrypoint in `src/app`
- `docs/SETUP.md`: local environment and startup instructions
- `docs/USAGE.md`: operator workflow for projects, chats, executions, and runtime commands
- `docs/GIT_OPERATIONS.md`: backend-mediated Git and PR behavior, confirmations, and auth expectations

## Quick Start

For the full local Docker workflow, run:

```bash
docker compose up -d --build
```

The Compose backend runs database migrations before starting FastAPI.

When registering a project through the UI while using Docker Compose, use the Compose-safe mounted path on both fields. For this repository, the concrete value is `/host-projects/ForgeDesk` for both `host_path` and `container_path`:

- `host_path`: `/host-projects/ForgeDesk`
- `container_path`: `/host-projects/ForgeDesk`

For any other repository mounted into the same parent directory, keep the same pattern:

- `host_path`: `/host-projects/NOME_DO_PROJETO`
- `container_path`: `/host-projects/NOME_DO_PROJETO`

This Compose-safe registration pattern matters because the backend resolves project paths from inside the container namespace. Do not paste a direct Windows path, such as `C:\Users\Vitinho\Desktop\Projetos\ForgeDesk`, when the backend is running in Docker Compose. Windows paths only work when the backend is running directly on Windows outside Docker.

Ask / Read-only uses an OpenAI-compatible OmniRoute endpoint from the backend. Ask is the default, read-only mode and never creates a SWE-AF execution. Build is the explicit mode that creates a backend-managed `safe_run` execution and can change repository files. In Docker Compose, set:

```bash
OMNIROUTE_BASE_URL=http://host.docker.internal:20128/v1
OMNIROUTE_API_KEY=your-key
DEFAULT_ASK_MODEL=cx/gpt-5.4
```

If `OMNIROUTE_API_KEY` is not configured, Ask still succeeds as a chat turn and the assistant reply is `Ask provider is not configured.`. Build remains available.

For split local development outside Docker:

1. Start PostgreSQL with `docker compose up db`.
2. Install backend dependencies with `python -m pip install -e backend`.
3. Install frontend dependencies with `pnpm --dir frontend install`.
4. Run database migrations with `alembic upgrade head` from `backend/`.
5. Start the backend with `uvicorn app.main:app --host 127.0.0.1 --port 8000` from `backend/`.
6. Start the frontend with `pnpm --dir frontend dev`.

## Common Commands

- Database migrations: `alembic upgrade head`
- Backend server: `uvicorn app.main:app --host 127.0.0.1 --port 8000`
- Backend test dependencies: `python -m pip install -e 'backend[dev]'`
- Backend tests: `pytest backend/tests`
- Frontend install: `pnpm --dir frontend install`
- Frontend dev server: `pnpm --dir frontend dev`
- Frontend tests: `pnpm --dir frontend test -- --runInBand`
- Frontend build: `pnpm --dir frontend build`
- Local stack with containers: `docker compose up`
- Repository inspection concept used by the app: `git status`
- Pull request creation command executed by the backend: `gh pr create`

## Documentation

- See `docs/CURRENT_STATE.md` for the inspected implementation state and real gaps.
- See `docs/FORGEDESK_SCOPE.md` for product boundaries and MVP scope.
- See `docs/FORGEDESK_ROADMAP.md` for the phased roadmap.
- See `docs/WORKFLOW_CONTRACT.md` for the official Ask/Plan/Build/Review/Fix/Final Report contract.
- See `docs/RUN_STATE_MODEL.md` for the target run state model.
- See `docs/LOOP_POLICY.md` for controlled review/test/fix loop rules.
- See `docs/AGENT_ROLES.md` for the logical MVP agent roles.
- See `docs/OUT_OF_SCOPE.md` for explicit non-goals.
- See `docs/SETUP.md` for environment files, PostgreSQL setup, and exact startup commands.
- See `docs/USAGE.md` for the end-to-end local operator flow.
- See `docs/GIT_OPERATIONS.md` for the Git route surface, explicit confirmation rules, and authentication caveats.

## Frontend Package Management

The frontend uses pnpm. `frontend/pnpm-lock.yaml` is versioned as the dependency contract, while `node_modules/` and `.next/` are generated locally and must not be committed.
