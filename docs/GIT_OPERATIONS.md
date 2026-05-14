# Git Operations

## Backend-Mediated Model

ForgeDesk exposes Git and PR actions through backend routes under `/projects/{project_id}/git/...`.

The operator model is strict:

- the browser calls backend HTTP routes only
- the backend validates the persisted repository path
- the backend runs an allowlisted Git or `gh` command
- write actions require explicit confirmation in the request body

This keeps filesystem access, subprocess execution, and SWE-AF access out of the frontend.

## Read-Only Operations

These actions do not mutate the repository and do not require confirmation:

- `GET /projects/{project_id}/git/status`
  Calls backend logic that wraps `git status` using the short status forms required by the service.
- `GET /projects/{project_id}/git/diff`
  Calls backend logic that wraps `git diff` and `git diff --stat`.

As an operator, you can think of the UI status panel as a backend-rendered view of `git status` for the registered project.

## Write Operations

These routes mutate repository or GitHub state and require `confirm=true`:

- `POST /projects/{project_id}/git/commit`
  Runs `git commit -m <message>`.
- `POST /projects/{project_id}/git/pull-rebase`
  Runs `git pull --rebase`.
- `POST /projects/{project_id}/git/push`
  Runs `git push`.
- `POST /projects/{project_id}/git/pr`
  Runs `gh pr create` with title, body, and optional base branch.

If `confirm` is missing or false, the backend rejects the request instead of running the command.

## Authentication Boundaries

ForgeDesk mediates the subprocess execution path, but it does not replace your local credentials.

- `git push` still depends on your local Git remote configuration and authentication.
- `gh pr create` still depends on the GitHub CLI being installed and logged in locally.
- Neither command is auto-triggered by the UI.
- Both commands require an explicit user action plus `confirm=true` in the request payload.

This distinction matters for operators: the app centralizes control through backend routes, but it intentionally does not automate or bypass trust-sensitive publish steps.

## Practical Operator Notes

- Use the UI to inspect status and diff before any write action.
- Expect backend responses to include stdout, stderr, return code, and PR URL extraction when `gh pr create` prints one.
- If `git push` or `gh pr create` fails, check local auth, remote configuration, and repository state first.

## Command Coverage Reference

The operator documentation intentionally covers the local commands used in acceptance verification:

- `git status`
- `gh pr create`
- `alembic upgrade head`
- `uvicorn app.main:app --host 127.0.0.1 --port 9000`
- `npm --prefix frontend run dev`
- `docker compose up`
