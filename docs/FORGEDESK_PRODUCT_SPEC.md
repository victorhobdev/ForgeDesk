# ForgeDesk — Product & Engineering Specification

## 1. Purpose of this document

This document is the source of truth for building **ForgeDesk**.

It is intended to be given to an agentic software engineering system such as SWE-AF so it can analyze the requirements, plan the architecture, decompose the work, and implement as much of the product as possible.

The goal is not to build a public SaaS, a Codex clone, or a fully polished commercial product. The goal is to build a **local-first development console** for one user, running on one machine, with a simple UI that makes SWE-AF usable through a persistent chat interface.

ForgeDesk should be practical, local, auditable, and useful for real development work.

---

## 2. Product name

**ForgeDesk**

Full name:

```text
ForgeDesk — Local Agentic Development Console
```

Short description:

```text
A local development console with persistent chat, project selection, SWE-AF execution, logs, diff, Git operations, and PR creation through GitHub CLI.
```

---

## 3. Product vision

ForgeDesk is a local desktop/browser-based console for using agentic software engineering tools against real local repositories.

The user should be able to:

1. open a local web interface;
2. register local projects;
3. open a chat for a selected project;
4. ask for a development task;
5. send the task to SWE-AF;
6. track the execution status;
7. inspect logs and results;
8. inspect Git status and diff;
9. create a commit with confirmation;
10. run `git pull --rebase` with confirmation;
11. push with confirmation;
12. open a Pull Request using GitHub CLI.

The system should make SWE-AF easier to use by hiding raw API calls and JSON payloads behind a simple local UI.

---

## 4. Non-goals

ForgeDesk must not try to be:

- a public SaaS;
- a multi-user platform;
- a clone of the Codex app;
- a full IDE;
- a replacement for VS Code;
- a replacement for GitHub;
- a replacement for SWE-AF;
- a replacement for OpenCode;
- a replacement for OmniRoute;
- a cloud service;
- a tool that exposes repositories online.

The correct scope is:

```text
Local UI + local backend + persistent state + SWE-AF integration + controlled Git operations.
```

---

## 5. Operating assumptions

ForgeDesk will run in the user's local development environment.

Assumptions:

- Windows host is the primary environment.
- SWE-AF is already cloned and configured.
- SWE-AF runs through Docker Compose.
- AgentField control plane is available at `http://localhost:8080`.
- SWE planner node is available at `http://localhost:8003`.
- SWE fast node is available at `http://localhost:8004`.
- OpenCode is configured inside SWE-AF containers.
- OmniRoute is running locally.
- OmniRoute exposes an OpenAI-compatible endpoint.
- Current working model is `omniroute/cx/gpt-5.4`.
- Git is installed on the host.
- GitHub CLI (`gh`) is installed and authenticated.
- PostgreSQL is available locally or through Docker.

---

## 6. High-level architecture

```text
Browser
  ↓
Next.js frontend
  ↓
FastAPI backend
  ↓
PostgreSQL
  ↓
SWE-AF / AgentField API
  ↓
OpenCode runtime
  ↓
OmniRoute
  ↓
Configured providers/models
```

The backend also performs local Git operations:

```text
FastAPI backend
  ↓
git status
git diff
git add
git commit
git pull --rebase
git push
gh pr create
```

The frontend never executes shell commands directly.

---

## 7. Required stack

### Frontend

Use:

- Next.js;
- React;
- TypeScript;
- Tailwind CSS.

The UI can be simple. Prioritize functionality over polish.

### Backend

Use:

- Python;
- FastAPI;
- Pydantic;
- SQLAlchemy or SQLModel;
- Alembic for migrations;
- httpx for HTTP calls to SWE-AF;
- subprocess with strict command allowlist for Git and GitHub CLI.

### Database

Use:

- PostgreSQL.

Do not use SQLite for the target implementation.

### External systems

ForgeDesk integrates with:

- SWE-AF / AgentField API;
- local Git;
- GitHub CLI;
- OmniRoute indirectly through SWE-AF/OpenCode.

---

## 8. Repository structure

Suggested structure:

