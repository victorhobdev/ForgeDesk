# ForgeDesk

ForgeDesk is a local-first monorepo with a FastAPI backend and a Next.js frontend.

## Applications

- `backend/`: FastAPI application package exposed as `from app.main import app`
- `frontend/`: Next.js application package with the app entrypoint in `src/app`

## Local Setup

1. Copy `.env.example` values into local env files as needed.
2. Install the backend package with `python -m pip install -e backend`.
3. Install frontend dependencies with `npm --prefix frontend install`.
4. Optionally use `docker-compose.yml` to start PostgreSQL for local development.

This scaffold intentionally provides only the package layout, entrypoints, and local-first configuration required for downstream implementation work.
