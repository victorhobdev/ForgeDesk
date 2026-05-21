from __future__ import annotations

import base64
import hashlib
import json
import subprocess
from datetime import datetime, timedelta, timezone
from pathlib import Path
from uuid import UUID, uuid4

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select

from app.api.deps import get_session
from app.api.routes import execution_attempts as execution_attempt_routes
from app.api.routes import git_delivery as git_delivery_routes
from app.api.routes import local_checks as local_check_routes
from app.api.routes import patch_applications as patch_application_routes
from app.api.routes import patch_proposals as patch_proposal_routes
from app.api.routes import patch_reviews as patch_review_routes
from app.core.config import get_settings
from app.main import app
from app.models.change_control import GitDelivery, GitDeliveryRollback, LocalCheckRun, PatchApplication, PatchReview, RemotePullRequest
from app.models.execution_runtime import ExecutionArtifact, ExecutionAttempt
from app.services.artifact_storage_service import ArtifactStorageService
from app.services.git_delivery_service import CONTROLLED_PUSH_TIMEOUT_SECONDS, REMOTE_PR_VALIDATION_MAX_AGE_SECONDS, ControlledPushProcessResult
from app.services.remote_pr_provider_service import (
    GitHubRemotePrProvider,
    RemoteProviderBranchInspectionResult,
    RemoteProviderPrCreationResult,
    RemoteProviderPrMergeResult,
    RemoteProviderPrStatusResult,
    RemoteProviderValidationResult,
)
from app.services.sandbox_workspace_service import SandboxWorkspaceService


@pytest_asyncio.fixture
async def api_client(memory_db_session, monkeypatch: pytest.MonkeyPatch, tmp_path: Path):
    async def override_get_session():
        yield memory_db_session

    monkeypatch.setenv("DATABASE_URL", "postgresql+asyncpg://test:test@localhost/test_db")
    get_settings.cache_clear()
    app.dependency_overrides[get_session] = override_get_session
    monkeypatch.setattr(
        execution_attempt_routes.execution_runtime_service,
        "sandbox_workspace_service",
        SandboxWorkspaceService(base_root=tmp_path / "sandboxes"),
    )
    monkeypatch.setattr(
        patch_proposal_routes.patch_proposal_service,
        "artifact_storage_service",
        ArtifactStorageService(root_path=tmp_path / "artifacts"),
    )
    monkeypatch.setattr(
        patch_application_routes.patch_application_service,
        "artifact_storage_service",
        ArtifactStorageService(root_path=tmp_path / "artifacts"),
    )
    monkeypatch.setattr(
        patch_review_routes.patch_review_service,
        "artifact_storage_service",
        ArtifactStorageService(root_path=tmp_path / "artifacts"),
    )
    monkeypatch.setattr(
        local_check_routes.local_check_service,
        "artifact_storage_service",
        ArtifactStorageService(root_path=tmp_path / "artifacts"),
    )
    monkeypatch.setattr(
        git_delivery_routes.git_delivery_service,
        "artifact_storage_service",
        ArtifactStorageService(root_path=tmp_path / "artifacts"),
    )

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as client:
        yield client

    app.dependency_overrides.clear()
    get_settings.cache_clear()