```text
forgedesk/
  README.md
  docker-compose.yml
  .env.example

  backend/
    pyproject.toml
    alembic.ini
    app/
      main.py
      api/
        routes/
          health.py
          projects.py
          chats.py
          messages.py
          executions.py
          git.py
          settings.py
      core/
        config.py
        errors.py
        security.py
      db/
        session.py
        base.py
        migrations/
      models/
        project.py
        chat.py
        message.py
        execution.py
        execution_event.py
        execution_artifact.py
        git_operation.py
        pull_request.py
        setting.py
      schemas/
        project.py
        chat.py
        message.py
        execution.py
        git.py
        settings.py
      services/
        swe_af_client.py
        execution_service.py
        git_service.py
        project_service.py
        artifact_service.py
        path_service.py

  frontend/
    package.json
    next.config.ts
    src/
      app/
        page.tsx
        layout.tsx
      components/
        project-sidebar.tsx
        chat-panel.tsx
        execution-panel.tsx
        git-panel.tsx
        diff-viewer.tsx
      lib/
        api.ts
        types.ts

  docs/
    ARCHITECTURE.md
    SETUP.md
    USAGE.md
    SWE_AF_INTEGRATION.md
    GIT_OPERATIONS.md
```

This structure can be adjusted if the implementation finds a simpler layout, but the separation between frontend, backend, and database must remain clear.

---

## 9. Core user experience

The main screen should be divided into three practical areas:

```text
┌───────────────────────┬───────────────────────────────┬─────────────────────────────┐
│ Projects / Chats       │ Chat                          │ Execution / Git             │
│                       │                               │                             │
│ Project list           │ Message history               │ Current execution status    │
│ Chat list              │ User input                    │ Logs/result                 │
│ New project            │ Run button                    │ Changed files               │
│ New chat               │ Mode selector                 │ Diff                        │
│                       │                               │ Git buttons                 │
└───────────────────────┴───────────────────────────────┴─────────────────────────────┘
```

The UI does not need to be visually complex.

The core interaction is:

```text
select project → open chat → write task → run SWE-AF → inspect result → inspect diff → commit/push/PR if desired
```

---

## 10. Execution modes

ForgeDesk should expose simple modes.

### 10.1 Plan

Purpose:

- ask SWE-AF to plan the task;
- avoid code changes;
- return plan/results as chat response and execution artifact.

Expected backend behavior:

- call `swe-planner.plan`;
- save execution row;
- save status/events;
- save final result if available.

### 10.2 Safe Run

Purpose:

- run SWE-AF against a project;
- allow local file changes;
- prevent automatic commit/push/PR.

Expected backend behavior:

- call `swe-planner.build`;
- force `enable_github_pr=false`;
- force `check_ci=false` by default;
- use `runtime=open_code`;
- use default model `omniroute/cx/gpt-5.4`;
- save execution details;
- expose changed files and diff after execution.

### 10.3 Fast Run

Purpose:

- run a smaller/faster SWE-AF flow.

Expected backend behavior:

- call `swe-fast.build`;
- use the same safety defaults as Safe Run.

### 10.4 Review Only

Purpose:

- inspect current repository state without calling SWE-AF for a build.

Expected behavior:

- run Git status/diff commands only;
- optionally allow a textual review summary later;
- do not change files.

### 10.5 Git Operations

Purpose:

- let the user perform local Git actions after reviewing output.

Operations:

- status;
- diff;
- commit;
- pull --rebase;
- push;
- create PR.

All write operations require explicit confirmation.

---

## 11. SWE-AF integration

### 11.1 Base URL

Backend setting:

```env
SWE_AF_BASE_URL=http://localhost:8080
```

### 11.2 Health checks

Expected health endpoints:

```text
GET http://localhost:8080/health
GET http://localhost:8003/health
GET http://localhost:8004/health
```

### 11.3 Async execution endpoints

Expected AgentField endpoints:

```text
POST /api/v1/execute/async/swe-planner.plan
POST /api/v1/execute/async/swe-planner.build
POST /api/v1/execute/async/swe-fast.build
GET  /api/v1/executions/{execution_id}
```

If exact endpoint names differ, inspect the SWE-AF/AgentField API and adapt the client while preserving the same product behavior.

### 11.4 Default SWE-AF config

Use this default config unless overridden by project settings:

```json
{
  "runtime": "open_code",
  "models": {
    "default": "omniroute/cx/gpt-5.4"
  },
  "enable_github_pr": false,
  "check_ci": false,
  "enable_learning": false,
  "max_concurrent_issues": 1
}
```

### 11.5 Payload concept

