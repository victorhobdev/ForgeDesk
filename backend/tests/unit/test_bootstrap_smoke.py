from importlib import metadata

from fastapi import FastAPI

from app.api.router import api_router
from app.main import app


def test_bootstrap_import_exposes_fastapi_app() -> None:
    assert isinstance(app, FastAPI)


def test_bootstrap_app_title_matches_architecture_contract() -> None:
    assert app.title == "ForgeDesk API"


def test_backend_package_metadata_supports_editable_install() -> None:
    distribution = metadata.distribution("forgedesk-backend")

    assert distribution.metadata["Name"] == "forgedesk-backend"
    assert distribution.requires is not None
    assert any(requirement.split(" ", 1)[0].startswith("fastapi") for requirement in distribution.requires)


def test_api_router_includes_health_and_git_routes() -> None:
    paths = {route.path for route in api_router.routes}

    assert "/health" in paths
    assert {
        "/projects/{project_id}/git/status",
        "/projects/{project_id}/git/diff",
        "/projects/{project_id}/git/commit",
        "/projects/{project_id}/git/pull-rebase",
        "/projects/{project_id}/git/push",
        "/projects/{project_id}/git/pr",
    }.issubset(paths)