async def _create_project(api_client: AsyncClient, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> dict:
    repo_path = tmp_path / f"repo-{uuid4().hex}"
    repo_path.mkdir(parents=True)
    subprocess.run(["git", "init"], cwd=repo_path, check=True, capture_output=True, text=True)
    monkeypatch.setenv("ALLOWED_PROJECTS_ROOT", str(tmp_path))

    response = await api_client.post(
        "/projects",
        json={
            "name": "Runtime Alpha Project",
            "host_path": str(repo_path),
            "container_path": "/workspace/runtime-alpha",
        },
    )

    assert response.status_code == 201, response.text
    return response.json()


async def _create_execution_ready_task(
    api_client: AsyncClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> dict:
    project = await _create_project(api_client, tmp_path, monkeypatch)
    Path(project["host_path"], "README.md").write_bytes(b"old\n")
    subprocess.run(["git", "add", "README.md"], cwd=project["host_path"], check=True, capture_output=True, text=True)
    subprocess.run(
        [
            "git",
            "-c",
            "user.name=ForgeDesk Tests",
            "-c",
            "user.email=tests@example.invalid",
            "commit",
            "-m",
            "Initial README",
        ],
        cwd=project["host_path"],
        check=True,
        capture_output=True,
        text=True,
    )
    task_response = await api_client.post(
        f"/projects/{project['id']}/tasks",
        json={
            "title": "Audit runtime alpha",
            "original_request": "Criar diagnostico seguro para uma task.",
        },
    )
    assert task_response.status_code == 201
    task = task_response.json()

    briefing_response = await api_client.post(
        f"/tasks/{task['id']}/briefing",
        json={
            "objective": "Produzir diagnostico auditavel.",
            "included_scope": "Gerar relatorio sem alterar arquivos reais.",
            "excluded_scope": "Sem Git, shell, rede ou patch.",
            "affected_users": "Operador local.",
            "expected_flow": "Operador solicita runtime alpha e revisa artifact.",
            "rules_and_exceptions": "Runtime alpha deve ser read-only.",
            "integrations": "Nenhuma.",
            "acceptance_criteria": "Attempt, result, logs e artifact ficam registrados.",
            "open_questions": "sem pendências",
            "assumptions": "Contexto atual esta completo.",
            "risks": "Baixo risco.",
            "status": "ready",
        },
    )
    assert briefing_response.status_code == 201
    assert (await api_client.post(f"/tasks/{task['id']}/briefing/validate")).status_code == 200

    block_response = await api_client.post(
        f"/tasks/{task['id']}/blocks",
        json={
            "title": "Preparar diagnostico",
            "description": "Validar fluxo Runtime Alpha sem tocar no projeto real.",
            "area": "runtime",
            "order_index": 1,
            "acceptance_criteria": "Auditoria persistida.",
            "status": "planned",
        },
    )
    assert block_response.status_code == 201
    assert (await api_client.post(f"/tasks/{task['id']}/decomposition/validate")).status_code == 200

    plan_response = await api_client.post(
        f"/tasks/{task['id']}/execution-plan",
        json={
            "strategy_summary": "Executar apenas Runtime Alpha read-only.",
            "required_agent_roles": "diagnostic_agent",
            "block_order": "1. Preparar diagnostico.",
            "risk_notes": "Sem escrita no projeto real.",
            "human_approval_required": False,
            "status": "ready",
        },
    )
    assert plan_response.status_code == 201
    assert (await api_client.post(f"/tasks/{task['id']}/risk/validate")).status_code == 200
    assert (await api_client.post(f"/tasks/{task['id']}/execution-strategy/validate")).status_code == 200
    return task


async def _create_execution_request(api_client: AsyncClient, task_id: str, action_class: str = "read_only") -> dict:
    response = await api_client.post(
        f"/tasks/{task_id}/execution-requests",
        json={"requested_action_class": action_class},
    )
    assert response.status_code == 201, response.text
    return response.json()


async def _create_basic_patch_proposal(
    api_client: AsyncClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> tuple[dict, dict, dict]:
    task = await _create_execution_ready_task(api_client, tmp_path, monkeypatch)
    project = (await api_client.get(f"/projects/{task['project_id']}")).json()
    intent = await _create_execution_request(api_client, task["id"])
    attempt = (await api_client.post(f"/execution-requests/{intent['request']['id']}/attempts")).json()["attempt"]
    diff = """--- a/README.md
+++ b/README.md
@@ -1 +1 @@
-old
+new
"""
    proposal = (
        await api_client.post(
            f"/execution-attempts/{attempt['id']}/patch-proposals",
            json={
                "title": "Update README wording",
                "unified_diff": diff,
                "allowed_paths": ["README.md"],
            },
        )
    ).json()
    return task, project, proposal


async def _create_basic_patch_application(
    api_client: AsyncClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> tuple[dict, dict, dict, dict]:
    task, project, proposal = await _create_basic_patch_proposal(api_client, tmp_path, monkeypatch)
    review = await api_client.post(f"/patch-proposals/{proposal['id']}/reviews", json={"reviewer_role": "reviewer_agent"})
    application = await api_client.post(
        f"/patch-proposals/{proposal['id']}/applications",
        json={"approved_for_application": True, "approved_by": "test-operator"},
    )

    assert review.status_code == 201, review.text
    assert application.status_code == 201, application.text
    return task, project, proposal, application.json()


async def _create_basic_git_delivery(
    api_client: AsyncClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> tuple[dict, dict, dict, dict, dict]:
    task, project, proposal, application = await _create_basic_patch_application(api_client, tmp_path, monkeypatch)
    delivery_response = await api_client.post(
        f"/patch-applications/{application['id']}/git-deliveries",
        json={
            "approved_for_git": True,
            "branch_name": f"forgedesk/test-{uuid4().hex[:8]}",
            "commit_message": "Apply ForgeDesk patch proposal",
        },
    )
    assert delivery_response.status_code == 201, delivery_response.text
    return task, project, proposal, application, delivery_response.json()


def _configure_remote(project: dict, url: str = "https://github.com/example/forgedesk.git") -> None:
    subprocess.run(
        ["git", "remote", "add", "origin", url],
        cwd=project["host_path"],
        check=True,
        capture_output=True,
        text=True,
    )


def _remote_validation_result(
    *,
    status: str = "validated",
    blockers: list[str] | None = None,
    warnings: list[str] | None = None,
    credential_validated: bool = True,
    permission_validated: bool = True,
    permission_status: str = "sufficient",
    target_validated: bool = True,
    source_checked: bool = True,
    source_exists: bool | None = False,
    failure_stage: str | None = None,
    failure_reason: str | None = None,
    calls_remote: bool = True,
) -> RemoteProviderValidationResult:
    return RemoteProviderValidationResult(
        provider="github",
        provider_supported=True,
        repository="example/forgedesk",
        remote_repository_validated=credential_validated,
        credential_validated_remotely=credential_validated,
        remote_permission_validated=permission_validated,
        remote_permission_status=permission_status,
        target_branch_validated_remotely=target_validated,
        source_branch_conflict_checked=source_checked,
        source_branch_exists=source_exists,
        validation_status=status,
        blockers=blockers or [],
        warnings=warnings or [],
        failure_stage=failure_stage,
        failure_reason=failure_reason,
        checks={"fake_provider": True},
        checked_at=datetime.now(timezone.utc),
        calls_remote=calls_remote,
        mutates_remote=False,
    )


class FakeRemotePrProvider:
    def __init__(
        self,
        result: RemoteProviderValidationResult,
        creation_result: RemoteProviderPrCreationResult | None = None,
        status_result: RemoteProviderPrStatusResult | None = None,
        branch_result: RemoteProviderBranchInspectionResult | None = None,
    ) -> None:
        self.result = result
        self.creation_result = creation_result
        self.status_result = status_result
        self.branch_result = branch_result
        self.merge_result: RemoteProviderPrMergeResult | None = None
        self.calls: list[dict] = []
        self.creation_calls: list[dict] = []
        self.status_calls: list[dict] = []
        self.branch_calls: list[dict] = []
        self.merge_calls: list[dict] = []

    async def validate_read_only(
        self,
        *,
        remote_url_sanitized: str | None,
        target_branch: str | None,
        source_branch: str,
        credential_value: str,
    ) -> RemoteProviderValidationResult:
        self.calls.append(
            {
                "remote_url_sanitized": remote_url_sanitized,
                "target_branch": target_branch,
                "source_branch": source_branch,
                "credential_value": credential_value,
            }
        )
        return self.result

    async def create_pull_request(
        self,
        *,
        remote_url_sanitized: str | None,
        source_branch: str,
        target_branch: str,
        expected_remote_commit_sha: str,
        title: str,
        body: str,
        credential_value: str,
    ) -> RemoteProviderPrCreationResult:
        self.creation_calls.append(
            {
                "remote_url_sanitized": remote_url_sanitized,
                "source_branch": source_branch,
                "target_branch": target_branch,
                "expected_remote_commit_sha": expected_remote_commit_sha,
                "title": title,
                "body": body,
                "credential_value": credential_value,
            }
        )
        return self.creation_result or _remote_pr_creation_result()

    async def refresh_pull_request_status(
        self,
        *,
        remote_url_sanitized: str | None,
        pr_number: int,
        remote_pr_id: str | None,
        expected_remote_commit_sha: str,
        credential_value: str,
    ) -> RemoteProviderPrStatusResult:
        self.status_calls.append(
            {
                "remote_url_sanitized": remote_url_sanitized,
                "pr_number": pr_number,
                "remote_pr_id": remote_pr_id,
                "expected_remote_commit_sha": expected_remote_commit_sha,
                "credential_value": credential_value,
            }
        )
        return self.status_result or _remote_pr_status_result(
            pr_number=pr_number,
            remote_pr_id=remote_pr_id,
            head_sha=expected_remote_commit_sha,
        )

    async def inspect_remote_branch(
        self,
        *,
        remote_url_sanitized: str | None,
        remote_branch: str,
        expected_remote_commit_sha: str,
        credential_value: str,
    ) -> RemoteProviderBranchInspectionResult:
        self.branch_calls.append(
            {
                "remote_url_sanitized": remote_url_sanitized,
                "remote_branch": remote_branch,
                "expected_remote_commit_sha": expected_remote_commit_sha,
                "credential_value": credential_value,
            }
        )
        return self.branch_result or _remote_branch_inspection_result(
            remote_branch=remote_branch,
            remote_commit_sha=expected_remote_commit_sha,
        )

    async def merge_pull_request(
        self,
        *,
        remote_url_sanitized: str | None,
        pr_number: int,
        remote_pr_id: str | None,
        expected_head_sha: str,
        merge_method: str,
        credential_value: str,
    ) -> RemoteProviderPrMergeResult:
        self.merge_calls.append(
            {
                "remote_url_sanitized": remote_url_sanitized,
                "pr_number": pr_number,
                "remote_pr_id": remote_pr_id,
                "expected_head_sha": expected_head_sha,
                "merge_method": merge_method,
                "credential_value": credential_value,
            }
        )
        return self.merge_result or _remote_pr_merge_result(pr_number=pr_number, remote_pr_id=remote_pr_id, merge_method=merge_method)


async def _create_validated_remote_pr(
    api_client: AsyncClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    *,
    validation_result: RemoteProviderValidationResult | None = None,
    token: str = "super-secret-token-not-returned",
) -> tuple[dict, dict, dict, dict, dict, dict]:
    monkeypatch.setenv("GITHUB_TOKEN", token)
    monkeypatch.delenv("GH_TOKEN", raising=False)
    task, project, proposal, application, delivery = await _create_basic_git_delivery(api_client, tmp_path, monkeypatch)
    _configure_remote(project)
    check_response = await api_client.post(
        f"/git-deliveries/{delivery['id']}/local-checks",
        json={"check_name": "git_delivery_scope_intact"},
    )
    assert check_response.status_code == 201, check_response.text
    fake_provider = FakeRemotePrProvider(validation_result or _remote_validation_result())
    monkeypatch.setattr(git_delivery_routes.git_delivery_service, "remote_provider", fake_provider)
    remote_pr_response = await api_client.post(
        f"/git-deliveries/{delivery['id']}/remote-prs/validate-remote",
        json={"remote_name": "origin", "target_branch": "main"},
    )
    assert remote_pr_response.status_code == 201, remote_pr_response.text
    return task, project, proposal, application, delivery, remote_pr_response.json()


def _push_payload(remote_pr: dict, delivery: dict, **overrides) -> dict:
    payload = {
        "confirm_remote_mutation": True,
        "remote_pr_id": remote_pr["id"],
        "git_delivery_id": delivery["id"],
        "expected_commit_sha": delivery["commit_sha"],
        "expected_source_branch": delivery["branch_name"],
        "expected_target_branch": remote_pr["target_branch"],
        "expected_remote_name": remote_pr["remote_name"],
        "confirmation_phrase": f"push remote-pr {remote_pr['id']} commit {delivery['commit_sha']}",
    }
    payload.update(overrides)
    return payload


def _remote_pr_creation_result(
    *,
    status: str = "created",
    pr_created: bool = True,
    pr_url: str | None = "https://github.com/example/forgedesk/pull/42",
    pr_number: int | None = 42,
    remote_pr_id: str | None = "987654321",
    pr_state: str | None = "open",
    created_by_forgedesk: bool = True,
    blockers: list[str] | None = None,
    warnings: list[str] | None = None,
    failure_stage: str | None = None,
    failure_reason: str | None = None,
    calls_remote: bool = True,
    mutates_remote: bool = True,
    remote_mutation_attempted: bool = True,
) -> RemoteProviderPrCreationResult:
    return RemoteProviderPrCreationResult(
        provider="github",
        provider_supported=True,
        repository="example/forgedesk",
        creation_status=status,
        pr_created=pr_created,
        pr_url=pr_url,
        pr_number=pr_number,
        remote_pr_id=remote_pr_id,
        pr_state=pr_state,
        created_by_forgedesk=created_by_forgedesk,
        blockers=blockers or [],
        warnings=warnings or [],
        failure_stage=failure_stage,
        failure_reason=failure_reason,
        checks={"fake_pr_provider": True, "uses_cli": False, "uses_shell": False},
        checked_at=datetime.now(timezone.utc),
        calls_remote=calls_remote,
        mutates_remote=mutates_remote,
        remote_mutation_attempted=remote_mutation_attempted,
    )


def _remote_pr_status_result(
    *,
    status: str = "refreshed",
    pr_url: str | None = "https://github.com/example/forgedesk/pull/42",
    pr_number: int | None = 42,
    remote_pr_id: str | None = "987654321",
    pr_remote_state: str | None = "open",
    pr_merged: bool = False,
    pr_review_status: str | None = "approved",
    pr_checks_status: str | None = "success",
    blockers: list[str] | None = None,
    failure_stage: str | None = None,
    failure_reason: str | None = None,
    calls_remote: bool = True,
    mergeable: bool | None = True,
    draft: bool = False,
    head_ref: str = "forgedesk/test",
    base_ref: str = "main",
    head_sha: str = "a" * 40,
) -> RemoteProviderPrStatusResult:
    return RemoteProviderPrStatusResult(
        provider="github",
        provider_supported=True,
        repository="example/forgedesk",
        refresh_status=status,
        pr_url=pr_url,
        pr_number=pr_number,
        remote_pr_id=remote_pr_id,
        pr_remote_state=pr_remote_state,
        pr_merged=pr_merged,
        pr_review_status=pr_review_status,
        pr_checks_status=pr_checks_status,
        blockers=blockers or [],
        warnings=[],
        failure_stage=failure_stage,
        failure_reason=failure_reason,
        checks={
            "fake_status_provider": True,
            "uses_cli": False,
            "uses_shell": False,
            "head_sha": head_sha,
            "mergeable": mergeable,
            "draft": draft,
            "head_ref": head_ref,
            "base_ref": base_ref,
        },
        checked_at=datetime.now(timezone.utc),
        calls_remote=calls_remote,
        mutates_remote=False,
    )


def _remote_pr_merge_result(
    *,
    status: str = "merged",
    pr_number: int | None = 42,
    remote_pr_id: str | None = "987654321",
    merge_method: str | None = "squash",
    merge_commit_sha: str | None = "b" * 40,
    blockers: list[str] | None = None,
    failure_stage: str | None = None,
    failure_reason: str | None = None,
    calls_remote: bool = True,
    mutates_remote: bool = True,
    remote_mutation_attempted: bool = True,
) -> RemoteProviderPrMergeResult:
    return RemoteProviderPrMergeResult(
        provider="github",
        provider_supported=True,
        repository="example/forgedesk",
        merge_status=status,
        pr_url="https://github.com/example/forgedesk/pull/42",
        pr_number=pr_number,
        remote_pr_id=remote_pr_id,
        merge_method=merge_method,
        merge_commit_sha=merge_commit_sha,
        blockers=blockers or [],
        warnings=[],
        failure_stage=failure_stage,
        failure_reason=failure_reason,
        checks={"fake_merge_provider": True, "uses_cli": False, "uses_shell": False, "deploys": False},
        checked_at=datetime.now(timezone.utc),
        calls_remote=calls_remote,
        mutates_remote=mutates_remote,
        remote_mutation_attempted=remote_mutation_attempted,
    )


def _remote_branch_inspection_result(
    *,
    status: str = "remote_branch_residual",
    remote_branch: str | None = "forgedesk/test",
    remote_branch_exists: bool | None = True,
    remote_commit_sha: str | None = "a" * 40,
    blockers: list[str] | None = None,
    failure_stage: str | None = None,
    failure_reason: str | None = None,
    calls_remote: bool = True,
) -> RemoteProviderBranchInspectionResult:
    return RemoteProviderBranchInspectionResult(
        provider="github",
        provider_supported=True,
        repository="example/forgedesk",
        reconciliation_status=status,
        remote_branch=remote_branch,
        remote_branch_exists=remote_branch_exists,
        remote_commit_sha=remote_commit_sha,
        blockers=blockers or [],
        warnings=[],
        failure_stage=failure_stage,
        failure_reason=failure_reason,
        checks={"fake_branch_provider": True, "uses_cli": False, "uses_shell": False},
        checked_at=datetime.now(timezone.utc),
        calls_remote=calls_remote,
        mutates_remote=False,
    )


async def _create_pushed_remote_pr(
    api_client: AsyncClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    *,
    creation_result: RemoteProviderPrCreationResult | None = None,
    token: str = "super-secret-token-not-returned",
) -> tuple[dict, dict, dict, dict, dict, dict, FakeRemotePrProvider]:
    task, project, proposal, application, delivery, remote_pr = await _create_validated_remote_pr(
        api_client,
        tmp_path,
        monkeypatch,
        token=token,
    )
    fake_provider = FakeRemotePrProvider(_remote_validation_result(), creation_result)
    monkeypatch.setattr(git_delivery_routes.git_delivery_service, "remote_provider", fake_provider)
    monkeypatch.setattr(
        git_delivery_routes.git_delivery_service,
        "_run_push_subprocess",
        lambda repo_root, args: ControlledPushProcessResult(returncode=0, stdout="", stderr=""),
    )
    push_response = await api_client.post(
        f"/remote-prs/{remote_pr['id']}/push",
        json=_push_payload(remote_pr, delivery),
    )
    assert push_response.status_code == 201, push_response.text
    return task, project, proposal, application, delivery, push_response.json(), fake_provider


async def _create_merge_ready_remote_pr(
    api_client: AsyncClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    *,
    token: str = "super-secret-token-not-returned",
    status_result: RemoteProviderPrStatusResult | None = None,
) -> tuple[dict, dict, dict, dict, dict, dict, FakeRemotePrProvider]:
    task, project, proposal, application, delivery, pushed_remote_pr, fake_provider = await _create_pushed_remote_pr(
        api_client,
        tmp_path,
        monkeypatch,
        token=token,
    )
    create_response = await api_client.post(
        f"/remote-prs/{pushed_remote_pr['id']}/create-pr",
        json=_create_pr_payload(pushed_remote_pr, delivery),
    )
    assert create_response.status_code == 201, create_response.text
    created_remote_pr = create_response.json()
    fake_provider.status_result = status_result or _remote_pr_status_result(
        pr_number=created_remote_pr["pr_number"],
        remote_pr_id=created_remote_pr["remote_pr_id"],
        head_sha=created_remote_pr["remote_commit_sha"],
        head_ref=created_remote_pr["source_branch"],
        base_ref=created_remote_pr["target_branch"],
    )
    status_response = await api_client.post(f"/remote-prs/{created_remote_pr['id']}/refresh-status", json={})
    assert status_response.status_code == 201, status_response.text
    return task, project, proposal, application, delivery, status_response.json(), fake_provider


def _create_pr_payload(remote_pr: dict, delivery: dict, **overrides) -> dict:
    payload = {
        "confirm_remote_pr_creation": True,
        "remote_pr_id": remote_pr["id"],
        "git_delivery_id": delivery["id"],
        "expected_remote_branch": remote_pr["remote_branch"],
        "expected_remote_commit_sha": remote_pr["remote_commit_sha"],
        "expected_target_branch": remote_pr["target_branch"],
        "expected_provider": remote_pr["provider"] or "github",
        "title": "ForgeDesk governed delivery",
        "body": "Created by ForgeDesk after controlled push.",
        "confirmation_phrase": f"create remote-pr {remote_pr['id']} commit {remote_pr['remote_commit_sha']}",
    }
    payload.update(overrides)
    return payload


def _merge_payload(remote_pr: dict, **overrides) -> dict:
    payload = {
        "confirm_remote_merge": True,
        "expected_remote_pr_id": remote_pr["id"],
        "expected_pr_number": remote_pr["pr_number"],
        "expected_source_branch": remote_pr["source_branch"],
        "expected_target_branch": remote_pr["target_branch"],
        "expected_head_sha": remote_pr["remote_commit_sha"],
        "expected_merge_method": "squash",
        "confirmation_phrase": (
            f"merge remote-pr {remote_pr['id']} pr {remote_pr['pr_number']} "
            f"commit {remote_pr['remote_commit_sha']} method squash"
        ),
    }
    payload.update(overrides)
    return payload


@pytest.mark.asyncio
async def test_runtime_alpha_attempt_endpoint_persists_audit_trail_without_dangerous_runtime(
    api_client: AsyncClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    task = await _create_execution_ready_task(api_client, tmp_path, monkeypatch)
    before_task_response = await api_client.get(f"/tasks/{task['id']}")
    intent = await _create_execution_request(api_client, task["id"])

    response = await api_client.post(f"/execution-requests/{intent['request']['id']}/attempts")
    after_task_response = await api_client.get(f"/tasks/{task['id']}")

    assert response.status_code == 201
    body = response.json()
    assert body["attempt"]["execution_request_id"] == intent["request"]["id"]
    assert body["attempt"]["status"] == "succeeded"
    assert body["attempt"]["requested_action_class"] == "read_only"
    assert body["attempt"]["approved_context_hash"] == intent["request"]["approved_context_hash"]
    assert body["attempt"]["current_context_hash"] == intent["stale_flags"]["current_context_hash"]
    assert body["result"]["status"] == "succeeded"
    assert body["result"]["metadata"]["writes_working_tree"] is False
    assert [log["sequence"] for log in body["logs"]] == [1, 2, 3, 4, 5, 6, 7]
    assert [artifact["kind"] for artifact in body["artifacts"]] == [
        "context_snapshot",
        "runtime_metadata",
        "diagnostic_report",
    ]
    assert Path(body["artifacts"][0]["path"]).is_file()
    assert Path(body["artifacts"][1]["path"]).is_file()
    assert Path(body["artifacts"][2]["path"]).is_file()
    assert body["preflight"]["allowed"] is True
    assert body["uses_shell"] is False
    assert body["uses_git"] is False
    assert body["uses_agents"] is True
    assert body["uses_queue"] is False
    assert body["writes_working_tree"] is False
    assert body["applies_patch"] is False
    assert after_task_response.json()["status"] == before_task_response.json()["status"]

    get_response = await api_client.get(f"/execution-attempts/{body['attempt']['id']}")
    assert get_response.status_code == 200
    assert get_response.json()["attempt"]["id"] == body["attempt"]["id"]


@pytest.mark.asyncio
async def test_runtime_alpha_attempt_blocks_stale_execution_request(
    api_client: AsyncClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    memory_db_session,
) -> None:
    task = await _create_execution_ready_task(api_client, tmp_path, monkeypatch)
    intent = await _create_execution_request(api_client, task["id"])
    briefing_response = await api_client.get(f"/tasks/{task['id']}/briefing")
    briefing = briefing_response.json()

    update_response = await api_client.put(
        f"/tasks/{task['id']}/briefing",
        json={
            **{key: briefing[key] for key in (
                "objective",
                "included_scope",
                "excluded_scope",
                "affected_users",
                "expected_flow",
                "rules_and_exceptions",
                "integrations",
                "acceptance_criteria",
                "open_questions",
                "assumptions",
                "risks",
                "status",
            )},
            "objective": "Objetivo alterado depois da intencao.",
        },
    )
    response = await api_client.post(f"/execution-requests/{intent['request']['id']}/attempts")
    result = await memory_db_session.execute(
        select(ExecutionAttempt).where(
            ExecutionAttempt.execution_request_id == UUID(intent["request"]["id"])
        )
    )

    assert update_response.status_code == 200
    assert response.status_code == 409
    assert "context_stale" in response.json()["detail"]
    assert result.scalars().all() == []


@pytest.mark.asyncio
async def test_runtime_alpha_attempt_blocks_non_read_only_request(
    api_client: AsyncClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    task = await _create_execution_ready_task(api_client, tmp_path, monkeypatch)
    intent = await _create_execution_request(api_client, task["id"], action_class="write_project_files")

    response = await api_client.post(f"/execution-requests/{intent['request']['id']}/attempts")

    assert response.status_code == 409
    assert "action_not_allowed_in_runtime_alpha" in response.json()["detail"]


@pytest.mark.asyncio
async def test_patch_proposal_endpoint_persists_diff_artifact_without_applying(
    api_client: AsyncClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    task = await _create_execution_ready_task(api_client, tmp_path, monkeypatch)
    project_response = await api_client.get(f"/projects/{task['project_id']}")
    project = project_response.json()
    intent = await _create_execution_request(api_client, task["id"])
    attempt_response = await api_client.post(f"/execution-requests/{intent['request']['id']}/attempts")
    attempt = attempt_response.json()["attempt"]
    diff = """--- a/README.md
+++ b/README.md
@@ -1 +1 @@
-old
+new
"""

    response = await api_client.post(
        f"/execution-attempts/{attempt['id']}/patch-proposals",
        json={
            "title": "Update README wording",
            "summary": "Proposes a small README change.",
            "unified_diff": diff,
            "allowed_paths": ["README.md"],
        },
    )

    assert response.status_code == 201
    body = response.json()
    assert body["status"] == "proposed"
    assert body["changed_paths"] == ["README.md"]
    assert body["effective_stale"] is False
    assert body["applies_patch"] is False
    assert body["writes_working_tree"] is False
    assert body["uses_git"] is False
    assert body["artifact"]["kind"] == "patch_proposal_diff"
    assert Path(body["artifact"]["path"]).is_file()
    assert body["execution_artifact_id"] == body["artifact"]["id"]
    assert body["artifact"]["metadata"]["artifact_type"] == "patch_proposal_diff"
    assert body["artifact"]["metadata"]["cleanup_eligible"] is False
    assert body["artifact"]["metadata"]["retention_policy"] == "retain_until_explicit_cleanup"
    assert body["artifact"]["metadata"]["size_bytes"] == body["artifact"]["size_bytes"]
    assert body["artifact"]["metadata"]["content_hash"] == body["artifact"]["sha256"]
    assert Path(project["host_path"], "README.md").read_text(encoding="utf-8") == "old\n"

    list_response = await api_client.get(f"/execution-attempts/{attempt['id']}/patch-proposals")
    get_response = await api_client.get(f"/patch-proposals/{body['id']}")

    assert list_response.status_code == 200
    assert [proposal["id"] for proposal in list_response.json()] == [body["id"]]
    assert get_response.status_code == 200
    assert get_response.json()["id"] == body["id"]


@pytest.mark.asyncio
async def test_patch_proposal_endpoint_blocks_path_traversal(
    api_client: AsyncClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    task = await _create_execution_ready_task(api_client, tmp_path, monkeypatch)
    intent = await _create_execution_request(api_client, task["id"])
    attempt_response = await api_client.post(f"/execution-requests/{intent['request']['id']}/attempts")
    attempt = attempt_response.json()["attempt"]
    diff = """--- a/README.md
+++ b/../outside.txt
@@ -1 +1 @@
-old
+new
"""

    response = await api_client.post(
        f"/execution-attempts/{attempt['id']}/patch-proposals",
        json={
            "title": "Bad path",
            "unified_diff": diff,
            "allowed_paths": ["README.md"],
        },
    )

    assert response.status_code == 422
    assert "traversal" in response.json()["detail"]


@pytest.mark.asyncio
async def test_patch_proposal_staleness_check_marks_stale(
    api_client: AsyncClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    task = await _create_execution_ready_task(api_client, tmp_path, monkeypatch)
    intent = await _create_execution_request(api_client, task["id"])
    attempt_response = await api_client.post(f"/execution-requests/{intent['request']['id']}/attempts")
    attempt = attempt_response.json()["attempt"]
    diff = """--- a/README.md
+++ b/README.md
@@ -1 +1 @@
-old
+new
"""
    proposal_response = await api_client.post(
        f"/execution-attempts/{attempt['id']}/patch-proposals",
        json={
            "title": "Update README wording",
            "unified_diff": diff,
            "allowed_paths": ["README.md"],
        },
    )
    briefing = (await api_client.get(f"/tasks/{task['id']}/briefing")).json()
    update_response = await api_client.put(
        f"/tasks/{task['id']}/briefing",
        json={
            **{key: briefing[key] for key in (
                "objective",
                "included_scope",
                "excluded_scope",
                "affected_users",
                "expected_flow",
                "rules_and_exceptions",
                "integrations",
                "acceptance_criteria",
                "open_questions",
                "assumptions",
                "risks",
                "status",
            )},
            "objective": "Objetivo alterado depois da proposta.",
        },
    )

    response = await api_client.post(f"/patch-proposals/{proposal_response.json()['id']}/staleness-check")

    assert update_response.status_code == 200
    assert response.status_code == 200
    assert response.json()["status"] == "stale"
    assert response.json()["effective_stale"] is True


@pytest.mark.asyncio
async def test_patch_application_endpoint_applies_and_rolls_back_with_explicit_approval(
    api_client: AsyncClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    task = await _create_execution_ready_task(api_client, tmp_path, monkeypatch)
    project = (await api_client.get(f"/projects/{task['project_id']}")).json()
    intent = await _create_execution_request(api_client, task["id"])
    attempt = (await api_client.post(f"/execution-requests/{intent['request']['id']}/attempts")).json()["attempt"]
    diff = """--- a/README.md
+++ b/README.md
@@ -1 +1 @@
-old
+new
"""
    proposal = (
        await api_client.post(
            f"/execution-attempts/{attempt['id']}/patch-proposals",
            json={
                "title": "Update README wording",
                "unified_diff": diff,
                "allowed_paths": ["README.md"],
            },
        )
    ).json()
    accepted = await api_client.post(
        f"/patch-proposals/{proposal['id']}/review-status",
        json={"status": "accepted_for_application_later", "reason": "safe scoped test patch"},
    )

    response = await api_client.post(
        f"/patch-proposals/{proposal['id']}/applications",
        json={"approved_for_application": True, "approved_by": "test-operator"},
    )

    assert accepted.status_code == 200
    assert response.status_code == 201, response.text
    body = response.json()
    assert body["status"] == "applied"
    assert body["changed_paths"] == ["README.md"]
    assert body["rollback_available"] is True
    assert body["uses_git"] is False
    assert body["uses_shell"] is False
    assert body["deploys"] is False
    assert Path(body["backup_artifact"]["path"]).is_file()
    assert Path(body["result_artifact"]["path"]).is_file()
    for artifact_key in ("backup_artifact", "result_artifact"):
        metadata = body[artifact_key]["metadata"]
        assert metadata["cleanup_eligible"] is False
        assert metadata["retention_policy"] == "retain_until_explicit_cleanup"
        assert metadata["size_bytes"] == body[artifact_key]["size_bytes"]
        assert metadata["content_hash"] == body[artifact_key]["sha256"]
    assert Path(project["host_path"], "README.md").read_text(encoding="utf-8") == "new\n"

    rollback = await api_client.post(
        f"/patch-applications/{body['id']}/rollback",
        json={"approved_for_rollback": True, "approved_by": "test-operator"},
    )

    assert rollback.status_code == 200
    rollback_body = rollback.json()
    assert rollback_body["status"] == "rolled_back"
    assert rollback_body["rollback_available"] is False
    assert rollback_body["rollback_artifact"] is not None
    assert rollback_body["metadata"]["rollback"]["outcome"] == "complete"
    assert rollback_body["metadata"]["rollback"]["restored_count"] == 1
    rollback_report = json.loads(Path(rollback_body["rollback_artifact"]["path"]).read_text(encoding="utf-8"))
    assert rollback_report["outcome"] == "complete"
    assert rollback_report["files"] == [{"relative_path": "README.md", "status": "restored", "error": None}]
    assert Path(project["host_path"], "README.md").read_text(encoding="utf-8") == "old\n"


@pytest.mark.asyncio
async def test_patch_application_endpoint_blocks_repeated_application_with_audit_trail(
    api_client: AsyncClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    memory_db_session,
) -> None:
    _, project, proposal, application = await _create_basic_patch_application(api_client, tmp_path, monkeypatch)

    second = await api_client.post(
        f"/patch-proposals/{proposal['id']}/applications",
        json={"approved_for_application": True, "approved_by": "test-operator"},
    )
    result = await memory_db_session.execute(
        select(PatchApplication).where(PatchApplication.patch_proposal_id == UUID(proposal["id"]))
    )

    assert application["status"] == "applied"
    assert second.status_code == 409
    assert "proposal_already_applied" in second.json()["detail"]
    assert sorted(application.status for application in result.scalars().all()) == ["applied", "blocked"]
    assert Path(project["host_path"], "README.md").read_text(encoding="utf-8") == "new\n"


@pytest.mark.asyncio
async def test_patch_application_endpoint_blocks_tampered_patch_artifact_with_audit_trail(
    api_client: AsyncClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    memory_db_session,
) -> None:
    _, project, proposal = await _create_basic_patch_proposal(api_client, tmp_path, monkeypatch)
    await api_client.post(f"/patch-proposals/{proposal['id']}/reviews", json={"reviewer_role": "reviewer_agent"})
    Path(proposal["artifact"]["path"]).write_text("tampered\n", encoding="utf-8")

    response = await api_client.post(
        f"/patch-proposals/{proposal['id']}/applications",
        json={"approved_for_application": True, "approved_by": "test-operator"},
    )
    result = await memory_db_session.execute(
        select(PatchApplication).where(PatchApplication.patch_proposal_id == UUID(proposal["id"]))
    )

    assert response.status_code == 409
    assert "patch_artifact_hash_mismatch" in response.json()["detail"]
    blocked = result.scalars().all()
    assert len(blocked) == 1
    assert blocked[0].status == "blocked"
    assert blocked[0].application_metadata["blocked_reason"] == "patch_artifact_hash_mismatch"
    assert Path(project["host_path"], "README.md").read_text(encoding="utf-8") == "old\n"


@pytest.mark.asyncio
async def test_patch_application_rollback_partial_failure_is_auditable(
    api_client: AsyncClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    task = await _create_execution_ready_task(api_client, tmp_path, monkeypatch)
    project = (await api_client.get(f"/projects/{task['project_id']}")).json()
    Path(project["host_path"], "SECOND.md").write_bytes(b"old-second\n")
    intent = await _create_execution_request(api_client, task["id"])
    attempt = (await api_client.post(f"/execution-requests/{intent['request']['id']}/attempts")).json()["attempt"]
    diff = """--- a/README.md
+++ b/README.md
@@ -1 +1 @@
-old
+new
--- a/SECOND.md
+++ b/SECOND.md
@@ -1 +1 @@
-old-second
+new-second
"""
    proposal = (
        await api_client.post(
            f"/execution-attempts/{attempt['id']}/patch-proposals",
            json={
                "title": "Update two files",
                "unified_diff": diff,
                "allowed_paths": ["README.md", "SECOND.md"],
            },
        )
    ).json()
    await api_client.post(f"/patch-proposals/{proposal['id']}/reviews", json={"reviewer_role": "reviewer_agent"})
    application = (
        await api_client.post(
            f"/patch-proposals/{proposal['id']}/applications",
            json={"approved_for_application": True, "approved_by": "test-operator"},
        )
    ).json()
    original_restore = patch_application_routes.patch_application_service._restore_backup_file

    def fail_on_second(target_path: Path, before_bytes: bytes | None) -> None:
        if target_path.name == "SECOND.md":
            raise OSError("simulated rollback failure")
        original_restore(target_path, before_bytes)

    monkeypatch.setattr(
        patch_application_routes.patch_application_service,
        "_restore_backup_file",
        fail_on_second,
    )

    response = await api_client.post(
        f"/patch-applications/{application['id']}/rollback",
        json={"approved_for_rollback": True, "approved_by": "test-operator"},
    )
    get_response = await api_client.get(f"/patch-applications/{application['id']}")

    assert response.status_code == 409
    assert "rollback_partial" in response.json()["detail"]
    body = get_response.json()
    assert body["status"] == "rollback_partial"
    assert body["rollback_available"] is True
    assert body["rollback_artifact"] is not None
    assert body["metadata"]["rollback"]["outcome"] == "failed_after_restoring_some_files"
    rollback_report = json.loads(Path(body["rollback_artifact"]["path"]).read_text(encoding="utf-8"))
    assert rollback_report["files"] == [
        {"relative_path": "README.md", "status": "restored", "error": None},
        {"relative_path": "SECOND.md", "status": "failed", "error": "OSError"},
    ]
    assert Path(project["host_path"], "README.md").read_text(encoding="utf-8") == "old\n"
    assert Path(project["host_path"], "SECOND.md").read_text(encoding="utf-8") == "new-second\n"


@pytest.mark.asyncio
async def test_patch_application_rollback_blocks_tampered_backup_path_escape(
    api_client: AsyncClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    memory_db_session,
) -> None:
    _, project, _, application = await _create_basic_patch_application(api_client, tmp_path, monkeypatch)
    outside_path = Path(project["host_path"]).parent / "outside.txt"
    outside_path.write_text("safe\n", encoding="utf-8")
    backup_artifact = await memory_db_session.get(ExecutionArtifact, UUID(application["backup_artifact_id"]))
    tampered_payload = {
        "application_id": application["id"],
        "changes": [
            {
                "relative_path": "../outside.txt",
                "operation": "update",
                "existed": True,
                "before_base64": base64.b64encode(b"unsafe\n").decode("ascii"),
            }
        ],
    }
    tampered_text = json.dumps(tampered_payload, sort_keys=True)
    Path(backup_artifact.path).write_text(tampered_text, encoding="utf-8")
    backup_artifact.sha256 = hashlib.sha256(tampered_text.encode("utf-8")).hexdigest()
    backup_artifact.size_bytes = len(tampered_text.encode("utf-8"))

    response = await api_client.post(
        f"/patch-applications/{application['id']}/rollback",
        json={"approved_for_rollback": True, "approved_by": "test-operator"},
    )
    get_response = await api_client.get(f"/patch-applications/{application['id']}")

    assert response.status_code == 409
    assert "rollback_failed" in response.json()["detail"]
    body = get_response.json()
    assert body["status"] == "rollback_failed"
    assert body["metadata"]["rollback"]["outcome"] == "failed_before_start"
    rollback_report = json.loads(Path(body["rollback_artifact"]["path"]).read_text(encoding="utf-8"))
    assert rollback_report["files"] == [
        {"relative_path": "../outside.txt", "status": "failed", "error": "ValidationError"}
    ]
    assert outside_path.read_text(encoding="utf-8") == "safe\n"


@pytest.mark.asyncio
async def test_patch_application_endpoint_blocks_stale_proposal(
    api_client: AsyncClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    task = await _create_execution_ready_task(api_client, tmp_path, monkeypatch)
    project = (await api_client.get(f"/projects/{task['project_id']}")).json()
    intent = await _create_execution_request(api_client, task["id"])
    attempt = (await api_client.post(f"/execution-requests/{intent['request']['id']}/attempts")).json()["attempt"]
    diff = """--- a/README.md
+++ b/README.md
@@ -1 +1 @@
-old
+new
"""
    proposal = (
        await api_client.post(
            f"/execution-attempts/{attempt['id']}/patch-proposals",
            json={
                "title": "Update README wording",
                "unified_diff": diff,
                "allowed_paths": ["README.md"],
            },
        )
    ).json()
    accepted = await api_client.post(
        f"/patch-proposals/{proposal['id']}/review-status",
        json={"status": "accepted_for_application_later"},
    )
    briefing = (await api_client.get(f"/tasks/{task['id']}/briefing")).json()
    update_response = await api_client.put(
        f"/tasks/{task['id']}/briefing",
        json={
            **{key: briefing[key] for key in (
                "objective",
                "included_scope",
                "excluded_scope",
                "affected_users",
                "expected_flow",
                "rules_and_exceptions",
                "integrations",
                "acceptance_criteria",
                "open_questions",
                "assumptions",
                "risks",
                "status",
            )},
            "objective": "Objetivo alterado antes da aplicacao.",
        },
    )

    response = await api_client.post(
        f"/patch-proposals/{proposal['id']}/applications",
        json={"approved_for_application": True, "approved_by": "test-operator"},
    )

    assert accepted.status_code == 200
    assert update_response.status_code == 200
    assert response.status_code == 409
    assert "context_stale" in response.json()["detail"]
    assert Path(project["host_path"], "README.md").read_text(encoding="utf-8") == "old\n"


@pytest.mark.asyncio
async def test_patch_review_endpoint_accepts_scoped_proposal_without_applying(
    api_client: AsyncClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    task = await _create_execution_ready_task(api_client, tmp_path, monkeypatch)
    project = (await api_client.get(f"/projects/{task['project_id']}")).json()
    intent = await _create_execution_request(api_client, task["id"])
    attempt = (await api_client.post(f"/execution-requests/{intent['request']['id']}/attempts")).json()["attempt"]
    diff = """--- a/README.md
+++ b/README.md
@@ -1 +1 @@
-old
+new
"""
    proposal = (
        await api_client.post(
            f"/execution-attempts/{attempt['id']}/patch-proposals",
            json={
                "title": "Update README wording",
                "unified_diff": diff,
                "allowed_paths": ["README.md"],
            },
        )
    ).json()

    response = await api_client.post(
        f"/patch-proposals/{proposal['id']}/reviews",
        json={"reviewer_role": "reviewer_agent"},
    )

    assert response.status_code == 201
    body = response.json()
    assert body["reviewer_role"] == "reviewer_agent"
    assert body["decision"] == "approved"
    assert body["proposal_status_after_review"] == "accepted_for_application_later"
    assert body["applies_patch"] is False
    assert body["uses_git"] is False
    assert body["uses_provider"] is False
    assert Path(body["review_artifact"]["path"]).is_file()
    assert body["review_artifact_id"] == body["review_artifact"]["id"]
    assert body["review_artifact"]["metadata"]["artifact_type"] == "patch_review_report"
    assert body["review_artifact"]["metadata"]["cleanup_eligible"] is False
    assert body["review_artifact"]["metadata"]["content_hash"] == body["review_artifact"]["sha256"]
    assert Path(project["host_path"], "README.md").read_text(encoding="utf-8") == "old\n"

    get_response = await api_client.get(f"/patch-reviews/{body['id']}")

    assert get_response.status_code == 200
    assert get_response.json()["id"] == body["id"]


@pytest.mark.asyncio
async def test_patch_review_endpoint_blocks_unallowed_reviewer_role(
    api_client: AsyncClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _, _, proposal = await _create_basic_patch_proposal(api_client, tmp_path, monkeypatch)

    response = await api_client.post(
        f"/patch-proposals/{proposal['id']}/reviews",
        json={"reviewer_role": "coordinator_agent"},
    )

    assert response.status_code == 422
    assert "reviewer_role is not allowed" in response.json()["detail"]


@pytest.mark.asyncio
async def test_patch_review_endpoint_blocks_tampered_patch_artifact(
    api_client: AsyncClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _, _, proposal = await _create_basic_patch_proposal(api_client, tmp_path, monkeypatch)
    Path(proposal["artifact"]["path"]).write_text("tampered\n", encoding="utf-8")

    response = await api_client.post(
        f"/patch-proposals/{proposal['id']}/reviews",
        json={"reviewer_role": "reviewer_agent"},
    )

    assert response.status_code == 409
    assert "artifact hash mismatch" in response.json()["detail"]


@pytest.mark.asyncio
async def test_agent_assignment_endpoint_detects_path_ownership_conflict(
    api_client: AsyncClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    task = await _create_execution_ready_task(api_client, tmp_path, monkeypatch)

    first = await api_client.post(
        f"/tasks/{task['id']}/agent-assignments",
        json={
            "role": "diagnostic_agent",
            "capability": "diagnose",
            "ownership_kind": "path",
            "owned_paths": ["README.md"],
        },
    )
    second = await api_client.post(
        f"/tasks/{task['id']}/agent-assignments",
        json={
            "role": "reviewer_agent",
            "capability": "review",
            "ownership_kind": "path",
            "owned_paths": ["README.md"],
        },
    )

    assert first.status_code == 201
    assert first.json()["status"] == "assigned"
    assert first.json()["effective_stale"] is False
    assert first.json()["current_context_hash"] == first.json()["context_hash"]
    assert first.json()["uses_scheduler"] is False
    assert second.status_code == 201
    second_body = second.json()
    assert second_body["status"] == "conflict"
    assert second_body["conflicts"][0]["conflict_type"] == "path_ownership_overlap"
    assert second_body["conflicts"][0]["paths"] == ["README.md"]

    list_response = await api_client.get(f"/tasks/{task['id']}/agent-assignments")
    conflict_response = await api_client.get(f"/agent-conflicts/{second_body['conflicts'][0]['id']}")
    resolved_response = await api_client.post(
        f"/agent-conflicts/{second_body['conflicts'][0]['id']}/resolve",
        json={"resolution_note": "reviewer waits for diagnostic ownership release"},
    )

    assert list_response.status_code == 200
    assert [assignment["status"] for assignment in list_response.json()] == ["assigned", "conflict"]
    assert [assignment["effective_stale"] for assignment in list_response.json()] == [False, False]
    assert conflict_response.status_code == 200
    assert conflict_response.json()["status"] == "open"
    assert resolved_response.status_code == 200
    assert resolved_response.json()["status"] == "resolved"


@pytest.mark.asyncio
async def test_agent_assignment_endpoint_detects_prefix_path_ownership_conflict(
    api_client: AsyncClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    task = await _create_execution_ready_task(api_client, tmp_path, monkeypatch)

    first = await api_client.post(
        f"/tasks/{task['id']}/agent-assignments",
        json={
            "role": "diagnostic_agent",
            "capability": "diagnose",
            "ownership_kind": "path",
            "owned_paths": ["backend/app"],
        },
    )
    second = await api_client.post(
        f"/tasks/{task['id']}/agent-assignments",
        json={
            "role": "reviewer_agent",
            "capability": "review",
            "ownership_kind": "path",
            "owned_paths": ["backend/app/services/x.py"],
        },
    )

    assert first.status_code == 201
    assert first.json()["status"] == "assigned"
    assert first.json()["effective_stale"] is False
    assert second.status_code == 201
    second_body = second.json()
    assert second_body["status"] == "conflict"
    assert second_body["conflicts"][0]["paths"] == ["backend/app/services/x.py"]


@pytest.mark.asyncio
async def test_agent_assignment_endpoint_detects_task_block_and_capability_conflicts_with_lineage(
    api_client: AsyncClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    task = await _create_execution_ready_task(api_client, tmp_path, monkeypatch)

    task_block_owner = await api_client.post(
        f"/tasks/{task['id']}/agent-assignments",
        json={
            "role": "coordinator_agent",
            "capability": "coordinate",
            "ownership_kind": "task_block",
            "task_block_ids": ["block-a"],
            "depends_on": ["briefing"],
        },
    )
    task_block_conflict = await api_client.post(
        f"/tasks/{task['id']}/agent-assignments",
        json={
            "role": "reviewer_agent",
            "capability": "review",
            "ownership_kind": "task_block",
            "task_block_ids": ["block-a"],
        },
    )
    capability_owner = await api_client.post(
        f"/tasks/{task['id']}/agent-assignments",
        json={
            "role": "provider_runtime_agent",
            "capability": "structured_review",
            "ownership_kind": "capability",
        },
    )
    capability_conflict = await api_client.post(
        f"/tasks/{task['id']}/agent-assignments",
        json={
            "role": "provider_runtime_agent",
            "capability": "structured_review",
            "ownership_kind": "capability",
        },
    )

    assert task_block_owner.status_code == 201, task_block_owner.text
    owner_body = task_block_owner.json()
    assert owner_body["status"] == "assigned"
    assert owner_body["metadata"]["distributed_execution"] is False
    assert owner_body["metadata"]["uses_worker"] is False
    assert owner_body["metadata"]["uses_queue"] is False
    assert owner_body["metadata"]["decision_lineage"]["depends_on"] == ["briefing"]
    assert task_block_conflict.status_code == 201, task_block_conflict.text
    block_conflict = task_block_conflict.json()["conflicts"][0]
    assert block_conflict["conflict_type"] == "task_block_ownership_overlap"
    assert block_conflict["paths"] == ["task_block:block-a"]
    assert block_conflict["resolution_metadata"]["decision_lineage"]["existing_assignment_context_hash"] == owner_body["context_hash"]
    assert capability_owner.status_code == 201, capability_owner.text
    assert capability_owner.json()["status"] == "assigned"
    assert capability_conflict.status_code == 201, capability_conflict.text
    capability_conflict_body = capability_conflict.json()["conflicts"][0]
    assert capability_conflict_body["conflict_type"] == "capability_ownership_overlap"
    assert capability_conflict_body["paths"] == ["capability:structured_review"]


@pytest.mark.asyncio
async def test_agent_assignment_endpoint_rejects_unregistered_role_and_capability(
    api_client: AsyncClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    task = await _create_execution_ready_task(api_client, tmp_path, monkeypatch)

    bad_role = await api_client.post(
        f"/tasks/{task['id']}/agent-assignments",
        json={
            "role": "future_execution_agent",
            "capability": "execute",
            "ownership_kind": "capability",
        },
    )
    bad_capability = await api_client.post(
        f"/tasks/{task['id']}/agent-assignments",
        json={
            "role": "diagnostic_agent",
            "capability": "review",
            "ownership_kind": "capability",
        },
    )
    dangerous_provider_capability = await api_client.post(
        f"/tasks/{task['id']}/agent-assignments",
        json={
            "role": "provider_runtime_agent",
            "capability": "execute",
            "ownership_kind": "capability",
        },
    )

    assert bad_role.status_code == 422
    assert "agent role is not allowed" in bad_role.json()["detail"]
    assert bad_capability.status_code == 422
    assert "agent capability is not allowed for role" in bad_capability.json()["detail"]
    assert dangerous_provider_capability.status_code == 422
    assert "agent capability is not allowed for role" in dangerous_provider_capability.json()["detail"]


@pytest.mark.asyncio
async def test_agent_assignment_endpoint_materializes_stale_assignments_without_using_stale_ownership(
    api_client: AsyncClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    task = await _create_execution_ready_task(api_client, tmp_path, monkeypatch)
    first = await api_client.post(
        f"/tasks/{task['id']}/agent-assignments",
        json={
            "role": "diagnostic_agent",
            "capability": "diagnose",
            "ownership_kind": "path",
            "owned_paths": ["README.md"],
        },
    )
    briefing = (await api_client.get(f"/tasks/{task['id']}/briefing")).json()
    update_response = await api_client.put(
        f"/tasks/{task['id']}/briefing",
        json={
            **{key: briefing[key] for key in (
                "objective",
                "included_scope",
                "excluded_scope",
                "affected_users",
                "expected_flow",
                "rules_and_exceptions",
                "integrations",
                "acceptance_criteria",
                "open_questions",
                "assumptions",
                "risks",
                "status",
            )},
            "objective": "Objetivo alterado depois do assignment.",
        },
    )
    stale_list = await api_client.get(f"/tasks/{task['id']}/agent-assignments")
    second = await api_client.post(
        f"/tasks/{task['id']}/agent-assignments",
        json={
            "role": "reviewer_agent",
            "capability": "review",
            "ownership_kind": "path",
            "owned_paths": ["README.md"],
        },
    )
    final_list = await api_client.get(f"/tasks/{task['id']}/agent-assignments")

    assert first.status_code == 201
    assert first.json()["effective_stale"] is False
    assert update_response.status_code == 200
    assert stale_list.status_code == 200
    assert stale_list.json()[0]["effective_stale"] is True
    assert stale_list.json()[0]["current_context_hash"] != stale_list.json()[0]["context_hash"]
    assert second.status_code == 201
    assert second.json()["status"] == "assigned"
    assert second.json()["conflicts"] == []
    assert second.json()["effective_stale"] is False
    assert [assignment["effective_stale"] for assignment in final_list.json()] == [True, False]


@pytest.mark.asyncio
async def test_git_delivery_endpoint_creates_local_branch_and_commit_without_push(
    api_client: AsyncClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    task = await _create_execution_ready_task(api_client, tmp_path, monkeypatch)
    project = (await api_client.get(f"/projects/{task['project_id']}")).json()
    intent = await _create_execution_request(api_client, task["id"])
    attempt = (await api_client.post(f"/execution-requests/{intent['request']['id']}/attempts")).json()["attempt"]
    diff = """--- a/README.md
+++ b/README.md
@@ -1 +1 @@
-old
+new
"""
    proposal = (
        await api_client.post(
            f"/execution-attempts/{attempt['id']}/patch-proposals",
            json={
                "title": "Update README wording",
                "unified_diff": diff,
                "allowed_paths": ["README.md"],
            },
        )
    ).json()
    review = await api_client.post(f"/patch-proposals/{proposal['id']}/reviews", json={"reviewer_role": "reviewer_agent"})
    application = await api_client.post(
        f"/patch-proposals/{proposal['id']}/applications",
        json={"approved_for_application": True, "approved_by": "test-operator"},
    )

    response = await api_client.post(
        f"/patch-applications/{application.json()['id']}/git-deliveries",
        json={
            "approved_for_git": True,
            "branch_name": "forgedesk/test-delivery",
            "commit_message": "Apply ForgeDesk patch proposal",
        },
    )

    assert review.status_code == 201
    assert application.status_code == 201
    assert response.status_code == 201, response.text
    body = response.json()
    assert body["status"] == "committed"
    assert body["branch_name"] == "forgedesk/test-delivery"
    assert body["commit_sha"] is not None
    assert body["pushes"] is False
    assert body["creates_remote_pr"] is False
    assert body["deploys"] is False
    assert body["metadata"]["remote_pr_blocked_reason"] == "credentials_not_provided"
    assert Path(project["host_path"], "README.md").read_text(encoding="utf-8") == "new\n"

    status = subprocess.run(
        ["git", "status", "--porcelain"],
        cwd=project["host_path"],
        check=True,
        capture_output=True,
        text=True,
    )
    subject = subprocess.run(
        ["git", "log", "-1", "--format=%s"],
        cwd=project["host_path"],
        check=True,
        capture_output=True,
        text=True,
    )
    get_response = await api_client.get(f"/git-deliveries/{body['id']}")

    assert status.stdout == ""
    assert subject.stdout.strip() == "Apply ForgeDesk patch proposal"
    assert get_response.status_code == 200
    assert get_response.json()["id"] == body["id"]


@pytest.mark.asyncio
async def test_git_delivery_endpoint_blocks_dirty_paths_outside_scope(
    api_client: AsyncClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    task = await _create_execution_ready_task(api_client, tmp_path, monkeypatch)
    project = (await api_client.get(f"/projects/{task['project_id']}")).json()
    Path(project["host_path"], "outside.txt").write_text("dirty\n", encoding="utf-8")
    intent = await _create_execution_request(api_client, task["id"])
    attempt = (await api_client.post(f"/execution-requests/{intent['request']['id']}/attempts")).json()["attempt"]
    diff = """--- a/README.md
+++ b/README.md
@@ -1 +1 @@
-old
+new
"""
    proposal = (
        await api_client.post(
            f"/execution-attempts/{attempt['id']}/patch-proposals",
            json={
                "title": "Update README wording",
                "unified_diff": diff,
                "allowed_paths": ["README.md"],
            },
        )
    ).json()
    await api_client.post(f"/patch-proposals/{proposal['id']}/reviews", json={"reviewer_role": "reviewer_agent"})
    application = await api_client.post(
        f"/patch-proposals/{proposal['id']}/applications",
        json={"approved_for_application": True, "approved_by": "test-operator"},
    )

    response = await api_client.post(
        f"/patch-applications/{application.json()['id']}/git-deliveries",
        json={
            "approved_for_git": True,
            "branch_name": "forgedesk/test-dirty-block",
            "commit_message": "Apply ForgeDesk patch proposal",
        },
    )

    assert response.status_code == 409
    assert "dirty_paths_outside_scope" in response.json()["detail"]


@pytest.mark.asyncio
async def test_git_delivery_endpoint_rejects_unsafe_branch_name(
    api_client: AsyncClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _, _, _, application = await _create_basic_patch_application(api_client, tmp_path, monkeypatch)

    response = await api_client.post(
        f"/patch-applications/{application['id']}/git-deliveries",
        json={
            "approved_for_git": True,
            "branch_name": "-bad-ref",
            "commit_message": "Apply ForgeDesk patch proposal",
        },
    )

    assert response.status_code == 422
    assert "git branch name is not allowed" in response.json()["detail"]


@pytest.mark.asyncio
async def test_git_delivery_endpoint_blocks_configured_clean_filters(
    api_client: AsyncClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _, project, _, application = await _create_basic_patch_application(api_client, tmp_path, monkeypatch)
    Path(project["host_path"], ".gitattributes").write_text("*.md filter=forgedesk\n", encoding="utf-8")
    subprocess.run(
        ["git", "config", "filter.forgedesk.clean", "forgedesk-clean-filter"],
        cwd=project["host_path"],
        check=True,
        capture_output=True,
        text=True,
    )

    response = await api_client.post(
        f"/patch-applications/{application['id']}/git-deliveries",
        json={
            "approved_for_git": True,
            "branch_name": "forgedesk/test-filter-block",
            "commit_message": "Apply ForgeDesk patch proposal",
        },
    )

    assert response.status_code == 409
    assert "git_clean_filters_configured" in response.json()["detail"]


@pytest.mark.asyncio
async def test_git_delivery_failure_after_branch_creation_records_manual_cleanup(
    api_client: AsyncClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    memory_db_session,
) -> None:
    _, _, _, application = await _create_basic_patch_application(api_client, tmp_path, monkeypatch)
    original_run_git = git_delivery_routes.git_delivery_service._run_git

    def fail_on_add(repo_root: Path, *args: str) -> str:
        if args and args[0] == "add":
            raise RuntimeError("simulated staging failure")
        return original_run_git(repo_root, *args)

    monkeypatch.setattr(git_delivery_routes.git_delivery_service, "_run_git", fail_on_add)

    response = await api_client.post(
        f"/patch-applications/{application['id']}/git-deliveries",
        json={
            "approved_for_git": True,
            "branch_name": "forgedesk/test-branch-residual",
            "commit_message": "Apply ForgeDesk patch proposal",
        },
    )
    result = await memory_db_session.execute(
        select(GitDelivery).where(GitDelivery.patch_application_id == UUID(application["id"]))
    )
    deliveries = result.scalars().all()
    delivery = deliveries[-1]

    assert response.status_code == 409
    assert delivery.status == "failed"
    assert delivery.delivery_metadata["failure_stage"] == "stage_paths"
    assert delivery.delivery_metadata["branch_created"] is True
    assert delivery.delivery_metadata["residual_branch_possible"] is True
    assert delivery.delivery_metadata["residual_index_possible"] is False
    assert delivery.delivery_metadata["manual_cleanup_required"] is True
    assert delivery.delivery_metadata["cleanup_strategy"] == "manual_only_no_reset_checkout_clean"
    assert delivery.delivery_metadata["operation_steps"] == [
        {"stage": "create_branch", "git_command": "git switch -c <validated_branch>", "status": "succeeded"},
        {
            "stage": "stage_paths",
            "git_command": "git add -- <allowed_paths>",
            "status": "failed",
            "error": "RuntimeError",
        },
    ]


@pytest.mark.asyncio
async def test_git_delivery_failure_after_staging_records_residual_index(
    api_client: AsyncClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    memory_db_session,
) -> None:
    _, _, _, application = await _create_basic_patch_application(api_client, tmp_path, monkeypatch)
    original_run_git = git_delivery_routes.git_delivery_service._run_git

    def fail_on_commit(repo_root: Path, *args: str) -> str:
        if "commit" in args:
            raise RuntimeError("simulated commit failure")
        return original_run_git(repo_root, *args)

    monkeypatch.setattr(git_delivery_routes.git_delivery_service, "_run_git", fail_on_commit)

    response = await api_client.post(
        f"/patch-applications/{application['id']}/git-deliveries",
        json={
            "approved_for_git": True,
            "branch_name": "forgedesk/test-index-residual",
            "commit_message": "Apply ForgeDesk patch proposal",
        },
    )
    result = await memory_db_session.execute(
        select(GitDelivery).where(GitDelivery.patch_application_id == UUID(application["id"]))
    )
    deliveries = result.scalars().all()
    delivery = deliveries[-1]

    assert response.status_code == 409
    assert delivery.status == "failed"
    assert delivery.delivery_metadata["failure_stage"] == "commit"
    assert delivery.delivery_metadata["branch_created"] is True
    assert delivery.delivery_metadata["staged_paths"] == ["README.md"]
    assert delivery.delivery_metadata["residual_branch_possible"] is True
    assert delivery.delivery_metadata["residual_index_possible"] is True
    assert delivery.delivery_metadata["manual_cleanup_required"] is True


@pytest.mark.asyncio
async def test_governed_delivery_lineage_exposes_read_only_audit_graph(
    api_client: AsyncClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    task, _, _, application, delivery = await _create_basic_git_delivery(api_client, tmp_path, monkeypatch)
    check = await api_client.post(
        f"/git-deliveries/{delivery['id']}/local-checks",
        json={"check_name": "git_delivery_scope_intact"},
    )

    response = await api_client.get(f"/tasks/{task['id']}/governed-delivery-lineage")

    assert check.status_code == 201, check.text
    assert response.status_code == 200, response.text
    body = response.json()
    node_kinds = {node["kind"] for node in body["nodes"]}
    assert body["milestone_name"] == "Governed Local Delivery Alpha"
    assert body["remote_actions_enabled"] is False
    assert body["shell_allowed"] is False
    assert body["deploy_allowed"] is False
    assert {
        "execution_attempt",
        "execution_result",
        "patch_proposal",
        "patch_review",
        "patch_application",
        "git_delivery",
        "local_check_run",
    }.issubset(node_kinds)
    attempt_node = next(node for node in body["nodes"] if node["kind"] == "execution_attempt")
    assert any(node["id"] == application["id"] and node["effective_stale"] is False for node in body["nodes"])
    assert any(
        link["to_id"] == attempt_node["id"] and link["relationship"] == "parent_of:execution_attempt"
        for link in body["links"]
    )
    assert any(link["to_id"] == delivery["id"] for link in body["links"])


@pytest.mark.asyncio
async def test_local_check_endpoint_records_allowlisted_patch_application_check_without_shell(
    api_client: AsyncClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _, _, _, application = await _create_basic_patch_application(api_client, tmp_path, monkeypatch)

    response = await api_client.post(
        f"/patch-applications/{application['id']}/local-checks",
        json={"check_name": "patch_application_artifacts_intact"},
    )

    assert response.status_code == 201, response.text
    body = response.json()
    assert body["target_type"] == "patch_application"
    assert body["status"] == "succeeded"
    assert body["uses_shell"] is False
    assert body["uses_git"] is False
    assert body["artifact"]["kind"] == "local_check_report"
    assert body["artifact"]["metadata"]["artifact_type"] == "local_check_report"
    assert body["artifact"]["metadata"]["cleanup_eligible"] is False
    assert body["artifact"]["metadata"]["content_hash"] == body["artifact"]["sha256"]
    assert body["metadata"]["blockers"] == []
    assert Path(body["artifact"]["path"]).is_file()

    get_response = await api_client.get(f"/local-checks/{body['id']}")

    assert get_response.status_code == 200
    assert get_response.json()["id"] == body["id"]


@pytest.mark.asyncio
async def test_local_check_endpoint_blocks_unknown_check_name(
    api_client: AsyncClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _, _, _, application = await _create_basic_patch_application(api_client, tmp_path, monkeypatch)

    response = await api_client.post(
        f"/patch-applications/{application['id']}/local-checks",
        json={"check_name": "pytest"},
    )

    assert response.status_code == 422
    assert "allowlisted" in response.json()["detail"]


@pytest.mark.asyncio
async def test_git_delivery_local_check_and_remote_pr_readiness_preview_do_not_execute_remote_actions(
    api_client: AsyncClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("GITHUB_TOKEN", raising=False)
    monkeypatch.delenv("GH_TOKEN", raising=False)
    _, _, _, _, delivery = await _create_basic_git_delivery(api_client, tmp_path, monkeypatch)

    check_response = await api_client.post(
        f"/git-deliveries/{delivery['id']}/local-checks",
        json={"check_name": "git_delivery_scope_intact"},
    )
    readiness_response = await api_client.get(f"/git-deliveries/{delivery['id']}/remote-pr-readiness")

    assert check_response.status_code == 201, check_response.text
    assert check_response.json()["target_type"] == "git_delivery"
    assert check_response.json()["status"] == "succeeded"
    assert check_response.json()["uses_shell"] is False
    assert check_response.json()["uses_git"] is False
    assert readiness_response.status_code == 200, readiness_response.text
    readiness = readiness_response.json()
    assert readiness["ready"] is False
    assert readiness["credential_present"] is False
    assert readiness["credential_configured"] is False
    assert readiness["credential_validated_remotely"] is False
    assert readiness["remote_permission_validated"] is False
    assert readiness["readiness_scope"] == "local_preflight_only"
    assert "does not validate remote token permissions" in readiness["warning"]
    assert readiness["pushes"] is False
    assert readiness["creates_remote_pr"] is False
    assert readiness["deploys"] is False
    assert readiness["checks"]["remote_action_executed"] is False
    assert readiness["checks"]["credential_validated_remotely"] is False
    assert "remote_pr_credentials_missing" in readiness["blockers"]

    unknown_check_response = await api_client.post(
        f"/git-deliveries/{delivery['id']}/local-checks",
        json={"check_name": "pytest"},
    )

    assert unknown_check_response.status_code == 422
    assert "allowlisted" in unknown_check_response.json()["detail"]


@pytest.mark.asyncio
async def test_remote_pr_readiness_with_configured_credential_is_not_remote_validated(
    api_client: AsyncClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("GITHUB_TOKEN", "fake-token-not-validated")
    monkeypatch.delenv("GH_TOKEN", raising=False)
    _, project, _, _, delivery = await _create_basic_git_delivery(api_client, tmp_path, monkeypatch)
    _configure_remote(project)
    check_response = await api_client.post(
        f"/git-deliveries/{delivery['id']}/local-checks",
        json={"check_name": "git_delivery_scope_intact"},
    )

    readiness_response = await api_client.get(
        f"/git-deliveries/{delivery['id']}/remote-pr-readiness",
        params={"target_branch": "main"},
    )

    assert check_response.status_code == 201, check_response.text
    assert readiness_response.status_code == 200, readiness_response.text
    readiness = readiness_response.json()
    assert readiness["ready"] is True
    assert readiness["credential_present"] is True
    assert readiness["credential_configured"] is True
    assert readiness["credential_validated_remotely"] is False
    assert readiness["remote_permission_validated"] is False
    assert readiness["credential_provider_name"] == "github"
    assert readiness["credential_masked_identifier"] == "env:GITHUB_TOKEN"
    assert readiness["remote_name"] == "origin"
    assert readiness["remote_url_sanitized"] == "https://github.com/example/forgedesk.git"
    assert readiness["target_branch"] == "main"
    assert readiness["calls_remote"] is False
    assert readiness["readiness_scope"] == "local_preflight_only"
    assert readiness["checks"]["remote_action_executed"] is False
    assert readiness["checks"]["calls_remote"] is False
    assert readiness["checks"]["push_will_execute"] is False
    assert readiness["checks"]["pr_will_be_created"] is False
    assert readiness["checks"]["credential_validated_remotely"] is False
    assert readiness["checks"]["remote_permission_validated"] is False
    assert readiness["pushes"] is False
    assert readiness["creates_remote_pr"] is False
    assert readiness["deploys"] is False


@pytest.mark.asyncio
async def test_remote_pr_readiness_blocks_manual_cleanup_and_uncommitted_delivery(
    api_client: AsyncClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    memory_db_session,
) -> None:
    monkeypatch.setenv("GITHUB_TOKEN", "fake-token-not-validated")
    _, project, _, _, delivery = await _create_basic_git_delivery(api_client, tmp_path, monkeypatch)
    _configure_remote(project)
    await api_client.post(
        f"/git-deliveries/{delivery['id']}/local-checks",
        json={"check_name": "git_delivery_scope_intact"},
    )
    stored_delivery = await memory_db_session.get(GitDelivery, UUID(delivery["id"]))
    stored_delivery.delivery_metadata["manual_cleanup_required"] = True
    stored_delivery.status = "failed"

    response = await api_client.get(
        f"/git-deliveries/{delivery['id']}/remote-pr-readiness",
        params={"target_branch": "main"},
    )

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["ready"] is False
    assert "manual_cleanup_required" in body["blockers"]
    assert "git_delivery_not_committed" in body["blockers"]
    assert body["calls_remote"] is False
    assert body["uses_shell"] is False
    assert body["pushes"] is False
    assert body["creates_remote_pr"] is False


@pytest.mark.asyncio
async def test_remote_pr_readiness_blocks_branch_mismatch(
    api_client: AsyncClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("GITHUB_TOKEN", "fake-token-not-validated")
    _, project, _, _, delivery = await _create_basic_git_delivery(api_client, tmp_path, monkeypatch)
    _configure_remote(project)
    await api_client.post(
        f"/git-deliveries/{delivery['id']}/local-checks",
        json={"check_name": "git_delivery_scope_intact"},
    )
    subprocess.run(
        ["git", "switch", "-c", "forgedesk/other-local-branch"],
        cwd=project["host_path"],
        check=True,
        capture_output=True,
        text=True,
    )

    response = await api_client.get(
        f"/git-deliveries/{delivery['id']}/remote-pr-readiness",
        params={"target_branch": "main"},
    )

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["ready"] is False
    assert "branch_mismatch" in body["blockers"]
    assert body["checks"]["guard"]["branch_matches_delivery"] is False


@pytest.mark.asyncio
async def test_remote_pr_readiness_blocks_invalid_review_failed_check_and_staleness(
    api_client: AsyncClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    memory_db_session,
) -> None:
    monkeypatch.setenv("GITHUB_TOKEN", "fake-token-not-validated")
    task, project, proposal, _, delivery = await _create_basic_git_delivery(api_client, tmp_path, monkeypatch)
    _configure_remote(project)
    check_response = await api_client.post(
        f"/git-deliveries/{delivery['id']}/local-checks",
        json={"check_name": "git_delivery_scope_intact"},
    )
    reviews_result = await memory_db_session.execute(
        select(PatchReview).where(PatchReview.patch_proposal_id == UUID(proposal["id"]))
    )
    checks_result = await memory_db_session.execute(
        select(LocalCheckRun).where(LocalCheckRun.id == UUID(check_response.json()["id"]))
    )
    reviews_result.scalars().all()[0].decision = "blocked"
    checks_result.scalars().all()[0].status = "failed"
    briefing = (await api_client.get(f"/tasks/{task['id']}/briefing")).json()
    await api_client.put(
        f"/tasks/{task['id']}/briefing",
        json={
            **{key: briefing[key] for key in (
                "objective",
                "included_scope",
                "excluded_scope",
                "affected_users",
                "expected_flow",
                "rules_and_exceptions",
                "integrations",
                "acceptance_criteria",
                "open_questions",
                "assumptions",
                "risks",
                "status",
            )},
            "objective": "Contexto alterado depois da delivery.",
        },
    )

    response = await api_client.get(
        f"/git-deliveries/{delivery['id']}/remote-pr-readiness",
        params={"target_branch": "main"},
    )

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["ready"] is False
    assert "approved_review_missing" in body["blockers"]
    assert "local_checks_failed" in body["blockers"]
    assert "context_stale" in body["blockers"]


@pytest.mark.asyncio
async def test_remote_pr_readiness_blocks_invalid_target_branch_and_remote_name(
    api_client: AsyncClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("GITHUB_TOKEN", "fake-token-not-validated")
    _, project, _, _, delivery = await _create_basic_git_delivery(api_client, tmp_path, monkeypatch)
    _configure_remote(project)
    await api_client.post(
        f"/git-deliveries/{delivery['id']}/local-checks",
        json={"check_name": "git_delivery_scope_intact"},
    )

    response = await api_client.get(
        f"/git-deliveries/{delivery['id']}/remote-pr-readiness",
        params={"remote_name": "-bad", "target_branch": "../main"},
    )

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["ready"] is False
    assert "remote_name_unsafe" in body["blockers"]
    assert "target_branch_unsafe" in body["blockers"]


@pytest.mark.asyncio
async def test_remote_pr_readiness_sanitizes_remote_url_and_blocks_unsafe_url(
    api_client: AsyncClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("GITHUB_TOKEN", "super-secret-token-not-returned")
    _, project, _, _, delivery = await _create_basic_git_delivery(api_client, tmp_path, monkeypatch)
    _configure_remote(project, "https://user:super-secret-token-not-returned@example.com/org/repo.git")
    await api_client.post(
        f"/git-deliveries/{delivery['id']}/local-checks",
        json={"check_name": "git_delivery_scope_intact"},
    )

    sanitized_response = await api_client.get(
        f"/git-deliveries/{delivery['id']}/remote-pr-readiness",
        params={"target_branch": "main"},
    )
    subprocess.run(
        ["git", "remote", "set-url", "origin", "file:///tmp/unsafe-local-repo"],
        cwd=project["host_path"],
        check=True,
        capture_output=True,
        text=True,
    )
    unsafe_response = await api_client.get(
        f"/git-deliveries/{delivery['id']}/remote-pr-readiness",
        params={"target_branch": "main"},
    )

    assert sanitized_response.status_code == 200, sanitized_response.text
    assert "super-secret-token-not-returned" not in sanitized_response.text
    assert sanitized_response.json()["remote_url_sanitized"] == "https://example.com/org/repo.git"
    assert unsafe_response.status_code == 200, unsafe_response.text
    assert "remote_url_unsafe" in unsafe_response.json()["blockers"]


@pytest.mark.asyncio
async def test_prepare_remote_pr_creates_audit_record_without_remote_calls(
    api_client: AsyncClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    memory_db_session,
) -> None:
    monkeypatch.setenv("GITHUB_TOKEN", "super-secret-token-not-returned")
    task, project, _, _, delivery = await _create_basic_git_delivery(api_client, tmp_path, monkeypatch)
    _configure_remote(project, "https://user:super-secret-token-not-returned@example.com/org/repo.git")
    await api_client.post(
        f"/git-deliveries/{delivery['id']}/local-checks",
        json={"check_name": "git_delivery_scope_intact"},
    )
    git_calls: list[tuple[str, ...]] = []
    original_run_git = git_delivery_routes.git_delivery_service.remote_guard._run_git

    def tracked_run_git(repo_root: Path, *args: str) -> str:
        git_calls.append(args)
        assert "push" not in args
        return original_run_git(repo_root, *args)

    monkeypatch.setattr(git_delivery_routes.git_delivery_service.remote_guard, "_run_git", tracked_run_git)

    response = await api_client.post(
        f"/git-deliveries/{delivery['id']}/remote-prs/prepare",
        json={
            "remote_name": "origin",
            "target_branch": "main",
            "source_metadata": {"operator": "test"},
        },
    )
    result = await memory_db_session.execute(
        select(RemotePullRequest).where(RemotePullRequest.git_delivery_id == UUID(delivery["id"]))
    )
    records = result.scalars().all()

    assert response.status_code == 201, response.text
    assert "super-secret-token-not-returned" not in response.text
    body = response.json()
    assert body["task_id"] == task["id"]
    assert body["status"] == "ready_for_remote_creation"
    assert body["calls_remote"] is False
    assert body["pushes"] is False
    assert body["creates_remote_pr"] is False
    assert body["deploys"] is False
    assert body["remote_creation_enabled"] is False
    assert body["push_performed"] is False
    assert body["pr_created"] is False
    assert body["pr_url"] is None
    assert body["pr_number"] is None
    assert body["remote_pr_id"] is None
    assert body["credential_validated_remotely"] is False
    assert body["remote_permission_validated"] is False
    assert body["remote_url_sanitized"] == "https://example.com/org/repo.git"
    assert body["readiness_snapshot"]["calls_remote"] is False
    assert body["readiness_snapshot"]["pushes"] is False
    assert body["readiness_snapshot"]["creates_remote_pr"] is False
    assert len(records) == 1
    assert records[0].push_performed is False
    assert records[0].pr_created is False
    assert all("push" not in call for call in git_calls)


@pytest.mark.asyncio
async def test_prepare_remote_pr_records_blocked_without_remote_calls(
    api_client: AsyncClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    memory_db_session,
) -> None:
    monkeypatch.delenv("GITHUB_TOKEN", raising=False)
    monkeypatch.delenv("GH_TOKEN", raising=False)
    _, _, _, _, delivery = await _create_basic_git_delivery(api_client, tmp_path, monkeypatch)

    response = await api_client.post(
        f"/git-deliveries/{delivery['id']}/remote-prs/prepare",
        json={"remote_name": "origin", "target_branch": "main"},
    )
    result = await memory_db_session.execute(
        select(RemotePullRequest).where(RemotePullRequest.git_delivery_id == UUID(delivery["id"]))
    )
    records = result.scalars().all()

    assert response.status_code == 201, response.text
    body = response.json()
    assert body["status"] == "blocked"
    assert body["calls_remote"] is False
    assert body["push_performed"] is False
    assert body["pr_created"] is False
    assert "remote_pr_credentials_missing" in body["readiness_snapshot"]["blockers"]
    assert len(records) == 1
    assert records[0].status == "blocked"


@pytest.mark.asyncio
async def test_validate_remote_pr_without_credential_does_not_call_provider(
    api_client: AsyncClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("GITHUB_TOKEN", raising=False)
    monkeypatch.delenv("GH_TOKEN", raising=False)
    _, project, _, _, delivery = await _create_basic_git_delivery(api_client, tmp_path, monkeypatch)
    _configure_remote(project)
    await api_client.post(
        f"/git-deliveries/{delivery['id']}/local-checks",
        json={"check_name": "git_delivery_scope_intact"},
    )
    fake_provider = FakeRemotePrProvider(_remote_validation_result())
    monkeypatch.setattr(git_delivery_routes.git_delivery_service, "remote_provider", fake_provider)

    response = await api_client.post(
        f"/git-deliveries/{delivery['id']}/remote-prs/validate-remote",
        json={"remote_name": "origin", "target_branch": "main"},
    )

    assert response.status_code == 201, response.text
    body = response.json()
    assert body["status"] == "blocked"
    assert body["calls_remote"] is False
    assert body["mutates_remote"] is False
    assert body["credential_configured"] is False
    assert body["credential_validated_remotely"] is False
    assert body["remote_permission_validated"] is False
    assert "remote_pr_credentials_missing" in body["remote_validation_snapshot"]["blockers"]
    assert fake_provider.calls == []


@pytest.mark.asyncio
async def test_validate_remote_pr_success_updates_audit_snapshot_and_readiness_without_mutation(
    api_client: AsyncClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    memory_db_session,
) -> None:
    monkeypatch.setenv("GITHUB_TOKEN", "super-secret-token-not-returned")
    _, project, _, _, delivery = await _create_basic_git_delivery(api_client, tmp_path, monkeypatch)
    _configure_remote(project)
    await api_client.post(
        f"/git-deliveries/{delivery['id']}/local-checks",
        json={"check_name": "git_delivery_scope_intact"},
    )
    fake_provider = FakeRemotePrProvider(_remote_validation_result())
    monkeypatch.setattr(git_delivery_routes.git_delivery_service, "remote_provider", fake_provider)

    response = await api_client.post(
        f"/git-deliveries/{delivery['id']}/remote-prs/validate-remote",
        json={"remote_name": "origin", "target_branch": "main"},
    )
    readiness_response = await api_client.get(
        f"/git-deliveries/{delivery['id']}/remote-pr-readiness",
        params={"target_branch": "main"},
    )
    result = await memory_db_session.execute(
        select(RemotePullRequest).where(RemotePullRequest.git_delivery_id == UUID(delivery["id"]))
    )
    records = result.scalars().all()

    assert response.status_code == 201, response.text
    assert "super-secret-token-not-returned" not in response.text
    body = response.json()
    assert body["status"] == "ready_for_remote_creation"
    assert body["calls_remote"] is True
    assert body["mutates_remote"] is False
    assert body["push_performed"] is False
    assert body["pr_created"] is False
    assert body["credential_configured"] is True
    assert body["credential_validated_remotely"] is True
    assert body["remote_permission_validated"] is True
    assert body["target_branch_validated_remotely"] is True
    assert body["source_branch_conflict_checked"] is True
    assert body["remote_validation_scope"] == "read_only"
    assert body["remote_validation_status"] == "validated"
    assert body["remote_validation_snapshot"]["mutates_remote"] is False
    assert fake_provider.calls[0]["credential_value"] == "super-secret-token-not-returned"
    assert len(records) == 1
    assert records[0].push_performed is False
    assert records[0].pr_created is False

    readiness = readiness_response.json()
    assert readiness_response.status_code == 200, readiness_response.text
    assert readiness["calls_remote"] is False
    assert readiness["mutates_remote"] is False
    assert readiness["credential_validated_remotely"] is True
    assert readiness["remote_permission_validated"] is True
    assert readiness["target_branch_validated_remotely"] is True
    assert readiness["source_branch_conflict_checked"] is True
    assert readiness["remote_validation_scope"] == "read_only"
    assert readiness["remote_validation_status"] == "validated"


@pytest.mark.asyncio
async def test_validate_remote_pr_blocks_unsafe_and_unsupported_remote_without_provider_call(
    api_client: AsyncClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("GITHUB_TOKEN", "fake-token-not-validated")
    _, project, _, _, delivery = await _create_basic_git_delivery(api_client, tmp_path, monkeypatch)
    _configure_remote(project, "file:///tmp/unsafe-local-repo")
    await api_client.post(
        f"/git-deliveries/{delivery['id']}/local-checks",
        json={"check_name": "git_delivery_scope_intact"},
    )
    fake_provider = FakeRemotePrProvider(_remote_validation_result())
    monkeypatch.setattr(git_delivery_routes.git_delivery_service, "remote_provider", fake_provider)

    unsafe_response = await api_client.post(
        f"/git-deliveries/{delivery['id']}/remote-prs/validate-remote",
        json={"remote_name": "origin", "target_branch": "main"},
    )
    subprocess.run(
        ["git", "remote", "set-url", "origin", "https://gitlab.com/example/forgedesk.git"],
        cwd=project["host_path"],
        check=True,
        capture_output=True,
        text=True,
    )
    monkeypatch.setattr(
        git_delivery_routes.git_delivery_service,
        "remote_provider",
        GitHubRemotePrProvider(),
    )
    unsupported_response = await api_client.post(
        f"/git-deliveries/{delivery['id']}/remote-prs/validate-remote",
        json={"remote_name": "origin", "target_branch": "main"},
    )

    assert unsafe_response.status_code == 201, unsafe_response.text
    assert unsafe_response.json()["calls_remote"] is False
    assert "remote_url_unsafe" in unsafe_response.json()["remote_validation_snapshot"]["blockers"]
    assert fake_provider.calls == []
    assert unsupported_response.status_code == 201, unsupported_response.text
    assert unsupported_response.json()["calls_remote"] is False
    assert unsupported_response.json()["remote_validation_status"] == "unsupported"
    assert "remote_provider_unsupported" in unsupported_response.json()["remote_validation_snapshot"]["blockers"]


@pytest.mark.asyncio
async def test_validate_remote_pr_blocks_target_branch_source_conflict_and_permission_failures(
    api_client: AsyncClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("GITHUB_TOKEN", "fake-token-not-validated")
    _, project, _, _, delivery = await _create_basic_git_delivery(api_client, tmp_path, monkeypatch)
    _configure_remote(project)
    await api_client.post(
        f"/git-deliveries/{delivery['id']}/local-checks",
        json={"check_name": "git_delivery_scope_intact"},
    )

    cases = [
        _remote_validation_result(
            status="blocked",
            blockers=["target_branch_not_found"],
            target_validated=False,
            failure_stage="remote_validation",
            failure_reason="target_branch_not_found",
        ),
        _remote_validation_result(
            status="blocked",
            blockers=["source_branch_already_exists"],
            source_exists=True,
            failure_stage="remote_validation",
            failure_reason="source_branch_already_exists",
        ),
        _remote_validation_result(
            status="blocked",
            blockers=["remote_permission_insufficient"],
            permission_validated=False,
            permission_status="insufficient",
            failure_stage="remote_validation",
            failure_reason="remote_permission_insufficient",
        ),
    ]

    for expected_blocker, result in zip(
        ["target_branch_not_found", "source_branch_already_exists", "remote_permission_insufficient"],
        cases,
        strict=True,
    ):
        fake_provider = FakeRemotePrProvider(result)
        monkeypatch.setattr(git_delivery_routes.git_delivery_service, "remote_provider", fake_provider)
        response = await api_client.post(
            f"/git-deliveries/{delivery['id']}/remote-prs/validate-remote",
            json={"remote_name": "origin", "target_branch": "main"},
        )

        assert response.status_code == 201, response.text
        body = response.json()
        assert body["status"] == "blocked"
        assert body["calls_remote"] is True
        assert body["mutates_remote"] is False
        assert body["push_performed"] is False
        assert body["pr_created"] is False
        assert expected_blocker in body["remote_validation_snapshot"]["blockers"]


@pytest.mark.asyncio
async def test_validate_remote_pr_partial_permission_is_not_total_permission(
    api_client: AsyncClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("GITHUB_TOKEN", "fake-token-not-validated")
    _, project, _, _, delivery = await _create_basic_git_delivery(api_client, tmp_path, monkeypatch)
    _configure_remote(project)
    await api_client.post(
        f"/git-deliveries/{delivery['id']}/local-checks",
        json={"check_name": "git_delivery_scope_intact"},
    )
    fake_provider = FakeRemotePrProvider(
        _remote_validation_result(
            status="blocked",
            blockers=["remote_permission_unknown_without_mutation"],
            warnings=["remote permission could not be proven by read-only API response"],
            permission_validated=False,
            permission_status="unknown_without_mutation",
            failure_stage="remote_validation",
            failure_reason="remote_permission_unknown_without_mutation",
        )
    )
    monkeypatch.setattr(git_delivery_routes.git_delivery_service, "remote_provider", fake_provider)

    response = await api_client.post(
        f"/git-deliveries/{delivery['id']}/remote-prs/validate-remote",
        json={"remote_name": "origin", "target_branch": "main"},
    )

    assert response.status_code == 201, response.text
    body = response.json()
    assert body["status"] == "blocked"
    assert body["credential_validated_remotely"] is True
    assert body["remote_permission_validated"] is False
    assert body["remote_validation_snapshot"]["remote_permission_status"] == "unknown_without_mutation"
    assert "remote_permission_unknown_without_mutation" in body["remote_validation_snapshot"]["blockers"]


@pytest.mark.asyncio
async def test_validate_remote_pr_failure_is_auditable_without_secret_leak(
    api_client: AsyncClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("GITHUB_TOKEN", "super-secret-token-not-returned")
    _, project, _, _, delivery = await _create_basic_git_delivery(api_client, tmp_path, monkeypatch)
    _configure_remote(project)
    await api_client.post(
        f"/git-deliveries/{delivery['id']}/local-checks",
        json={"check_name": "git_delivery_scope_intact"},
    )
    fake_provider = FakeRemotePrProvider(
        _remote_validation_result(
            status="failed",
            blockers=["remote_provider_unavailable"],
            credential_validated=False,
            permission_validated=False,
            target_validated=False,
            source_checked=False,
            failure_stage="remote_http_request",
            failure_reason="provider failed with super-secret-token-not-returned",
        )
    )
    monkeypatch.setattr(git_delivery_routes.git_delivery_service, "remote_provider", fake_provider)

    response = await api_client.post(
        f"/git-deliveries/{delivery['id']}/remote-prs/validate-remote",
        json={"remote_name": "origin", "target_branch": "main"},
    )

    assert response.status_code == 201, response.text
    assert "super-secret-token-not-returned" not in response.text
    body = response.json()
    assert body["status"] == "blocked"
    assert body["failure_stage"] == "remote_http_request"
    assert body["failure_reason"] == "provider failed with <redacted>"
    assert body["remote_validation_snapshot"]["failure_reason"] == "provider failed with <redacted>"
    assert body["calls_remote"] is True
    assert body["mutates_remote"] is False


@pytest.mark.asyncio
async def test_controlled_push_blocks_without_explicit_confirmation_and_does_not_push(
    api_client: AsyncClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _, _, _, _, delivery, remote_pr = await _create_validated_remote_pr(api_client, tmp_path, monkeypatch)
    calls: list[list[str]] = []

    def fake_push(repo_root: Path, args: list[str]) -> ControlledPushProcessResult:
        calls.append(args)
        return ControlledPushProcessResult(returncode=0, stdout="", stderr="")

    monkeypatch.setattr(git_delivery_routes.git_delivery_service, "_run_push_subprocess", fake_push)

    response = await api_client.post(
        f"/remote-prs/{remote_pr['id']}/push",
        json=_push_payload(remote_pr, delivery, confirm_remote_mutation=False, confirmation_phrase="push"),
    )

    assert response.status_code == 201, response.text
    body = response.json()
    assert body["status"] == "push_blocked"
    assert body["push_performed"] is False
    assert body["pr_created"] is False
    assert body["mutates_remote"] is True
    assert "confirm_remote_mutation_required" in body["failure_reason"]
    assert "confirmation_phrase_mismatch" in body["failure_reason"]
    assert calls == []


@pytest.mark.asyncio
async def test_controlled_push_blocks_divergent_confirmation_fields(
    api_client: AsyncClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _, _, _, _, delivery, remote_pr = await _create_validated_remote_pr(api_client, tmp_path, monkeypatch)
    calls: list[list[str]] = []
    monkeypatch.setattr(
        git_delivery_routes.git_delivery_service,
        "_run_push_subprocess",
        lambda repo_root, args: calls.append(args) or ControlledPushProcessResult(returncode=0, stdout="", stderr=""),
    )

    response = await api_client.post(
        f"/remote-prs/{remote_pr['id']}/push",
        json=_push_payload(
            remote_pr,
            delivery,
            expected_commit_sha="f" * 40,
            expected_source_branch="forgedesk/other",
            expected_target_branch="develop",
            expected_remote_name="upstream",
        ),
    )

    assert response.status_code == 201, response.text
    body = response.json()
    assert body["status"] == "push_blocked"
    assert body["push_performed"] is False
    assert "commit_confirmation_mismatch" in body["failure_reason"]
    assert "source_branch_confirmation_mismatch" in body["failure_reason"]
    assert "target_branch_confirmation_mismatch" in body["failure_reason"]
    assert "remote_name_confirmation_mismatch" in body["failure_reason"]
    assert calls == []


@pytest.mark.asyncio
async def test_controlled_push_blocks_missing_and_stale_remote_validation(
    api_client: AsyncClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    memory_db_session,
) -> None:
    monkeypatch.setenv("GITHUB_TOKEN", "fake-token-not-validated")
    _, project, _, _, delivery = await _create_basic_git_delivery(api_client, tmp_path, monkeypatch)
    _configure_remote(project)
    await api_client.post(
        f"/git-deliveries/{delivery['id']}/local-checks",
        json={"check_name": "git_delivery_scope_intact"},
    )
    monkeypatch.setattr(
        git_delivery_routes.git_delivery_service,
        "remote_provider",
        FakeRemotePrProvider(_remote_validation_result()),
    )
    prepare_response = await api_client.post(
        f"/git-deliveries/{delivery['id']}/remote-prs/prepare",
        json={"remote_name": "origin", "target_branch": "main"},
    )
    remote_pr = prepare_response.json()
    missing_response = await api_client.post(
        f"/remote-prs/{remote_pr['id']}/push",
        json=_push_payload(remote_pr, delivery),
    )

    await api_client.post(
        f"/git-deliveries/{delivery['id']}/remote-prs/validate-remote",
        json={"remote_name": "origin", "target_branch": "main"},
    )
    result = await memory_db_session.execute(
        select(RemotePullRequest).where(RemotePullRequest.id == UUID(remote_pr["id"]))
    )
    stored_remote_pr = result.scalars().all()[0]
    stored_remote_pr.remote_validation_checked_at = datetime.now(timezone.utc) - timedelta(hours=2)
    stale_response = await api_client.post(
        f"/remote-prs/{remote_pr['id']}/push",
        json=_push_payload(remote_pr, delivery),
    )

    assert missing_response.status_code == 201, missing_response.text
    assert "remote_validation_missing" in missing_response.json()["failure_reason"]
    assert stale_response.status_code == 201, stale_response.text
    assert "remote_validation_stale" in stale_response.json()["failure_reason"]
    assert stale_response.json()["push_performed"] is False


@pytest.mark.asyncio
async def test_controlled_push_blocks_unknown_permission_and_source_branch_conflict(
    api_client: AsyncClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _, _, _, _, unknown_delivery, unknown_remote_pr = await _create_validated_remote_pr(
        api_client,
        tmp_path,
        monkeypatch,
        validation_result=_remote_validation_result(
            status="blocked",
            blockers=["remote_permission_unknown_without_mutation"],
            permission_validated=False,
            permission_status="unknown_without_mutation",
        ),
    )
    unknown_response = await api_client.post(
        f"/remote-prs/{unknown_remote_pr['id']}/push",
        json=_push_payload(unknown_remote_pr, unknown_delivery),
    )

    _, _, _, _, conflict_delivery, conflict_remote_pr = await _create_validated_remote_pr(
        api_client,
        tmp_path,
        monkeypatch,
        validation_result=_remote_validation_result(
            status="blocked",
            blockers=["source_branch_already_exists"],
            source_exists=True,
        ),
    )
    conflict_response = await api_client.post(
        f"/remote-prs/{conflict_remote_pr['id']}/push",
        json=_push_payload(conflict_remote_pr, conflict_delivery),
    )

    assert unknown_response.status_code == 201, unknown_response.text
    assert "remote_permission_unknown_without_mutation" in unknown_response.json()["failure_reason"]
    assert unknown_response.json()["push_performed"] is False
    assert conflict_response.status_code == 201, conflict_response.text
    assert "source_branch_already_exists" in conflict_response.json()["failure_reason"]
    assert conflict_response.json()["push_performed"] is False


@pytest.mark.asyncio
async def test_controlled_push_blocks_manual_cleanup_review_check_staleness_and_scope_failures(
    api_client: AsyncClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    memory_db_session,
) -> None:
    task, _, proposal, _, delivery, remote_pr = await _create_validated_remote_pr(api_client, tmp_path, monkeypatch)
    stored_delivery = await memory_db_session.get(GitDelivery, UUID(delivery["id"]))
    stored_delivery.delivery_metadata["manual_cleanup_required"] = True
    stored_delivery.changed_paths = []
    reviews_result = await memory_db_session.execute(
        select(PatchReview).where(PatchReview.patch_proposal_id == UUID(proposal["id"]))
    )
    reviews_result.scalars().all()[0].decision = "blocked"
    checks_result = await memory_db_session.execute(
        select(LocalCheckRun).where(LocalCheckRun.git_delivery_id == UUID(delivery["id"]))
    )
    checks_result.scalars().all()[0].status = "failed"
    briefing = (await api_client.get(f"/tasks/{task['id']}/briefing")).json()
    await api_client.put(
        f"/tasks/{task['id']}/briefing",
        json={
            **{key: briefing[key] for key in (
                "objective",
                "included_scope",
                "excluded_scope",
                "affected_users",
                "expected_flow",
                "rules_and_exceptions",
                "integrations",
                "acceptance_criteria",
                "open_questions",
                "assumptions",
                "risks",
                "status",
            )},
            "objective": "Contexto alterado antes do push remoto.",
        },
    )

    response = await api_client.post(
        f"/remote-prs/{remote_pr['id']}/push",
        json=_push_payload(remote_pr, delivery),
    )

    assert response.status_code == 201, response.text
    failure_reason = response.json()["failure_reason"]
    assert "manual_cleanup_required" in failure_reason
    assert "approved_review_missing" in failure_reason
    assert "local_checks_failed" in failure_reason
    assert "context_stale" in failure_reason
    assert "commit_paths_outside_delivery_scope" in failure_reason
    assert response.json()["push_performed"] is False


@pytest.mark.asyncio
async def test_controlled_push_blocks_delivery_scope_diverging_from_patch_application(
    api_client: AsyncClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    memory_db_session,
) -> None:
    _, _, _, application, delivery, remote_pr = await _create_validated_remote_pr(api_client, tmp_path, monkeypatch)
    stored_application = await memory_db_session.get(PatchApplication, UUID(application["id"]))
    stored_application.changed_paths = []
    calls: list[list[str]] = []
    monkeypatch.setattr(
        git_delivery_routes.git_delivery_service,
        "_run_push_subprocess",
        lambda repo_root, args: calls.append(args) or ControlledPushProcessResult(returncode=0, stdout="", stderr=""),
    )

    response = await api_client.post(
        f"/remote-prs/{remote_pr['id']}/push",
        json=_push_payload(remote_pr, delivery),
    )

    assert response.status_code == 201, response.text
    body = response.json()
    assert body["status"] == "push_blocked"
    assert "changed_paths_exceed_application_scope" in body["failure_reason"]
    assert body["push_performed"] is False
    assert calls == []


@pytest.mark.asyncio
async def test_controlled_push_executes_single_safe_refspec_without_pr_merge_deploy_or_token_leak(
    api_client: AsyncClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    memory_db_session,
) -> None:
    _, _, _, _, delivery, remote_pr = await _create_validated_remote_pr(api_client, tmp_path, monkeypatch)
    calls: list[tuple[Path, list[str]]] = []

    def fake_push(repo_root: Path, args: list[str]) -> ControlledPushProcessResult:
        calls.append((repo_root, args))
        assert args[:3] == ["git", "push", "--porcelain"]
        assert len(args) == 5
        assert "--force" not in args
        assert "--force-with-lease" not in args
        assert "--tags" not in args
        assert "--all" not in args
        assert "--mirror" not in args
        assert args[3] == "origin"
        assert args[4] == f"refs/heads/{delivery['branch_name']}:refs/heads/{delivery['branch_name']}"
        return ControlledPushProcessResult(returncode=0, stdout="pushed super-secret-token-not-returned", stderr="")

    monkeypatch.setattr(git_delivery_routes.git_delivery_service, "_run_push_subprocess", fake_push)

    response = await api_client.post(
        f"/remote-prs/{remote_pr['id']}/push",
        json=_push_payload(remote_pr, delivery),
    )
    result = await memory_db_session.execute(
        select(RemotePullRequest).where(RemotePullRequest.id == UUID(remote_pr["id"]))
    )
    stored_remote_pr = result.scalars().all()[0]
    artifact = await memory_db_session.get(ExecutionArtifact, stored_remote_pr.push_artifact_id)
    artifact_text = Path(artifact.path).read_text(encoding="utf-8")

    assert response.status_code == 201, response.text
    assert "super-secret-token-not-returned" not in response.text
    assert "super-secret-token-not-returned" not in artifact_text
    body = response.json()
    assert body["status"] == "pushed"
    assert body["push_status"] == "pushed"
    assert body["push_performed"] is True
    assert body["pushed_at"] is not None
    assert body["remote_branch"] == delivery["branch_name"]
    assert body["remote_commit_sha"] == delivery["commit_sha"]
    assert body["remote_branch_residual"] is False
    assert body["pr_created"] is False
    assert body["pr_url"] is None
    assert body["remote_pr_id"] is None
    assert body["pushes"] is True
    assert body["creates_remote_pr"] is False
    assert body["deploys"] is False
    assert body["uses_shell"] is False
    assert body["mutates_remote"] is True
    assert body["push_artifact"]["kind"] == "remote_pr_push_report"
    assert body["push_artifact"]["metadata"]["contains_secrets"] is False
    assert len(calls) == 1
    assert stored_remote_pr.pr_created is False


@pytest.mark.asyncio
async def test_controlled_push_records_timeout_as_uncertain_manual_cleanup(
    api_client: AsyncClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _, _, _, _, delivery, remote_pr = await _create_validated_remote_pr(api_client, tmp_path, monkeypatch)

    def timeout_push(repo_root: Path, args: list[str]) -> ControlledPushProcessResult:
        raise subprocess.TimeoutExpired(cmd=args, timeout=30, output="maybe", stderr="timeout")

    monkeypatch.setattr(git_delivery_routes.git_delivery_service, "_run_push_subprocess", timeout_push)

    response = await api_client.post(
        f"/remote-prs/{remote_pr['id']}/push",
        json=_push_payload(remote_pr, delivery),
    )

    assert response.status_code == 201, response.text
    body = response.json()
    assert body["status"] == "push_uncertain"
    assert body["push_performed"] is False
    assert body["failure_stage"] == "push_timeout"
    assert body["manual_cleanup_required"] is True
    assert body["remote_branch_residual"] is True
    assert body["pr_created"] is False


@pytest.mark.asyncio
async def test_controlled_push_records_residual_branch_on_uncertain_failure(
    api_client: AsyncClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _, _, _, _, delivery, remote_pr = await _create_validated_remote_pr(api_client, tmp_path, monkeypatch)

    monkeypatch.setattr(
        git_delivery_routes.git_delivery_service,
        "_run_push_subprocess",
        lambda repo_root, args: ControlledPushProcessResult(
            returncode=1,
            stdout="* [new branch]      branch -> branch",
            stderr="remote rejected",
        ),
    )

    response = await api_client.post(
        f"/remote-prs/{remote_pr['id']}/push",
        json=_push_payload(remote_pr, delivery),
    )

    assert response.status_code == 201, response.text
    body = response.json()
    assert body["status"] == "push_uncertain"
    assert body["push_performed"] is False
    assert body["failure_stage"] == "push_rejected"
    assert body["manual_cleanup_required"] is True
    assert body["remote_branch_residual"] is True
    assert body["remote_branch"] == delivery["branch_name"]
    assert body["pr_created"] is False


@pytest.mark.asyncio
async def test_remote_pr_creation_blocks_without_successful_push_and_explicit_confirmation(
    api_client: AsyncClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _, _, _, _, delivery, remote_pr = await _create_validated_remote_pr(api_client, tmp_path, monkeypatch)
    fake_provider = FakeRemotePrProvider(_remote_validation_result())
    monkeypatch.setattr(git_delivery_routes.git_delivery_service, "remote_provider", fake_provider)

    response = await api_client.post(
        f"/remote-prs/{remote_pr['id']}/create-pr",
        json={
            **_create_pr_payload(
                {
                    **remote_pr,
                    "remote_branch": delivery["branch_name"],
                    "remote_commit_sha": delivery["commit_sha"],
                    "provider": "github",
                },
                delivery,
            ),
            "confirm_remote_pr_creation": False,
            "confirmation_phrase": "create pr",
        },
    )

    assert response.status_code == 201, response.text
    body = response.json()
    assert body["status"] == "pr_creation_blocked"
    assert body["pr_created"] is False
    assert "remote_pr_push_missing" in body["failure_reason"]
    assert "remote_pr_push_status_not_pushed" in body["failure_reason"]
    assert "confirm_remote_pr_creation_required" in body["failure_reason"]
    assert "confirmation_phrase_mismatch" in body["failure_reason"]
    assert fake_provider.creation_calls == []


@pytest.mark.asyncio
async def test_remote_pr_creation_blocks_invalid_push_remote_branch_target_cleanup_and_staleness(
    api_client: AsyncClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    memory_db_session,
) -> None:
    _, _, _, _, delivery, pushed_remote_pr, fake_provider = await _create_pushed_remote_pr(
        api_client,
        tmp_path,
        monkeypatch,
    )
    stored_remote_pr = await memory_db_session.get(RemotePullRequest, UUID(pushed_remote_pr["id"]))
    stored_remote_pr.push_status = "push_failed"
    stored_remote_pr.remote_branch = None
    stored_remote_pr.remote_commit_sha = "f" * 40
    stored_remote_pr.target_branch = None
    stored_remote_pr.manual_cleanup_required = True
    stored_remote_pr.remote_validation_checked_at = datetime.now(timezone.utc) - timedelta(hours=2)

    response = await api_client.post(
        f"/remote-prs/{pushed_remote_pr['id']}/create-pr",
        json=_create_pr_payload(
            {
                **pushed_remote_pr,
                "remote_branch": delivery["branch_name"],
                "remote_commit_sha": "f" * 40,
                "target_branch": "main",
            },
            delivery,
            expected_remote_commit_sha="f" * 40,
        ),
    )

    assert response.status_code == 201, response.text
    failure_reason = response.json()["failure_reason"]
    assert "remote_pr_push_status_not_pushed" in failure_reason
    assert "remote_branch_missing" in failure_reason
    assert "remote_commit_does_not_match_delivery" in failure_reason
    assert "target_branch_missing" in failure_reason
    assert "manual_cleanup_required" in failure_reason
    assert "remote_validation_stale" in failure_reason
    assert fake_provider.creation_calls == []


@pytest.mark.asyncio
async def test_remote_pr_creation_blocks_review_and_local_check_regressions_before_provider_call(
    api_client: AsyncClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    memory_db_session,
) -> None:
    _, _, proposal, _, delivery, pushed_remote_pr, fake_provider = await _create_pushed_remote_pr(
        api_client,
        tmp_path,
        monkeypatch,
    )
    reviews_result = await memory_db_session.execute(
        select(PatchReview).where(PatchReview.patch_proposal_id == UUID(proposal["id"]))
    )
    reviews_result.scalars().all()[0].decision = "blocked"
    checks_result = await memory_db_session.execute(
        select(LocalCheckRun).where(LocalCheckRun.git_delivery_id == UUID(delivery["id"]))
    )
    checks_result.scalars().all()[0].status = "failed"

    response = await api_client.post(
        f"/remote-prs/{pushed_remote_pr['id']}/create-pr",
        json=_create_pr_payload(pushed_remote_pr, delivery),
    )

    assert response.status_code == 201, response.text
    failure_reason = response.json()["failure_reason"]
    assert "approved_review_missing" in failure_reason
    assert "local_checks_failed" in failure_reason
    assert fake_provider.creation_calls == []


@pytest.mark.asyncio
async def test_remote_pr_creation_creates_pr_with_fake_provider_without_merge_deploy_shell_cli_or_token_leak(
    api_client: AsyncClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    memory_db_session,
) -> None:
    _, _, _, _, delivery, pushed_remote_pr, fake_provider = await _create_pushed_remote_pr(
        api_client,
        tmp_path,
        monkeypatch,
    )

    response = await api_client.post(
        f"/remote-prs/{pushed_remote_pr['id']}/create-pr",
        json=_create_pr_payload(
            pushed_remote_pr,
            delivery,
            body="Created without leaking super-secret-token-not-returned.",
        ),
    )
    stored_remote_pr = await memory_db_session.get(RemotePullRequest, UUID(pushed_remote_pr["id"]))
    artifact = await memory_db_session.get(ExecutionArtifact, stored_remote_pr.pr_body_artifact_id)
    artifact_text = Path(artifact.path).read_text(encoding="utf-8")

    assert response.status_code == 201, response.text
    assert "super-secret-token-not-returned" not in response.text
    assert "super-secret-token-not-returned" not in artifact_text
    body = response.json()
    assert body["status"] == "pr_created"
    assert body["pr_creation_status"] == "created"
    assert body["pr_created"] is True
    assert body["pr_created_at"] is not None
    assert body["provider"] == "github"
    assert body["pr_url"] == "https://github.com/example/forgedesk/pull/42"
    assert body["pr_number"] == 42
    assert body["remote_pr_id"] == "987654321"
    assert body["pr_title"] == "ForgeDesk governed delivery"
    assert body["pr_body_artifact"]["kind"] == "remote_pr_creation_report"
    assert body["pr_body_artifact"]["metadata"]["contains_secrets"] is False
    assert body["pushes"] is False
    assert body["creates_remote_pr"] is True
    assert body["deploys"] is False
    assert body["uses_shell"] is False
    assert body["metadata"]["uses_cli"] is False
    assert body["metadata"]["pr_creation_report"]["checks"]["uses_cli"] is False
    assert body["metadata"]["pr_creation_report"]["checks"]["uses_shell"] is False
    assert len(fake_provider.creation_calls) == 1
    assert fake_provider.creation_calls[0]["credential_value"] == "super-secret-token-not-returned"


@pytest.mark.asyncio
async def test_remote_pr_creation_handles_existing_ambiguous_and_failed_provider_results(
    api_client: AsyncClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _, _, _, _, existing_delivery, existing_remote_pr, _ = await _create_pushed_remote_pr(
        api_client,
        tmp_path,
        monkeypatch,
        creation_result=_remote_pr_creation_result(
            status="already_exists",
            pr_url="https://github.com/example/forgedesk/pull/7",
            pr_number=7,
            remote_pr_id="777",
            created_by_forgedesk=False,
            warnings=["remote_pr_already_exists"],
        ),
    )
    existing_response = await api_client.post(
        f"/remote-prs/{existing_remote_pr['id']}/create-pr",
        json=_create_pr_payload(existing_remote_pr, existing_delivery),
    )

    _, _, _, _, ambiguous_delivery, ambiguous_remote_pr, _ = await _create_pushed_remote_pr(
        api_client,
        tmp_path,
        monkeypatch,
        creation_result=_remote_pr_creation_result(
            status="uncertain",
            pr_created=False,
            pr_url=None,
            pr_number=None,
            remote_pr_id=None,
            blockers=["remote_pr_response_ambiguous"],
            failure_stage="provider_response",
            failure_reason="ambiguous response with super-secret-token-not-returned",
        ),
    )
    ambiguous_response = await api_client.post(
        f"/remote-prs/{ambiguous_remote_pr['id']}/create-pr",
        json=_create_pr_payload(ambiguous_remote_pr, ambiguous_delivery),
    )

    _, _, _, _, failed_delivery, failed_remote_pr, _ = await _create_pushed_remote_pr(
        api_client,
        tmp_path,
        monkeypatch,
        creation_result=_remote_pr_creation_result(
            status="failed",
            pr_created=False,
            pr_url=None,
            pr_number=None,
            remote_pr_id=None,
            blockers=["remote_pr_create_failed"],
            failure_stage="create_pr",
            failure_reason="provider failed with super-secret-token-not-returned",
        ),
    )
    failed_response = await api_client.post(
        f"/remote-prs/{failed_remote_pr['id']}/create-pr",
        json=_create_pr_payload(failed_remote_pr, failed_delivery),
    )

    assert existing_response.status_code == 201, existing_response.text
    assert existing_response.json()["status"] == "pr_already_exists"
    assert existing_response.json()["pr_created"] is True
    assert existing_response.json()["pr_number"] == 7
    assert existing_response.json()["metadata"]["pr_creation_report"]["created_by_forgedesk"] is False
    assert ambiguous_response.status_code == 201, ambiguous_response.text
    assert ambiguous_response.json()["status"] == "pr_creation_uncertain"
    assert ambiguous_response.json()["manual_cleanup_required"] is True
    assert "super-secret-token-not-returned" not in ambiguous_response.text
    assert failed_response.status_code == 201, failed_response.text
    assert failed_response.json()["status"] == "pr_creation_failed"
    assert failed_response.json()["failure_stage"] == "create_pr"
    assert failed_response.json()["pr_body_artifact"]["kind"] == "remote_pr_creation_report"
    assert "super-secret-token-not-returned" not in failed_response.text


@pytest.mark.asyncio
async def test_remote_pr_status_refresh_blocks_without_created_pr_and_does_not_call_provider(
    api_client: AsyncClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _, _, _, _, delivery, remote_pr = await _create_validated_remote_pr(api_client, tmp_path, monkeypatch)
    fake_provider = FakeRemotePrProvider(_remote_validation_result())
    monkeypatch.setattr(git_delivery_routes.git_delivery_service, "remote_provider", fake_provider)

    response = await api_client.post(
        f"/remote-prs/{remote_pr['id']}/refresh-status",
        json={},
    )

    assert response.status_code == 201, response.text
    body = response.json()
    assert body["pr_created"] is False
    assert body["mutates_remote"] is False
    assert "remote_pr_not_created" in body["failure_reason"]
    assert "remote_pr_number_missing" in body["failure_reason"]
    assert fake_provider.status_calls == []
    assert delivery["creates_remote_pr"] is False


@pytest.mark.asyncio
async def test_remote_pr_status_refresh_reads_remote_state_reviews_and_checks_without_mutation(
    api_client: AsyncClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _, _, _, _, delivery, pushed_remote_pr, fake_provider = await _create_pushed_remote_pr(
        api_client,
        tmp_path,
        monkeypatch,
    )
    create_response = await api_client.post(
        f"/remote-prs/{pushed_remote_pr['id']}/create-pr",
        json=_create_pr_payload(pushed_remote_pr, delivery),
    )
    created_remote_pr = create_response.json()
    fake_provider.status_result = _remote_pr_status_result(
        pr_number=created_remote_pr["pr_number"],
        remote_pr_id=created_remote_pr["remote_pr_id"],
        pr_remote_state="merged",
        pr_merged=True,
        pr_review_status="approved",
        pr_checks_status="success",
    )

    response = await api_client.post(
        f"/remote-prs/{created_remote_pr['id']}/refresh-status",
        json={"source_metadata": {"test": "status-refresh"}},
    )

    assert response.status_code == 201, response.text
    body = response.json()
    assert body["pr_created"] is True
    assert body["pr_remote_state"] == "merged"
    assert body["pr_merged"] is True
    assert body["pr_review_status"] == "approved"
    assert body["pr_checks_status"] == "success"
    assert body["pr_status_checked_at"] is not None
    assert body["pr_status_snapshot"]["refresh_status"] == "refreshed"
    assert body["mutates_remote"] is False
    assert body["pushes"] is False
    assert body["creates_remote_pr"] is False
    assert body["deploys"] is False
    assert body["uses_shell"] is False
    assert body["metadata"]["uses_cli"] is False
    assert len(fake_provider.status_calls) == 1
    assert fake_provider.status_calls[0]["credential_value"] == "super-secret-token-not-returned"


@pytest.mark.asyncio
async def test_remote_pr_merge_readiness_is_read_only_and_exposes_governed_preflight(
    api_client: AsyncClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _, _, _, _, delivery, pushed_remote_pr, fake_provider = await _create_pushed_remote_pr(
        api_client,
        tmp_path,
        monkeypatch,
    )
    create_response = await api_client.post(
        f"/remote-prs/{pushed_remote_pr['id']}/create-pr",
        json=_create_pr_payload(pushed_remote_pr, delivery),
    )
    created_remote_pr = create_response.json()
    fake_provider.status_result = _remote_pr_status_result(
        pr_number=created_remote_pr["pr_number"],
        remote_pr_id=created_remote_pr["remote_pr_id"],
        pr_remote_state="open",
        pr_merged=False,
        pr_review_status="approved",
        pr_checks_status="success",
        head_sha=created_remote_pr["remote_commit_sha"],
        head_ref=created_remote_pr["source_branch"],
        base_ref=created_remote_pr["target_branch"],
    )
    status_response = await api_client.post(f"/remote-prs/{created_remote_pr['id']}/refresh-status", json={})
    readiness_response = await api_client.get(f"/remote-prs/{created_remote_pr['id']}/merge-readiness")

    assert status_response.status_code == 201, status_response.text
    assert readiness_response.status_code == 200, readiness_response.text
    body = readiness_response.json()
    assert body["policy_version"] == "remote-pr-merge-governance-beta-v1"
    assert body["status"] == "merge_ready"
    assert body["merge_enabled"] is True
    assert body["merge_action_available"] is True
    assert body["deploy_enabled"] is False
    assert body["calls_remote"] is False
    assert body["mutates_remote"] is False
    assert body["uses_shell"] is False
    assert body["uses_cli"] is False
    assert body["pushes"] is False
    assert body["creates_remote_pr"] is False
    assert body["pr_review_status"] == "approved"
    assert body["pr_checks_status"] == "success"
    assert body["blockers"] == []
    assert body["required_checks"] == ["combined_status_success"]
    assert body["required_reviews"] == ["approved_review"]
    assert body["expected_head_sha"] == created_remote_pr["remote_commit_sha"]
    assert body["default_merge_method"] == "squash"
    assert body["confirmation_required"] is True
    assert body["checks"]["merge_mutation_supported"] is True
    assert body["checks"]["deploy_supported"] is False


@pytest.mark.asyncio
async def test_remote_pr_governed_merge_blocks_preconditions_and_confirmation(
    api_client: AsyncClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    memory_db_session,
) -> None:
    _, _, _, _, delivery, uncreated_remote_pr = await _create_validated_remote_pr(api_client, tmp_path, monkeypatch)
    uncreated_response = await api_client.post(
        f"/remote-prs/{uncreated_remote_pr['id']}/merge",
        json={
            "confirm_remote_merge": True,
            "expected_remote_pr_id": uncreated_remote_pr["id"],
            "expected_pr_number": 1,
            "expected_source_branch": delivery["branch_name"],
            "expected_target_branch": uncreated_remote_pr["target_branch"],
            "expected_head_sha": delivery["commit_sha"],
            "expected_merge_method": "squash",
            "confirmation_phrase": "wrong",
        },
    )

    _, _, _, _, _, ready_remote_pr, fake_provider = await _create_merge_ready_remote_pr(api_client, tmp_path, monkeypatch)
    stored = await memory_db_session.get(RemotePullRequest, UUID(ready_remote_pr["id"]))
    stored.manual_cleanup_required = True
    await memory_db_session.commit()
    cleanup_response = await api_client.post(
        f"/remote-prs/{ready_remote_pr['id']}/merge",
        json=_merge_payload(ready_remote_pr),
    )
    stored.manual_cleanup_required = False
    stored.pr_checks_status = "pending"
    await memory_db_session.commit()
    checks_response = await api_client.post(
        f"/remote-prs/{ready_remote_pr['id']}/merge",
        json=_merge_payload(ready_remote_pr),
    )
    stored.pr_checks_status = "success"
    stored.pr_review_status = "commented"
    await memory_db_session.commit()
    reviews_response = await api_client.post(
        f"/remote-prs/{ready_remote_pr['id']}/merge",
        json=_merge_payload(ready_remote_pr),
    )
    stored.pr_review_status = "approved"
    stored.pr_remote_state = "closed"
    await memory_db_session.commit()
    closed_response = await api_client.post(
        f"/remote-prs/{ready_remote_pr['id']}/merge",
        json=_merge_payload(ready_remote_pr),
    )
    stored.pr_remote_state = "open"
    stored.pr_status_snapshot = {**(stored.pr_status_snapshot or {}), "checks": {**((stored.pr_status_snapshot or {}).get("checks") or {}), "mergeable": None}}
    await memory_db_session.commit()
    mergeability_response = await api_client.post(
        f"/remote-prs/{ready_remote_pr['id']}/merge",
        json=_merge_payload(ready_remote_pr),
    )
    stored.pr_status_snapshot = {**(stored.pr_status_snapshot or {}), "checks": {**((stored.pr_status_snapshot or {}).get("checks") or {}), "mergeable": True}}
    stored.pr_status_checked_at = datetime.now(timezone.utc) - timedelta(seconds=REMOTE_PR_VALIDATION_MAX_AGE_SECONDS + 10)
    await memory_db_session.commit()
    stale_response = await api_client.post(
        f"/remote-prs/{ready_remote_pr['id']}/merge",
        json=_merge_payload(ready_remote_pr),
    )
    stored.pr_status_checked_at = datetime.now(timezone.utc)
    await memory_db_session.commit()
    confirmation_response = await api_client.post(
        f"/remote-prs/{ready_remote_pr['id']}/merge",
        json=_merge_payload(
            ready_remote_pr,
            confirm_remote_merge=False,
            expected_head_sha="0" * 40,
            confirmation_phrase="wrong",
        ),
    )

    assert uncreated_response.status_code == 409, uncreated_response.text
    assert "remote_pr_not_created" in uncreated_response.text
    assert cleanup_response.status_code == 409, cleanup_response.text
    assert "manual_cleanup_required" in cleanup_response.text
    assert checks_response.status_code == 409, checks_response.text
    assert "remote_pr_checks_not_success" in checks_response.text
    assert reviews_response.status_code == 409, reviews_response.text
    assert "remote_pr_review_not_approved" in reviews_response.text
    assert closed_response.status_code == 409, closed_response.text
    assert "remote_pr_not_open" in closed_response.text
    assert mergeability_response.status_code == 409, mergeability_response.text
    assert "remote_pr_mergeability_unknown" in mergeability_response.text
    assert stale_response.status_code == 409, stale_response.text
    assert "remote_pr_status_stale" in stale_response.text
    assert confirmation_response.status_code == 409, confirmation_response.text
    assert "confirm_remote_merge_required" in confirmation_response.text
    assert "head_sha_confirmation_mismatch" in confirmation_response.text
    assert fake_provider.merge_calls == []
    refreshed = await memory_db_session.get(RemotePullRequest, UUID(ready_remote_pr["id"]))
    assert refreshed.merge_status == "merge_blocked"
    assert refreshed.remote_pr_metadata["remote_pr_merge_report"]["merge_status"] == "merge_blocked"


@pytest.mark.asyncio
async def test_remote_pr_governed_merge_with_fake_provider_without_deploy_shell_cli_or_token_leak(
    api_client: AsyncClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _, _, _, _, _, ready_remote_pr, fake_provider = await _create_merge_ready_remote_pr(api_client, tmp_path, monkeypatch)
    fake_provider.merge_result = _remote_pr_merge_result(
        pr_number=ready_remote_pr["pr_number"],
        remote_pr_id=ready_remote_pr["remote_pr_id"],
        merge_commit_sha="c" * 40,
    )

    response = await api_client.post(
        f"/remote-prs/{ready_remote_pr['id']}/merge",
        json=_merge_payload(ready_remote_pr),
    )

    assert response.status_code == 201, response.text
    body = response.json()
    assert body["status"] == "merged"
    assert body["merge_status"] == "merged"
    assert body["merge_method"] == "squash"
    assert body["merge_commit_sha"] == "c" * 40
    assert body["merged_at"] is not None
    assert body["merge_artifact"]["kind"] == "remote_pr_merge_report"
    assert body["calls_remote"] is True
    assert body["mutates_remote"] is True
    assert body["uses_shell"] is False
    assert body["uses_cli"] is False
    assert body["pushes"] is False
    assert body["creates_remote_pr"] is False
    assert body["deploys"] is False
    assert len(fake_provider.merge_calls) == 1
    assert fake_provider.merge_calls[0]["merge_method"] == "squash"
    assert fake_provider.merge_calls[0]["credential_value"] == "super-secret-token-not-returned"
    artifact_text = Path(body["merge_artifact"]["path"]).read_text(encoding="utf-8")
    assert "super-secret-token-not-returned" not in response.text
    assert "super-secret-token-not-returned" not in artifact_text


@pytest.mark.asyncio
async def test_remote_pr_governed_merge_records_ambiguous_provider_failure_without_token_leak(
    api_client: AsyncClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    memory_db_session,
) -> None:
    _, _, _, _, _, ready_remote_pr, fake_provider = await _create_merge_ready_remote_pr(api_client, tmp_path, monkeypatch)
    fake_provider.merge_result = _remote_pr_merge_result(
        status="merge_uncertain",
        pr_number=ready_remote_pr["pr_number"],
        remote_pr_id=ready_remote_pr["remote_pr_id"],
        merge_commit_sha=None,
        blockers=["remote_pr_merge_response_ambiguous"],
        failure_stage="remote_merge_response",
        failure_reason="ambiguous response with super-secret-token-not-returned",
    )

    response = await api_client.post(
        f"/remote-prs/{ready_remote_pr['id']}/merge",
        json=_merge_payload(ready_remote_pr),
    )

    assert response.status_code == 409, response.text
    assert "super-secret-token-not-returned" not in response.text
    stored = await memory_db_session.get(RemotePullRequest, UUID(ready_remote_pr["id"]))
    assert stored.merge_status == "merge_uncertain"
    assert stored.manual_cleanup_required is True
    assert stored.merge_artifact_id is not None
    assert "super-secret-token-not-returned" not in json.dumps(stored.merge_snapshot)


@pytest.mark.asyncio
async def test_remote_pr_status_refresh_sanitizes_provider_failures_without_token_leak(
    api_client: AsyncClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _, _, _, _, delivery, pushed_remote_pr, fake_provider = await _create_pushed_remote_pr(
        api_client,
        tmp_path,
        monkeypatch,
    )
    create_response = await api_client.post(
        f"/remote-prs/{pushed_remote_pr['id']}/create-pr",
        json=_create_pr_payload(pushed_remote_pr, delivery),
    )
    created_remote_pr = create_response.json()
    fake_provider.status_result = _remote_pr_status_result(
        status="failed",
        pr_url=None,
        pr_number=None,
        remote_pr_id=None,
        pr_remote_state=None,
        pr_review_status=None,
        pr_checks_status=None,
        blockers=["remote_pr_status_refresh_failed"],
        failure_stage="pull_request_lookup",
        failure_reason="status failed with super-secret-token-not-returned",
    )

    response = await api_client.post(
        f"/remote-prs/{created_remote_pr['id']}/refresh-status",
        json={},
    )

    assert response.status_code == 201, response.text
    body = response.json()
    assert body["failure_stage"] == "pull_request_lookup"
    assert body["failure_reason"] == "status failed with <redacted>"
    assert body["pr_status_snapshot"]["failure_reason"] == "status failed with <redacted>"
    assert "super-secret-token-not-returned" not in response.text
    assert body["mutates_remote"] is False


@pytest.mark.asyncio
async def test_remote_pr_reconcile_remote_detects_residual_branch_read_only(
    api_client: AsyncClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    memory_db_session,
) -> None:
    _, _, _, _, _, pushed_remote_pr, fake_provider = await _create_pushed_remote_pr(
        api_client,
        tmp_path,
        monkeypatch,
    )
    remote_pr = await memory_db_session.get(RemotePullRequest, UUID(pushed_remote_pr["id"]))
    remote_pr.manual_cleanup_required = True
    remote_pr.remote_branch_residual = True
    remote_pr.status = "manual_cleanup_required"
    await memory_db_session.commit()
    fake_provider.branch_result = _remote_branch_inspection_result(
        remote_branch=pushed_remote_pr["remote_branch"],
        remote_commit_sha=pushed_remote_pr["remote_commit_sha"],
    )

    response = await api_client.post(
        f"/remote-prs/{pushed_remote_pr['id']}/reconcile-remote",
        json={"source_metadata": {"test": "reconcile"}},
    )

    assert response.status_code == 201, response.text
    body = response.json()
    assert body["reconciliation_status"] == "remote_branch_residual"
    assert body["reconciliation_remote_branch_exists"] is True
    assert body["manual_cleanup_required"] is True
    assert body["remote_branch_residual"] is True
    assert body["calls_remote"] is True
    assert body["mutates_remote"] is False
    assert body["pushes"] is False
    assert body["creates_remote_pr"] is False
    assert body["deploys"] is False
    assert body["uses_shell"] is False
    assert body["metadata"]["uses_cli"] is False
    assert body["metadata"]["remote_pr_reconciliation_report"]["mutates_remote"] is False
    assert len(fake_provider.branch_calls) == 1
    assert fake_provider.branch_calls[0]["credential_value"] == "super-secret-token-not-returned"
    assert "super-secret-token-not-returned" not in response.text


@pytest.mark.asyncio
async def test_remote_pr_manual_cleanup_resolution_requires_explicit_confirmation(
    api_client: AsyncClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    memory_db_session,
) -> None:
    _, _, _, _, _, pushed_remote_pr, _ = await _create_pushed_remote_pr(api_client, tmp_path, monkeypatch)
    remote_pr = await memory_db_session.get(RemotePullRequest, UUID(pushed_remote_pr["id"]))
    remote_pr.manual_cleanup_required = True
    remote_pr.remote_branch_residual = True
    remote_pr.status = "manual_cleanup_required"
    await memory_db_session.commit()

    response = await api_client.post(
        f"/remote-prs/{pushed_remote_pr['id']}/resolve-manual-cleanup",
        json={
            "confirm_manual_resolution": False,
            "remote_pr_id": pushed_remote_pr["id"],
            "resolution_note": "operator confirmed the remote branch was removed",
            "resolved_by": "test-operator",
            "confirmation_phrase": "wrong phrase",
        },
    )

    assert response.status_code == 409, response.text
    assert "confirm_manual_resolution_required" in response.text
    assert "confirmation_phrase_mismatch" in response.text
    refreshed = await memory_db_session.get(RemotePullRequest, UUID(pushed_remote_pr["id"]))
    assert refreshed.manual_cleanup_required is True
    assert refreshed.reconciliation_status == "blocked"


@pytest.mark.asyncio
async def test_remote_pr_manual_cleanup_resolution_records_local_audit_without_remote_call(
    api_client: AsyncClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    memory_db_session,
) -> None:
    _, _, _, _, _, pushed_remote_pr, fake_provider = await _create_pushed_remote_pr(api_client, tmp_path, monkeypatch)
    remote_pr = await memory_db_session.get(RemotePullRequest, UUID(pushed_remote_pr["id"]))
    remote_pr.manual_cleanup_required = True
    remote_pr.remote_branch_residual = True
    remote_pr.status = "manual_cleanup_required"
    await memory_db_session.commit()

    response = await api_client.post(
        f"/remote-prs/{pushed_remote_pr['id']}/resolve-manual-cleanup",
        json={
            "confirm_manual_resolution": True,
            "remote_pr_id": pushed_remote_pr["id"],
            "resolution_note": "operator confirmed the remote branch was removed in provider",
            "resolved_by": "test-operator",
            "confirmation_phrase": f"resolve remote-pr-cleanup {pushed_remote_pr['id']}",
        },
    )

    assert response.status_code == 201, response.text
    body = response.json()
    assert body["manual_cleanup_required"] is False
    assert body["remote_branch_residual"] is False
    assert body["reconciliation_status"] == "manual_resolved"
    assert body["manual_resolution_note"] == "operator confirmed the remote branch was removed in provider"
    assert body["manual_resolved_by"] == "test-operator"
    assert body["manual_resolved_at"] is not None
    assert body["calls_remote"] is False
    assert body["mutates_remote"] is False
    assert body["uses_shell"] is False
    assert body["pushes"] is False
    assert body["creates_remote_pr"] is False
    assert body["deploys"] is False
    assert fake_provider.branch_calls == []


@pytest.mark.asyncio
async def test_guided_delivery_flow_reports_next_action_without_executing_operations(
    api_client: AsyncClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    task = await _create_execution_ready_task(api_client, tmp_path, monkeypatch)

    response = await api_client.get(f"/tasks/{task['id']}/guided-delivery-flow")

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["flow_stage"] == "default_autonomous_agent"
    assert body["current_stage"] == "default_autonomous_agent"
    assert body["next_action"] == "run_default_autonomous_agent"
    assert body["recommended_step"] == "Run default autonomous agent"
    assert body["task"]["id"] == task["id"]
    assert body["lineage_summary"]["execution_attempts"] == 0
    assert body["lineage_summary"]["autonomous_agent_invocation_count"] == 0
    assert any(action["id"] == "run_default_autonomous_agent" for action in body["available_actions"])
    assert any(action["id"] == "merge_remote_pr" for action in body["blocked_actions"])
    assert any(action["id"] == "deploy" for action in body["blocked_actions"])
    assert any(action["id"] == "free_shell" for action in body["blocked_actions"])
    assert body["remote_actions_enabled"] is False
    assert body["shell_allowed"] is False
    assert body["deploy_allowed"] is False
    assert body["merge_enabled"] is False
    assert body["deploy_enabled"] is False
    assert body["shell_enabled"] is False
    assert body["worker_scheduler_enabled"] is False


@pytest.mark.asyncio
async def test_default_autonomous_agent_endpoint_edits_runs_command_and_updates_guided_flow(
    api_client: AsyncClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    task = await _create_execution_ready_task(api_client, tmp_path, monkeypatch)
    context_response = await api_client.get(f"/tasks/{task['id']}/context")
    assert context_response.status_code == 200, context_response.text
    project_root = Path(context_response.json()["project"]["host_path"])
    (project_root / "test_sample.py").write_text("def test_sample():\n    assert True\n", encoding="utf-8")

    response = await api_client.post(
        f"/tasks/{task['id']}/autonomous-agent/invocations",
        json={
            "read_paths": ["README.md"],
            "file_edits": [{"path": "feature.txt", "content": "implemented\n"}],
            "command": ["python", "-m", "pytest"],
        },
    )

    assert response.status_code == 201, response.text
    body = response.json()
    assert body["status"] == "succeeded"
    assert body["files_read"][0]["path"] == "README.md"
    assert body["files_changed"][0]["path"] == "feature.txt"
    assert body["command_runs"][0]["status"] == "succeeded"
    assert body["command_runs"][0]["uses_shell"] is False
    assert (project_root / "feature.txt").read_text(encoding="utf-8") == "implemented\n"

    flow_response = await api_client.get(f"/tasks/{task['id']}/guided-delivery-flow")
    assert flow_response.status_code == 200, flow_response.text
    flow = flow_response.json()
    assert flow["autonomous_agent_status"] == "succeeded"
    assert flow["autonomous_agent_files_changed"][0]["path"] == "feature.txt"
    assert flow["autonomous_agent_command_runs"][0]["status"] == "succeeded"


@pytest.mark.asyncio
async def test_guided_delivery_flow_reaches_monitoring_after_remote_pr_status_sync(
    api_client: AsyncClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    task, _, _, _, delivery, pushed_remote_pr, fake_provider = await _create_pushed_remote_pr(
        api_client,
        tmp_path,
        monkeypatch,
    )
    create_response = await api_client.post(
        f"/remote-prs/{pushed_remote_pr['id']}/create-pr",
        json=_create_pr_payload(pushed_remote_pr, delivery),
    )
    created_remote_pr = create_response.json()
    fake_provider.status_result = _remote_pr_status_result(
        pr_number=created_remote_pr["pr_number"],
        remote_pr_id=created_remote_pr["remote_pr_id"],
    )
    status_response = await api_client.post(f"/remote-prs/{created_remote_pr['id']}/refresh-status", json={})

    response = await api_client.get(f"/tasks/{task['id']}/guided-delivery-flow")

    assert status_response.status_code == 201, status_response.text
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["flow_stage"] == "remote_pr_monitoring"
    assert body["next_action"] == "monitor_remote_pr"
    assert body["references"]["remote_pr_id"] == created_remote_pr["id"]
    assert body["remote_pr_status"] == "pr_created"
    assert body["push_status"] == "pushed"
    assert body["pr_creation_status"] == "created"
    assert body["pr_url"] == created_remote_pr["pr_url"]
    assert body["pr_number"] == created_remote_pr["pr_number"]
    assert body["pr_remote_state"] == "open"
    assert body["pr_review_status"] == "approved"
    assert body["pr_checks_status"] == "success"
    assert body["remote_status_snapshot"]["remote_pr_id"] == created_remote_pr["remote_pr_id"]
    assert body["available_actions"] == []
    assert body["blocked_actions"]
    assert body["remote_actions_enabled"] is False
    assert body["shell_allowed"] is False
    assert body["deploy_allowed"] is False


@pytest.mark.asyncio
async def test_git_delivery_rollback_creates_local_revert_commit_without_push(
    api_client: AsyncClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _, project, _, _, delivery = await _create_basic_git_delivery(api_client, tmp_path, monkeypatch)

    response = await api_client.post(
        f"/git-deliveries/{delivery['id']}/rollback",
        json={"approved_for_rollback": True, "approved_by": "test-operator"},
    )

    assert response.status_code == 201, response.text
    body = response.json()
    assert body["status"] == "reverted"
    assert body["original_commit_sha"] == delivery["commit_sha"]
    assert body["revert_commit_sha"] is not None
    assert body["pushes"] is False
    assert body["creates_remote_pr"] is False
    assert body["deploys"] is False
    assert body["rollback_artifact"]["kind"] == "git_delivery_rollback_report"
    assert body["rollback_artifact"]["metadata"]["artifact_type"] == "git_delivery_rollback_report"
    assert body["rollback_artifact"]["metadata"]["cleanup_eligible"] is False
    assert Path(project["host_path"], "README.md").read_text(encoding="utf-8") == "old\n"

    status_result = subprocess.run(
        ["git", "status", "--porcelain"],
        cwd=project["host_path"],
        check=True,
        capture_output=True,
        text=True,
    )
    subject_result = subprocess.run(
        ["git", "log", "-1", "--format=%s"],
        cwd=project["host_path"],
        check=True,
        capture_output=True,
        text=True,
    )
    get_response = await api_client.get(f"/git-deliveries/{delivery['id']}/remote-pr-readiness")
    repeated = await api_client.post(
        f"/git-deliveries/{delivery['id']}/rollback",
        json={"approved_for_rollback": True, "approved_by": "test-operator"},
    )

    assert status_result.stdout == ""
    assert subject_result.stdout.strip().startswith("Revert")
    assert get_response.status_code == 200
    assert get_response.json()["ready"] is False
    assert repeated.status_code == 409
    assert "already_reverted" in repeated.json()["detail"]


@pytest.mark.asyncio
async def test_git_delivery_rollback_failed_revert_records_abort_failure(
    api_client: AsyncClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    memory_db_session,
) -> None:
    _, _, _, _, delivery = await _create_basic_git_delivery(api_client, tmp_path, monkeypatch)
    original_run_git = git_delivery_routes.git_delivery_service._run_git

    def fail_revert(repo_root: Path, *args: str) -> str:
        if "revert" in args:
            raise RuntimeError("simulated revert conflict")
        return original_run_git(repo_root, *args)

    monkeypatch.setattr(git_delivery_routes.git_delivery_service, "_run_git", fail_revert)
    monkeypatch.setattr(
        git_delivery_routes.git_delivery_service,
        "_abort_revert",
        lambda _repo_root: {
            "revert_abort_attempted": True,
            "revert_abort_succeeded": False,
            "revert_abort_output_limited": False,
        },
    )

    response = await api_client.post(
        f"/git-deliveries/{delivery['id']}/rollback",
        json={"approved_for_rollback": True, "approved_by": "test-operator"},
    )
    second_response = await api_client.post(
        f"/git-deliveries/{delivery['id']}/rollback",
        json={"approved_for_rollback": True, "approved_by": "test-operator"},
    )
    result = await memory_db_session.execute(
        select(GitDeliveryRollback).where(GitDeliveryRollback.git_delivery_id == UUID(delivery["id"]))
    )
    rollbacks = result.scalars().all()
    assert len(rollbacks) == 2
    rollback = rollbacks[0]
    blocked_retry = rollbacks[1]
    artifact = await memory_db_session.get(ExecutionArtifact, rollback.rollback_artifact_id)
    report = json.loads(Path(artifact.path).read_text(encoding="utf-8"))

    assert response.status_code == 409
    assert "git delivery rollback failed" in response.json()["detail"]
    assert second_response.status_code == 409
    assert "prior_rollback_manual_cleanup_required" in second_response.json()["detail"]
    assert rollback.status == "failed"
    assert rollback.revert_commit_sha is None
    assert rollback.rollback_artifact_id is not None
    assert rollback.rollback_metadata["failure_stage"] == "revert_commit"
    assert rollback.rollback_metadata["manual_cleanup_required"] is True
    assert rollback.rollback_metadata["revert_abort_attempted"] is True
    assert rollback.rollback_metadata["revert_abort_succeeded"] is False
    assert blocked_retry.status == "blocked"
    assert blocked_retry.rollback_metadata["blocked_reason"] == "prior_rollback_manual_cleanup_required"
    assert blocked_retry.rollback_metadata["manual_cleanup_required"] is True
    assert report["revert_abort_succeeded"] is False
    assert report["manual_cleanup_required"] is True