For a project with container path `/host-projects/MyProject`, a Safe Run request should be equivalent to:

```json
{
  "input": {
    "goal": "User task goes here",
    "repo_path": "/host-projects/MyProject",
    "config": {
      "runtime": "open_code",
      "models": {
        "default": "omniroute/cx/gpt-5.4"
      },
      "enable_github_pr": false,
      "check_ci": false,
      "enable_learning": false,
      "max_concurrent_issues": 1
    }
  }
}
```

The frontend should not expose this raw JSON by default.

---

## 12. Project path model

Because SWE-AF runs in Docker, each project needs both a host path and a container path.

Example:

```text
host_path:
C:\Users\Vitinho\Desktop\Projetos\WorkFlow-Global

container_path:
/host-projects/WorkFlow-Global
```

The system should store both.

The backend must validate:

- the host path exists;
- the host path is a Git repository;
- the container path is not empty;
- the project is inside an allowed base directory, if such setting exists.

The first implementation can require manual entry of both paths.

Later, the app can derive container path automatically from a configured mapping.

---

## 13. Database model

Use PostgreSQL.

### 13.1 projects

Stores registered local repositories.

Fields:

```text
id UUID primary key
name text not null
host_path text not null
container_path text not null
repo_url text nullable
default_branch text nullable
default_model text nullable
description text nullable
created_at timestamptz not null
updated_at timestamptz not null
```

### 13.2 chats

Stores conversations per project.

```text
id UUID primary key
project_id UUID references projects(id)
title text not null
created_at timestamptz not null
updated_at timestamptz not null
archived_at timestamptz nullable
```

### 13.3 messages

Stores chat messages.

```text
id UUID primary key
chat_id UUID references chats(id)
role text not null
content text not null
metadata_json jsonb nullable
created_at timestamptz not null
```

Allowed roles:

```text
user
assistant
system
execution_event
error
```

### 13.4 executions

Stores SWE-AF execution records.

```text
id UUID primary key
chat_id UUID references chats(id)
project_id UUID references projects(id)
swe_execution_id text nullable
mode text not null
goal text not null
status text not null
model text not null
config_json jsonb not null
started_at timestamptz nullable
finished_at timestamptz nullable
final_summary text nullable
error_message text nullable
created_at timestamptz not null
updated_at timestamptz not null
```

Allowed modes:

```text
plan
safe_run
fast_run
review_only
```

Allowed statuses:

```text
created
submitted
queued
running
completed
failed
cancelled
unknown
```

### 13.5 execution_events

Stores execution timeline.

```text
id UUID primary key
execution_id UUID references executions(id)
event_type text not null
content text not null
metadata_json jsonb nullable
created_at timestamptz not null
```

### 13.6 execution_artifacts

Stores result artifacts.

```text
id UUID primary key
execution_id UUID references executions(id)
artifact_type text not null
name text not null
path text nullable
content text nullable
metadata_json jsonb nullable
created_at timestamptz not null
```

Artifact types:

```text
plan
architecture
issue_dag
log
final_report
diff
raw_response
error
```

### 13.7 git_operations

Stores Git command history.

```text
id UUID primary key
project_id UUID references projects(id)
execution_id UUID references executions(id) nullable
operation_type text not null
command text not null
status text not null
commit_hash text nullable
branch text nullable
remote text nullable
output text nullable
error_message text nullable
created_at timestamptz not null
```

Operation types:

```text
status
diff
commit
pull_rebase
push
pr_create
```

### 13.8 pull_requests

Stores PR metadata.

```text
id UUID primary key
project_id UUID references projects(id)
execution_id UUID references executions(id) nullable
git_operation_id UUID references git_operations(id) nullable
provider text not null
pr_url text not null
title text not null
body text nullable
base_branch text nullable
head_branch text nullable
status text nullable
created_at timestamptz not null
```

### 13.9 settings

Stores local settings.

```text
id UUID primary key
key text unique not null
value text not null
created_at timestamptz not null
updated_at timestamptz not null
```

---

## 14. Backend API

### 14.1 Health

```text
GET /health
```

Returns backend health and optionally checks:

- database connection;
- SWE-AF availability;
- `gh` availability.

### 14.2 Projects

```text
GET    /projects
POST   /projects
GET    /projects/{project_id}
PATCH  /projects/{project_id}
DELETE /projects/{project_id}
```

