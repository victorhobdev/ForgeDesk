# Setup

## Overview

ForgeDesk runs as a local stack made up of:

- PostgreSQL for persistence
- a FastAPI backend in `backend/`
- a Next.js frontend in `frontend/`
- optional SWE-AF services reached by the backend over HTTP

The default local operator setup is backend on `http://127.0.0.1:8000` and frontend on `http://localhost:3000`.

## Environment Files

Backend settings live in `backend/.env`. Start from `backend/.env.example` and update values for your machine.

Important backend variables:

- `DATABASE_URL=postgresql://forgedesk:forgedesk@localhost:5432/forgedesk`
- `BACKEND_CORS_ORIGIN=http://localhost:3000`
- `SWE_AF_BASE_URL=http://localhost:8080`
- `SWE_PLANNER_HEALTH_URL=http://localhost:8003/health`
- `SWE_FAST_HEALTH_URL=http://localhost:8004/health`
- `OMNIROUTE_BASE_URL=http://localhost:20128/v1`
- `OMNIROUTE_API_KEY=...`
- `DEFAULT_ASK_MODEL=cx/gpt-5.4`

Frontend settings live in `frontend/.env.local`. Start from `frontend/.env.local.example`.

- `NEXT_PUBLIC_API_BASE_URL=http://localhost:8000`

The frontend only talks to the backend base URL. It does not call SWE-AF endpoints directly.

Ask / Read-only is the default chat mode. It uses OmniRoute from the backend through an OpenAI-compatible `/chat/completions` endpoint, stays read-only, and never creates a SWE-AF execution. Build is the explicit mode and uses the existing SWE-AF `safe_run` execution path.

## Local Database

Use Docker Compose if you want a local PostgreSQL instance managed by the repository:

```bash
docker compose up db
```

To run the full local stack in containers instead of separate terminals, use:

```bash
docker compose up -d --build
```

In Docker Compose, the backend container mounts `C:/Users/Vitinho/Desktop/Projetos` at `/host-projects`. Register projects in the UI with the Compose-safe mounted container path on both fields, not the Windows path:

```text
host_path=/host-projects/NOME_DO_PROJETO
container_path=/host-projects/NOME_DO_PROJETO
```

For example, the Windows repository `C:\Users\Vitinho\Desktop\Projetos\ForgeDesk` is registered as:

```text
host_path=/host-projects/ForgeDesk
container_path=/host-projects/ForgeDesk
```

Direct Windows paths only work when the backend is running outside Docker, because the backend process inside Compose resolves repository paths from the mounted container filesystem.

Use `/host-projects/ForgeDesk` as the concrete ForgeDesk example whenever you register this repository through the UI while Compose is running the backend. The same Compose-safe value belongs in both `host_path` and `container_path` for this repo.

If you already run PostgreSQL locally, point `DATABASE_URL` at that instance instead.

## Backend Install And Migrations

Install the backend package from the repository root:

```bash
python -m pip install -e backend
```

Run the schema migration from `backend/`:

```bash
alembic upgrade head
```

This slice is PostgreSQL-only. `alembic upgrade head` is the expected schema setup path. In Docker Compose, the backend command runs this automatically before starting Uvicorn, so a fresh database does not break `/projects`.

## Backend Runtime

Start the backend from `backend/` with the documented local port:

```bash
uvicorn app.main:app --host 127.0.0.1 --port 8000
```

The backend owns:

- database access
- SWE-AF health and execution calls
- project path validation
- all Git and `gh` subprocess execution

When running in Docker Compose, the backend reaches host SWE-AF services through:

- `SWE_AF_BASE_URL=http://host.docker.internal:8080`
- `SWE_PLANNER_HEALTH_URL=http://host.docker.internal:8003/health`
- `SWE_FAST_HEALTH_URL=http://host.docker.internal:8004/health`

In Docker Compose, Ask reaches host OmniRoute through:

- `OMNIROUTE_BASE_URL=http://host.docker.internal:20128/v1`
- `OMNIROUTE_API_KEY` supplied from your shell or `.env`
- `DEFAULT_ASK_MODEL=cx/gpt-5.4`

If `OMNIROUTE_API_KEY` is missing, Ask still persists the user prompt and assistant reply, and the assistant message is exactly `Ask provider is not configured.`. Build continues to work independently.

## Frontend Runtime

Install frontend dependencies:

```bash
pnpm --dir frontend install
```

Start the frontend development server:

```bash
pnpm --dir frontend dev
```

Open the frontend in the browser and it will call the backend at `NEXT_PUBLIC_API_BASE_URL`.

The frontend package manager is pnpm. `frontend/pnpm-lock.yaml` is versioned for repeatable installs; `node_modules/` and `.next/` are generated local outputs and are ignored.

Frontend validation commands:

```bash
pnpm --dir frontend test -- --runInBand
pnpm --dir frontend build
```

## Sanity Checks

After startup, the main operator loop should have these runtime surfaces available:

- backend health at `/health`
- project, chat, message, and execution routes on the backend
- Ask / Read-only turns that stay read-only and Build turns that create `safe_run` executions
- backend Git status and diff routes that wrap `git status` and `git diff`
- backend write routes that wrap commit, pull rebase, push, and PR creation

The operator flow remains: project -> chat -> message -> Ask or Build -> status/result -> Git.

For the operator workflow after startup, continue with `docs/USAGE.md`.
