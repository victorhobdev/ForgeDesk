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


def test_api_router_exposes_project_and_task_core_routes_only() -> None:
    paths = {route.path for route in api_router.routes}

    assert "/health" in paths
    assert "/diagnostics" in paths
    assert "/registry/providers" in paths
    assert "/registry/agent-roles" in paths
    assert "/projects" in paths
    assert "/projects/{project_id}" in paths
    assert "/projects/{project_id}/tasks" in paths
    assert "/tasks/{task_id}" in paths
    assert "/tasks/{task_id}/autonomous-agent/invocations" in paths
    assert "/tasks/{task_id}/context" in paths
    assert "/tasks/{task_id}/guided-delivery-flow" in paths
    assert "/tasks/{task_id}/qualify" in paths
    assert "/tasks/{task_id}/briefing" in paths
    assert "/tasks/{task_id}/briefing/validate" in paths
    assert "/tasks/{task_id}/blocks" in paths
    assert "/tasks/{task_id}/decomposition/validate" in paths
    assert "/tasks/{task_id}/execution-plan" in paths
    assert "/tasks/{task_id}/execution-strategy/validate" in paths
    assert "/tasks/{task_id}/gate-decisions" in paths
    assert "/patch-applications/{application_id}/git-deliveries" in paths
    assert "/git-deliveries/{delivery_id}" in paths
    assert "/git-deliveries/{delivery_id}/remote-pr-readiness" in paths
    assert "/git-deliveries/{delivery_id}/remote-prs/prepare" in paths
    assert "/git-deliveries/{delivery_id}/remote-prs/validate-remote" in paths
    assert "/remote-prs/{remote_pr_id}/push" in paths
    assert "/remote-prs/{remote_pr_id}/create-pr" in paths
    assert "/remote-prs/{remote_pr_id}/refresh-status" in paths
    assert not any("/chats" in path or "/messages" in path or "/ask" in path for path in paths)
    assert not any(path.startswith("/git/") for path in paths)
    assert not any("/agents/" in path or "/execute" in path for path in paths)