Create project request:

```json
{
  "name": "WorkFlow Global",
  "host_path": "C:\\Users\\Vitinho\\Desktop\\Projetos\\WorkFlow-Global",
  "container_path": "/host-projects/WorkFlow-Global",
  "repo_url": "https://github.com/user/repo",
  "default_branch": "main",
  "default_model": "omniroute/cx/gpt-5.4",
  "description": "Optional"
}
```

### 14.3 Chats

```text
GET    /projects/{project_id}/chats
POST   /projects/{project_id}/chats
GET    /chats/{chat_id}
PATCH  /chats/{chat_id}
```

### 14.4 Messages

```text
GET  /chats/{chat_id}/messages
POST /chats/{chat_id}/messages
```

Posting a user message may optionally create an execution.

### 14.5 Executions

```text
POST /executions
GET  /executions/{execution_id}
GET  /executions/{execution_id}/events
GET  /executions/{execution_id}/artifacts
POST /executions/{execution_id}/refresh
POST /executions/{execution_id}/rerun
```

Create execution request:

```json
{
  "chat_id": "uuid",
  "project_id": "uuid",
  "mode": "safe_run",
  "goal": "Improve the README with setup instructions.",
  "model": "omniroute/cx/gpt-5.4"
}
```

### 14.6 Git

```text
GET  /projects/{project_id}/git/status
GET  /projects/{project_id}/git/diff
POST /projects/{project_id}/git/commit
POST /projects/{project_id}/git/pull-rebase
POST /projects/{project_id}/git/push
POST /projects/{project_id}/git/pr
```

---

## 15. Git operations

Git commands must be implemented through a strict allowlist.

### 15.1 Status

Command:

```bash
git status --short --branch
```

### 15.2 Diff

Commands:

```bash
git diff
git diff --cached
git ls-files --others --exclude-standard
```

### 15.3 Commit

Commit flow:

1. get status;
2. show changed/untracked files to user;
3. user selects files;
4. user provides or confirms commit message;
5. backend validates selected files;
6. backend runs `git add -- <files>`;
7. backend runs `git commit -m "<message>"`;
8. backend stores commit hash.

Commit endpoint request:

```json
{
  "execution_id": "uuid-or-null",
  "files": ["README.md", "docs/SETUP.md"],
  "message": "docs: update setup instructions"
}
```

### 15.4 Pull rebase

Command:

```bash
git pull --rebase
```

Rules:

- require user confirmation;
- check current branch;
- check upstream;
- warn if working tree is dirty;
- save output.

### 15.5 Push

Command examples:

```bash
git push
git push -u origin <branch>
```

Rules:

- require user confirmation;
- check remote;
- check branch;
- if no upstream, use explicit `push -u`;
- never use `--force`.

### 15.6 Pull Request

Use GitHub CLI.

Validation:

```bash
gh auth status
```

Command:

```bash
gh pr create --title "<title>" --body "<body>" --base "<base>" --head "<head>"
```

Rules:

- require user confirmation;
- validate branch;
- validate remote;
- capture PR URL;
- save PR metadata.

### 15.7 Forbidden operations

The backend must not expose endpoints for:

```bash
git reset --hard
git clean -fd
git push --force
git checkout -- .
git restore .
git rebase -i
```

---

## 16. Frontend requirements

### 16.1 Layout

Use a simple three-column layout:

```text
Projects/Chats | Chat | Execution/Git
```

### 16.2 Project panel

Must show:

- registered projects;
- active project;
- project path;
- chats for selected project;
- create project button;
- create chat button.

### 16.3 Chat panel

Must show:

- message list;
- input box;
- mode selector;
- model indicator;
- run button.

Modes:

```text
Plan
Safe Run
Fast Run
Review Only
```

### 16.4 Execution panel

Must show:

- execution status;
- SWE-AF execution id;
- mode;
- model;
- latest events;
- raw result;
- error message if any.

### 16.5 Git panel

Must show:

- current branch;
- changed files;
- untracked files;
- staged files;
- diff;
- commit form;
- pull rebase button;
- push button;
- PR form/button.

Write operations require confirmation modal.

---

## 17. Configuration

### 17.1 Backend `.env`

