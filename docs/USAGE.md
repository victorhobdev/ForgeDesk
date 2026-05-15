# Usage

## Operator Workflow

ForgeDesk is intended for a single local operator managing one or more local repositories through a backend-controlled workflow.

The practical local flow is:

1. Start PostgreSQL, then run `alembic upgrade head`.
2. Start the backend with `uvicorn app.main:app --host 127.0.0.1 --port 8000`.
3. Start the frontend with `pnpm --dir frontend dev`.
4. Register a local repository as a project with the Compose-safe path `/host-projects/ForgeDesk` when the backend runs in Docker Compose.
5. Create a chat for that project.
6. Use Ask / Read-only for quick questions, or switch to Build for an explicit `safe_run` execution.
7. Refresh execution state from the backend.
8. Inspect backend-mediated Git status and diff.
9. If needed, confirm backend write actions for commit, pull rebase, push, or PR creation.

In Docker Compose, register both `host_path` and `container_path` with the mounted container path. For ForgeDesk itself, that means `/host-projects/ForgeDesk` in both fields. Do not paste a direct Windows host path in that mode; Windows paths only work when the backend is running outside Docker because the backend container cannot resolve raw `C:\...` paths.

## Starting The App

Minimal local startup:

```bash
docker compose up db
python -m pip install -e backend
pnpm --dir frontend install
```

Then in separate terminals:

```bash
alembic upgrade head
```

```bash
uvicorn app.main:app --host 127.0.0.1 --port 8000
```

```bash
pnpm --dir frontend dev
```

If you prefer the repository-managed container stack, `docker compose up` is also supported for local development.

If you use Compose for the full stack, prefer `docker compose up -d --build` so the backend, frontend, and database all start with the current images.

Frontend dependencies are managed with pnpm. Keep `frontend/pnpm-lock.yaml` versioned, and do not commit generated `node_modules/` or `.next/` directories.

## Projects, Chats, And Modes

- A project stores a local repository path that the backend validates before Git actions are allowed.
- A chat groups operator messages and execution history for that project.
- Ask / Read-only is the default chat mode. It is a prompt-first, read-only path that can optionally read safe text files inside the registered project, stores the user prompt plus assistant response, and does not create a SWE-AF execution.
- If the Ask provider is not configured, the chat still records the Ask turn and the assistant response is exactly `Ask provider is not configured.`.
- Build is the explicit execution mode. It keeps using the existing `safe_run` SWE-AF execution flow. It is slower and can modify files.
- Execution creation for this slice is limited to `safe_run` through backend routes.
- SWE-AF integration is backend-only. The browser never calls SWE-AF directly.

The operator flow is intentionally ordered as: project -> chat -> message -> Ask or Build -> status/result -> Git.

The frontend orchestration page lets you:

- select or create projects
- select or create chats
- submit Ask messages
- create and refresh Build executions
- inspect the latest health and Git data

## Git Inspection And Actions

The Git panel loads repository data through backend routes only.

- Status inspection corresponds to backend execution of `git status`.
- Diff inspection corresponds to backend execution of `git diff`.
- Write actions require explicit confirmation and call backend routes only.

Important operator expectations:

- The UI does not run `git status`, `git commit`, `git push`, or `gh pr create` directly from the browser.
- The backend is the only process allowed to perform Git or `gh` subprocess calls for the app.
- `git push` and `gh pr create` are never automatic side effects of creating a chat, sending a message, or refreshing an execution.

## Authentication And Credentials

Git and GitHub authentication still come from your local environment.

- `git push` succeeds only if the repository remote and your local Git credentials are already configured.
- `gh pr create` succeeds only if the GitHub CLI is installed and authenticated for the target repository.
- ForgeDesk does not mint credentials, prompt interactively on your behalf, or auto-trigger those commands.

For the precise route and command behavior, see `docs/GIT_OPERATIONS.md`.