```env
APP_ENV=local
APP_HOST=127.0.0.1
APP_PORT=9000

DATABASE_URL=postgresql+psycopg://forgedesk:forgedesk@localhost:5432/forgedesk

SWE_AF_BASE_URL=http://localhost:8080
SWE_PLANNER_HEALTH_URL=http://localhost:8003/health
SWE_FAST_HEALTH_URL=http://localhost:8004/health

DEFAULT_RUNTIME=open_code
DEFAULT_MODEL=omniroute/cx/gpt-5.4

ALLOWED_PROJECTS_ROOT=C:\Users\Vitinho\Desktop\Projetos
```

### 17.2 Frontend `.env.local`

```env
NEXT_PUBLIC_API_BASE_URL=http://localhost:9000
```

### 17.3 PostgreSQL

A local Docker Compose can provide PostgreSQL:

```yaml
services:
  postgres:
    image: postgres:16
    environment:
      POSTGRES_USER: forgedesk
      POSTGRES_PASSWORD: forgedesk
      POSTGRES_DB: forgedesk
    ports:
      - "5432:5432"
    volumes:
      - forgedesk_pg_data:/var/lib/postgresql/data

volumes:
  forgedesk_pg_data:
```

---

## 18. Error handling

Errors must be classified.

Categories:

```text
configuration_error
database_error
swe_af_error
agentfield_error
omniroute_error
opencode_error
model_error
docker_error
git_error
github_cli_error
repository_error
path_error
timeout
unknown
```

The UI should display:

- short summary;
- technical details;
- suggested next action.

Example:

```text
Error type: swe_af_error
Summary: SWE-AF execution failed.
Detail: execution_id returned failed status.
Next action: inspect raw logs and retry with Plan mode.
```

---

## 19. Security and safety

Even though the app is local-only, it must be careful.

Rules:

- bind backend to `127.0.0.1`;
- bind frontend to localhost;
- do not expose app publicly;
- do not store OmniRoute API key in frontend;
- do not display full secrets;
- do not execute arbitrary shell commands;
- validate project paths;
- restrict operations to registered projects;
- require confirmation for write Git operations;
- never execute forbidden Git commands;
- log Git operations.

---

## 20. Implementation guidance for SWE-AF

When implementing this project, prefer delivering a working vertical slice first.

A working vertical slice means:

1. PostgreSQL running;
2. FastAPI backend running;
3. Next.js frontend running;
4. project can be registered;
5. chat can be created;
6. message can be sent;
7. backend creates SWE-AF execution;
8. execution id is saved;
9. status can be refreshed;
10. Git status can be shown.

After that, implement:

- diff;
- commit;
- pull rebase;
- push;
- PR.

Do not over-polish the UI before the backend flow works.

Do not modify SWE-AF core unless absolutely necessary.

ForgeDesk should consume SWE-AF through HTTP first.

---

## 21. Acceptance criteria

ForgeDesk is acceptable when:

- it runs locally;
- it uses Next.js;
- it uses FastAPI;
- it uses PostgreSQL;
- it can register a local project;
- it can create chats;
- it persists messages;
- it can send a task to SWE-AF;
- it saves `swe_execution_id`;
- it can refresh execution status;
- it can show raw execution result or error;
- it can run Git status;
- it can show Git diff;
- it can create a commit with confirmation;
- it can run pull --rebase with confirmation;
- it can push with confirmation;
- it can open a PR using GitHub CLI with confirmation;
- it records Git operations;
- it does not execute push/PR automatically;
- it does not expose services beyond localhost by default;
- it remains usable after restart.

---

## 22. Suggested first test scenario

Create or use a small local test repository.

Register it in ForgeDesk:

```text
name: Test Project
host_path: C:\Users\Vitinho\Desktop\Projetos\test-project
container_path: /host-projects/test-project
default_model: omniroute/cx/gpt-5.4
```

Create a chat.

Send:

```text
Adicione uma função multiply(a, b), crie teste básico e atualize o README.
```

Expected result:

- execution is created;
- status can be refreshed;
- SWE-AF runs or returns a clear error;
- Git status shows changed files if execution modified the repo;
- diff can be viewed;
- commit can be created manually.

---

## 23. Final product definition

ForgeDesk is:

```text
A local, single-user agentic development console built with Next.js, FastAPI and PostgreSQL, using SWE-AF as execution engine, OpenCode through OmniRoute as model runtime, and controlled Git/GitHub CLI operations for local development workflows.
```
