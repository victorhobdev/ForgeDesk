from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any
from urllib.parse import quote, urlsplit

import httpx


REMOTE_VALIDATION_SCOPE = "read_only"
PERMISSION_UNKNOWN_WITHOUT_MUTATION = "unknown_without_mutation"


@dataclass(frozen=True)
class RemoteRepositoryRef:
    provider: str
    owner: str
    repo: str

    @property
    def full_name(self) -> str:
        return f"{self.owner}/{self.repo}"


@dataclass(frozen=True)
class RemoteProviderValidationResult:
    provider: str | None
    provider_supported: bool
    repository: str | None
    remote_repository_validated: bool
    credential_validated_remotely: bool
    remote_permission_validated: bool
    remote_permission_status: str
    target_branch_validated_remotely: bool
    source_branch_conflict_checked: bool
    source_branch_exists: bool | None
    validation_status: str
    blockers: list[str]
    warnings: list[str]
    failure_stage: str | None
    failure_reason: str | None
    checks: dict
    checked_at: datetime
    calls_remote: bool
    mutates_remote: bool = False

    def snapshot(self) -> dict:
        return {
            "provider": self.provider,
            "provider_supported": self.provider_supported,
            "repository": self.repository,
            "remote_repository_validated": self.remote_repository_validated,
            "credential_validated_remotely": self.credential_validated_remotely,
            "remote_permission_validated": self.remote_permission_validated,
            "remote_permission_status": self.remote_permission_status,
            "target_branch_validated_remotely": self.target_branch_validated_remotely,
            "source_branch_conflict_checked": self.source_branch_conflict_checked,
            "source_branch_exists": self.source_branch_exists,
            "validation_status": self.validation_status,
            "blockers": list(self.blockers),
            "warnings": list(self.warnings),
            "failure_stage": self.failure_stage,
            "failure_reason": self.failure_reason,
            "checks": self.checks,
            "remote_validation_scope": REMOTE_VALIDATION_SCOPE if self.calls_remote else None,
            "calls_remote": self.calls_remote,
            "mutates_remote": False,
            "checked_at": self.checked_at.isoformat(),
        }


@dataclass(frozen=True)
class RemoteProviderPrCreationResult:
    provider: str | None
    provider_supported: bool
    repository: str | None
    creation_status: str
    pr_created: bool
    pr_url: str | None
    pr_number: int | None
    remote_pr_id: str | None
    pr_state: str | None
    created_by_forgedesk: bool
    blockers: list[str]
    warnings: list[str]
    failure_stage: str | None
    failure_reason: str | None
    checks: dict
    checked_at: datetime
    calls_remote: bool
    mutates_remote: bool
    remote_mutation_attempted: bool

    def snapshot(self) -> dict:
        return {
            "provider": self.provider,
            "provider_supported": self.provider_supported,
            "repository": self.repository,
            "creation_status": self.creation_status,
            "pr_created": self.pr_created,
            "pr_url": self.pr_url,
            "pr_number": self.pr_number,
            "remote_pr_id": self.remote_pr_id,
            "pr_state": self.pr_state,
            "created_by_forgedesk": self.created_by_forgedesk,
            "blockers": list(self.blockers),
            "warnings": list(self.warnings),
            "failure_stage": self.failure_stage,
            "failure_reason": self.failure_reason,
            "checks": self.checks,
            "checked_at": self.checked_at.isoformat(),
            "calls_remote": self.calls_remote,
            "mutates_remote": self.mutates_remote,
            "remote_mutation_attempted": self.remote_mutation_attempted,
        }


@dataclass(frozen=True)
class RemoteProviderPrStatusResult:
    provider: str | None
    provider_supported: bool
    repository: str | None
    refresh_status: str
    pr_url: str | None
    pr_number: int | None
    remote_pr_id: str | None
    pr_remote_state: str | None
    pr_merged: bool
    pr_review_status: str | None
    pr_checks_status: str | None
    blockers: list[str]
    warnings: list[str]
    failure_stage: str | None
    failure_reason: str | None
    checks: dict
    checked_at: datetime
    calls_remote: bool
    mutates_remote: bool = False

    def snapshot(self) -> dict:
        return {
            "provider": self.provider,
            "provider_supported": self.provider_supported,
            "repository": self.repository,
            "refresh_status": self.refresh_status,
            "pr_url": self.pr_url,
            "pr_number": self.pr_number,
            "remote_pr_id": self.remote_pr_id,
            "pr_remote_state": self.pr_remote_state,
            "pr_merged": self.pr_merged,
            "pr_review_status": self.pr_review_status,
            "pr_checks_status": self.pr_checks_status,
            "blockers": list(self.blockers),
            "warnings": list(self.warnings),
            "failure_stage": self.failure_stage,
            "failure_reason": self.failure_reason,
            "checks": self.checks,
            "checked_at": self.checked_at.isoformat(),
            "calls_remote": self.calls_remote,
            "mutates_remote": False,
        }


@dataclass(frozen=True)
class RemoteProviderBranchInspectionResult:
    provider: str | None
    provider_supported: bool
    repository: str | None
    reconciliation_status: str
    remote_branch: str | None
    remote_branch_exists: bool | None
    remote_commit_sha: str | None
    blockers: list[str]
    warnings: list[str]
    failure_stage: str | None
    failure_reason: str | None
    checks: dict
    checked_at: datetime
    calls_remote: bool
    mutates_remote: bool = False

    def snapshot(self) -> dict:
        return {
            "provider": self.provider,
            "provider_supported": self.provider_supported,
            "repository": self.repository,
            "reconciliation_status": self.reconciliation_status,
            "remote_branch": self.remote_branch,
            "remote_branch_exists": self.remote_branch_exists,
            "remote_commit_sha": self.remote_commit_sha,
            "blockers": list(self.blockers),
            "warnings": list(self.warnings),
            "failure_stage": self.failure_stage,
            "failure_reason": self.failure_reason,
            "checks": self.checks,
            "checked_at": self.checked_at.isoformat(),
            "calls_remote": self.calls_remote,
            "mutates_remote": False,
        }


@dataclass(frozen=True)
class RemoteProviderPrMergeResult:
    provider: str | None
    provider_supported: bool
    repository: str | None
    merge_status: str
    pr_url: str | None
    pr_number: int | None
    remote_pr_id: str | None
    merge_method: str | None
    merge_commit_sha: str | None
    blockers: list[str]
    warnings: list[str]
    failure_stage: str | None
    failure_reason: str | None
    checks: dict
    checked_at: datetime
    calls_remote: bool
    mutates_remote: bool
    remote_mutation_attempted: bool

    def snapshot(self) -> dict:
        return {
            "provider": self.provider,
            "provider_supported": self.provider_supported,
            "repository": self.repository,
            "merge_status": self.merge_status,
            "pr_url": self.pr_url,
            "pr_number": self.pr_number,
            "remote_pr_id": self.remote_pr_id,
            "merge_method": self.merge_method,
            "merge_commit_sha": self.merge_commit_sha,
            "blockers": list(self.blockers),
            "warnings": list(self.warnings),
            "failure_stage": self.failure_stage,
            "failure_reason": self.failure_reason,
            "checks": self.checks,
            "checked_at": self.checked_at.isoformat(),
            "calls_remote": self.calls_remote,
            "mutates_remote": self.mutates_remote,
            "remote_mutation_attempted": self.remote_mutation_attempted,
        }


@dataclass(frozen=True)
class RemoteHttpResponse:
    status_code: int
    json_body: Any = field(default_factory=dict)


class GitHubRemotePrProvider:
    api_base_url = "https://api.github.com"

    async def inspect_remote_branch(
        self,
        *,
        remote_url_sanitized: str | None,
        remote_branch: str,
        expected_remote_commit_sha: str,
        credential_value: str,
    ) -> RemoteProviderBranchInspectionResult:
        checked_at = datetime.now(timezone.utc)
        repo_ref = self.parse_repository(remote_url_sanitized)
        if repo_ref is None:
            return self._branch_inspection_result(
                provider=None,
                provider_supported=False,
                repository=None,
                reconciliation_status="blocked",
                remote_branch=remote_branch,
                remote_branch_exists=None,
                remote_commit_sha=None,
                blockers=["remote_provider_unsupported"],
                failure_stage="provider_detection",
                failure_reason="remote URL is not a supported GitHub repository",
                checks={},
                checked_at=checked_at,
                calls_remote=False,
            )
        if not remote_branch:
            return self._branch_inspection_result(
                provider=repo_ref.provider,
                provider_supported=True,
                repository=repo_ref.full_name,
                reconciliation_status="blocked",
                remote_branch=remote_branch,
                remote_branch_exists=None,
                remote_commit_sha=None,
                blockers=["remote_branch_missing"],
                failure_stage="remote_branch",
                failure_reason="remote branch is required for reconciliation",
                checks={},
                checked_at=checked_at,
                calls_remote=False,
            )

        checks = {
            "http_methods": ["GET"],
            "mutates_remote": False,
            "expected_remote_commit_sha": expected_remote_commit_sha,
        }
        repo_path = f"/repos/{quote(repo_ref.owner, safe='')}/{quote(repo_ref.repo, safe='')}"
        branch_path = f"{repo_path}/branches/{quote(remote_branch, safe='')}"
        try:
            response = await self._get(branch_path, credential_value)
            checks["branch_status_code"] = response.status_code
            if response.status_code in {401, 403}:
                return self._branch_inspection_result(
                    provider=repo_ref.provider,
                    provider_supported=True,
                    repository=repo_ref.full_name,
                    reconciliation_status="blocked",
                    remote_branch=remote_branch,
                    remote_branch_exists=None,
                    remote_commit_sha=None,
                    blockers=["remote_credential_rejected"],
                    failure_stage="credential_validation",
                    failure_reason="provider rejected the configured credential",
                    checks=checks,
                    checked_at=checked_at,
                    calls_remote=True,
                )
            if response.status_code == 404:
                return self._branch_inspection_result(
                    provider=repo_ref.provider,
                    provider_supported=True,
                    repository=repo_ref.full_name,
                    reconciliation_status="remote_branch_absent",
                    remote_branch=remote_branch,
                    remote_branch_exists=False,
                    remote_commit_sha=None,
                    blockers=[],
                    failure_stage=None,
                    failure_reason=None,
                    checks=checks,
                    checked_at=checked_at,
                    calls_remote=True,
                )
            if response.status_code >= 400:
                return self._branch_inspection_result(
                    provider=repo_ref.provider,
                    provider_supported=True,
                    repository=repo_ref.full_name,
                    reconciliation_status="failed",
                    remote_branch=remote_branch,
                    remote_branch_exists=None,
                    remote_commit_sha=None,
                    blockers=["remote_provider_error"],
                    failure_stage="branch_lookup",
                    failure_reason=f"provider returned status {response.status_code}",
                    checks=checks,
                    checked_at=checked_at,
                    calls_remote=True,
                )

            body = response.json_body if isinstance(response.json_body, dict) else {}
            commit = body.get("commit") if isinstance(body.get("commit"), dict) else {}
            remote_commit_sha = commit.get("sha")
            checks["remote_commit_sha_present"] = isinstance(remote_commit_sha, str) and bool(remote_commit_sha)
            if not remote_commit_sha:
                return self._branch_inspection_result(
                    provider=repo_ref.provider,
                    provider_supported=True,
                    repository=repo_ref.full_name,
                    reconciliation_status="failed",
                    remote_branch=remote_branch,
                    remote_branch_exists=True,
                    remote_commit_sha=None,
                    blockers=["remote_branch_response_ambiguous"],
                    failure_stage="branch_response",
                    failure_reason="provider branch response did not include a commit sha",
                    checks=checks,
                    checked_at=checked_at,
                    calls_remote=True,
                )
            reconciliation_status = (
                "remote_branch_residual" if remote_commit_sha == expected_remote_commit_sha else "diverged"
            )
            blockers = [] if reconciliation_status == "remote_branch_residual" else ["remote_branch_commit_diverged"]
            return self._branch_inspection_result(
                provider=repo_ref.provider,
                provider_supported=True,
                repository=repo_ref.full_name,
                reconciliation_status=reconciliation_status,
                remote_branch=remote_branch,
                remote_branch_exists=True,
                remote_commit_sha=str(remote_commit_sha),
                blockers=blockers,
                failure_stage="branch_lineage" if blockers else None,
                failure_reason=",".join(blockers) if blockers else None,
                checks=checks,
                checked_at=checked_at,
                calls_remote=True,
            )
        except httpx.HTTPError:
            return self._branch_inspection_result(
                provider=repo_ref.provider,
                provider_supported=True,
                repository=repo_ref.full_name,
                reconciliation_status="failed",
                remote_branch=remote_branch,
                remote_branch_exists=None,
                remote_commit_sha=None,
                blockers=["remote_provider_unavailable"],
                failure_stage="remote_http_request",
                failure_reason="remote provider request failed",
                checks=checks,
                checked_at=checked_at,
                calls_remote=True,
            )

    async def validate_read_only(
        self,
        *,
        remote_url_sanitized: str | None,
        target_branch: str | None,
        source_branch: str,
        credential_value: str,
    ) -> RemoteProviderValidationResult:
        checked_at = datetime.now(timezone.utc)
        repo_ref = self.parse_repository(remote_url_sanitized)
        if repo_ref is None:
            return RemoteProviderValidationResult(
                provider=None,
                provider_supported=False,
                repository=None,
                remote_repository_validated=False,
                credential_validated_remotely=False,
                remote_permission_validated=False,
                remote_permission_status="unsupported_provider",
                target_branch_validated_remotely=False,
                source_branch_conflict_checked=False,
                source_branch_exists=None,
                validation_status="unsupported",
                blockers=["remote_provider_unsupported"],
                warnings=[],
                failure_stage="provider_detection",
                failure_reason="remote URL is not a supported GitHub repository",
                checks={},
                checked_at=checked_at,
                calls_remote=False,
            )
        if not target_branch:
            return RemoteProviderValidationResult(
                provider=repo_ref.provider,
                provider_supported=True,
                repository=repo_ref.full_name,
                remote_repository_validated=False,
                credential_validated_remotely=False,
                remote_permission_validated=False,
                remote_permission_status="not_checked",
                target_branch_validated_remotely=False,
                source_branch_conflict_checked=False,
                source_branch_exists=None,
                validation_status="blocked",
                blockers=["target_branch_missing"],
                warnings=[],
                failure_stage="target_branch",
                failure_reason="target branch is required for remote validation",
                checks={},
                checked_at=checked_at,
                calls_remote=False,
            )

        blockers: list[str] = []
        warnings: list[str] = []
        checks: dict = {
            "http_methods": ["GET"],
            "mutates_remote": False,
        }
        repo_path = f"/repos/{quote(repo_ref.owner, safe='')}/{quote(repo_ref.repo, safe='')}"

        try:
            repository_response = await self._get(repo_path, credential_value)
            calls_remote = True
            checks["repository_status_code"] = repository_response.status_code
            if repository_response.status_code in {401, 403}:
                blockers.append("remote_credential_rejected")
                return self._result(
                    repo_ref,
                    blockers=blockers,
                    warnings=warnings,
                    failure_stage="credential_validation",
                    failure_reason="provider rejected the configured credential",
                    checks=checks,
                    checked_at=checked_at,
                    calls_remote=calls_remote,
                    validation_status="blocked",
                )
            if repository_response.status_code == 404:
                blockers.append("remote_repository_not_accessible")
                return self._result(
                    repo_ref,
                    blockers=blockers,
                    warnings=warnings,
                    failure_stage="repository_lookup",
                    failure_reason="repository was not accessible with the configured credential",
                    checks=checks,
                    checked_at=checked_at,
                    calls_remote=calls_remote,
                    validation_status="blocked",
                    credential_validated_remotely=True,
                )
            if repository_response.status_code >= 400:
                blockers.append("remote_provider_error")
                return self._result(
                    repo_ref,
                    blockers=blockers,
                    warnings=warnings,
                    failure_stage="repository_lookup",
                    failure_reason=f"provider returned status {repository_response.status_code}",
                    checks=checks,
                    checked_at=checked_at,
                    calls_remote=calls_remote,
                    validation_status="failed",
                    credential_validated_remotely=True,
                )

            permissions = repository_response.json_body.get("permissions") or {}
            checks["repository_accessible"] = True
            checks["permission_fields_present"] = bool(permissions)
            permission_status = self._permission_status(permissions)
            if permission_status == "insufficient":
                blockers.append("remote_permission_insufficient")
            elif permission_status == PERMISSION_UNKNOWN_WITHOUT_MUTATION:
                blockers.append("remote_permission_unknown_without_mutation")
                warnings.append("remote permission could not be proven by read-only API response")

            target_response = await self._get(f"{repo_path}/branches/{quote(target_branch, safe='')}", credential_value)
            checks["target_branch_status_code"] = target_response.status_code
            if target_response.status_code == 404:
                blockers.append("target_branch_not_found")
            elif target_response.status_code >= 400:
                blockers.append("target_branch_validation_failed")

            source_response = await self._get(f"{repo_path}/branches/{quote(source_branch, safe='')}", credential_value)
            checks["source_branch_status_code"] = source_response.status_code
            source_branch_exists = None
            if source_response.status_code == 200:
                source_branch_exists = True
                blockers.append("source_branch_already_exists")
            elif source_response.status_code == 404:
                source_branch_exists = False
            elif source_response.status_code >= 400:
                blockers.append("source_branch_conflict_check_failed")

            return self._result(
                repo_ref,
                blockers=blockers,
                warnings=warnings,
                failure_stage="remote_validation" if blockers else None,
                failure_reason=",".join(blockers) if blockers else None,
                checks=checks,
                checked_at=checked_at,
                calls_remote=True,
                validation_status=self._validation_status(blockers, warnings),
                credential_validated_remotely=True,
                remote_repository_validated=True,
                remote_permission_status=permission_status,
                remote_permission_validated=permission_status == "sufficient",
                target_branch_validated_remotely=target_response.status_code == 200,
                source_branch_conflict_checked=source_response.status_code in {200, 404},
                source_branch_exists=source_branch_exists,
            )
        except httpx.HTTPError:
            return self._result(
                repo_ref,
                blockers=["remote_provider_unavailable"],
                warnings=[],
                failure_stage="remote_http_request",
                failure_reason="remote provider request failed",
                checks=checks,
                checked_at=checked_at,
                calls_remote=True,
                validation_status="failed",
            )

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
        checked_at = datetime.now(timezone.utc)
        repo_ref = self.parse_repository(remote_url_sanitized)
        if repo_ref is None:
            return self._creation_result(
                provider=None,
                provider_supported=False,
                repository=None,
                creation_status="blocked",
                blockers=["remote_provider_unsupported"],
                failure_stage="provider_detection",
                failure_reason="remote URL is not a supported GitHub repository",
                checks={},
                checked_at=checked_at,
                calls_remote=False,
                mutates_remote=False,
                remote_mutation_attempted=False,
            )
        if not target_branch:
            return self._creation_result(
                provider=repo_ref.provider,
                provider_supported=True,
                repository=repo_ref.full_name,
                creation_status="blocked",
                blockers=["target_branch_missing"],
                failure_stage="target_branch",
                failure_reason="target branch is required for PR creation",
                checks={},
                checked_at=checked_at,
                calls_remote=False,
                mutates_remote=False,
                remote_mutation_attempted=False,
            )

        repo_path = f"/repos/{quote(repo_ref.owner, safe='')}/{quote(repo_ref.repo, safe='')}"
        checks: dict[str, Any] = {
            "http_methods": ["GET", "POST"],
            "uses_cli": False,
            "uses_shell": False,
            "merge": False,
            "deploys": False,
        }
        try:
            source_response = await self._get(f"{repo_path}/branches/{quote(source_branch, safe='')}", credential_value)
            calls_remote = True
            checks["source_branch_status_code"] = source_response.status_code
            if source_response.status_code == 404:
                return self._creation_result(
                    provider=repo_ref.provider,
                    provider_supported=True,
                    repository=repo_ref.full_name,
                    creation_status="blocked",
                    blockers=["remote_branch_not_found"],
                    failure_stage="source_branch_validation",
                    failure_reason="remote source branch was not found",
                    checks=checks,
                    checked_at=checked_at,
                    calls_remote=calls_remote,
                    mutates_remote=False,
                    remote_mutation_attempted=False,
                )
            if source_response.status_code in {401, 403}:
                return self._creation_result(
                    provider=repo_ref.provider,
                    provider_supported=True,
                    repository=repo_ref.full_name,
                    creation_status="failed",
                    blockers=["remote_credential_rejected"],
                    failure_stage="credential_validation",
                    failure_reason="provider rejected the configured credential",
                    checks=checks,
                    checked_at=checked_at,
                    calls_remote=calls_remote,
                    mutates_remote=False,
                    remote_mutation_attempted=False,
                )
            if source_response.status_code >= 400:
                return self._creation_result(
                    provider=repo_ref.provider,
                    provider_supported=True,
                    repository=repo_ref.full_name,
                    creation_status="failed",
                    blockers=["remote_branch_validation_failed"],
                    failure_stage="source_branch_validation",
                    failure_reason=f"provider returned status {source_response.status_code}",
                    checks=checks,
                    checked_at=checked_at,
                    calls_remote=calls_remote,
                    mutates_remote=False,
                    remote_mutation_attempted=False,
                )

            source_body = source_response.json_body if isinstance(source_response.json_body, dict) else {}
            remote_sha = ((source_body.get("commit") or {}).get("sha") or "").strip()
            checks["source_branch_head_sha"] = remote_sha
            if remote_sha != expected_remote_commit_sha:
                return self._creation_result(
                    provider=repo_ref.provider,
                    provider_supported=True,
                    repository=repo_ref.full_name,
                    creation_status="blocked",
                    blockers=["remote_commit_diverged"],
                    failure_stage="source_branch_validation",
                    failure_reason="remote source branch does not point at expected commit",
                    checks=checks,
                    checked_at=checked_at,
                    calls_remote=calls_remote,
                    mutates_remote=False,
                    remote_mutation_attempted=False,
                )

            target_response = await self._get(f"{repo_path}/branches/{quote(target_branch, safe='')}", credential_value)
            checks["target_branch_status_code"] = target_response.status_code
            if target_response.status_code == 404:
                return self._creation_result(
                    provider=repo_ref.provider,
                    provider_supported=True,
                    repository=repo_ref.full_name,
                    creation_status="blocked",
                    blockers=["target_branch_not_found"],
                    failure_stage="target_branch_validation",
                    failure_reason="target branch was not found",
                    checks=checks,
                    checked_at=checked_at,
                    calls_remote=True,
                    mutates_remote=False,
                    remote_mutation_attempted=False,
                )
            if target_response.status_code >= 400:
                return self._creation_result(
                    provider=repo_ref.provider,
                    provider_supported=True,
                    repository=repo_ref.full_name,
                    creation_status="failed",
                    blockers=["target_branch_validation_failed"],
                    failure_stage="target_branch_validation",
                    failure_reason=f"provider returned status {target_response.status_code}",
                    checks=checks,
                    checked_at=checked_at,
                    calls_remote=True,
                    mutates_remote=False,
                    remote_mutation_attempted=False,
                )

            create_response = await self._post(
                f"{repo_path}/pulls",
                credential_value,
                json_body={"title": title, "head": source_branch, "base": target_branch, "body": body},
            )
            checks["create_pr_status_code"] = create_response.status_code
            create_body = create_response.json_body if isinstance(create_response.json_body, dict) else {}
            if create_response.status_code == 201:
                parsed = self._parse_pr_body(create_body)
                if parsed is None:
                    return self._creation_result(
                        provider=repo_ref.provider,
                        provider_supported=True,
                        repository=repo_ref.full_name,
                        creation_status="uncertain",
                        blockers=["remote_pr_response_ambiguous"],
                        failure_stage="provider_response",
                        failure_reason="provider response did not include clear PR identity",
                        checks=checks,
                        checked_at=checked_at,
                        calls_remote=True,
                        mutates_remote=True,
                        remote_mutation_attempted=True,
                    )
                return self._creation_result(
                    provider=repo_ref.provider,
                    provider_supported=True,
                    repository=repo_ref.full_name,
                    creation_status="created",
                    pr_created=True,
                    pr_url=parsed["pr_url"],
                    pr_number=parsed["pr_number"],
                    remote_pr_id=parsed["remote_pr_id"],
                    pr_state=parsed["pr_state"],
                    created_by_forgedesk=True,
                    checks=checks,
                    checked_at=checked_at,
                    calls_remote=True,
                    mutates_remote=True,
                    remote_mutation_attempted=True,
                )

            if create_response.status_code == 422:
                existing = await self._get_existing_pull_request(repo_ref, repo_path, source_branch, target_branch, credential_value)
                checks.update(existing["checks"])
                if existing["parsed"] is not None:
                    parsed = existing["parsed"]
                    return self._creation_result(
                        provider=repo_ref.provider,
                        provider_supported=True,
                        repository=repo_ref.full_name,
                        creation_status="already_exists",
                        pr_created=True,
                        pr_url=parsed["pr_url"],
                        pr_number=parsed["pr_number"],
                        remote_pr_id=parsed["remote_pr_id"],
                        pr_state=parsed["pr_state"],
                        created_by_forgedesk=False,
                        warnings=["remote_pr_already_exists"],
                        checks=checks,
                        checked_at=checked_at,
                        calls_remote=True,
                        mutates_remote=True,
                        remote_mutation_attempted=True,
                    )
                return self._creation_result(
                    provider=repo_ref.provider,
                    provider_supported=True,
                    repository=repo_ref.full_name,
                    creation_status="uncertain",
                    blockers=["remote_pr_already_exists_unconfirmed"],
                    failure_stage="create_pr",
                    failure_reason="provider rejected PR creation but existing PR identity was not clear",
                    checks=checks,
                    checked_at=checked_at,
                    calls_remote=True,
                    mutates_remote=True,
                    remote_mutation_attempted=True,
                )

            if create_response.status_code in {401, 403}:
                return self._creation_result(
                    provider=repo_ref.provider,
                    provider_supported=True,
                    repository=repo_ref.full_name,
                    creation_status="failed",
                    blockers=["remote_permission_insufficient"],
                    failure_stage="create_pr_permission",
                    failure_reason="provider rejected PR creation permission",
                    checks=checks,
                    checked_at=checked_at,
                    calls_remote=True,
                    mutates_remote=True,
                    remote_mutation_attempted=True,
                )

            return self._creation_result(
                provider=repo_ref.provider,
                provider_supported=True,
                repository=repo_ref.full_name,
                creation_status="failed",
                blockers=["remote_pr_create_failed"],
                failure_stage="create_pr",
                failure_reason=f"provider returned status {create_response.status_code}",
                checks=checks,
                checked_at=checked_at,
                calls_remote=True,
                mutates_remote=True,
                remote_mutation_attempted=True,
            )
        except httpx.HTTPError:
            return self._creation_result(
                provider=repo_ref.provider,
                provider_supported=True,
                repository=repo_ref.full_name,
                creation_status="failed",
                blockers=["remote_provider_unavailable"],
                failure_stage="remote_http_request",
                failure_reason="remote provider request failed",
                checks=checks,
                checked_at=checked_at,
                calls_remote=True,
                mutates_remote=False,
                remote_mutation_attempted=False,
            )

    async def refresh_pull_request_status(
        self,
        *,
        remote_url_sanitized: str | None,
        pr_number: int,
        remote_pr_id: str | None,
        expected_remote_commit_sha: str,
        credential_value: str,
    ) -> RemoteProviderPrStatusResult:
        checked_at = datetime.now(timezone.utc)
        repo_ref = self.parse_repository(remote_url_sanitized)
        if repo_ref is None:
            return self._status_result(
                provider=None,
                provider_supported=False,
                repository=None,
                refresh_status="blocked",
                blockers=["remote_provider_unsupported"],
                failure_stage="provider_detection",
                failure_reason="remote URL is not a supported GitHub repository",
                checks={},
                checked_at=checked_at,
                calls_remote=False,
            )

        repo_path = f"/repos/{quote(repo_ref.owner, safe='')}/{quote(repo_ref.repo, safe='')}"
        checks: dict[str, Any] = {
            "http_methods": ["GET"],
            "uses_cli": False,
            "uses_shell": False,
            "merge": False,
            "deploys": False,
        }
        try:
            pr_response = await self._get(f"{repo_path}/pulls/{pr_number}", credential_value)
            checks["pull_request_status_code"] = pr_response.status_code
            if pr_response.status_code == 404:
                return self._status_result(
                    provider=repo_ref.provider,
                    provider_supported=True,
                    repository=repo_ref.full_name,
                    refresh_status="blocked",
                    blockers=["remote_pr_not_found"],
                    failure_stage="pull_request_lookup",
                    failure_reason="remote pull request was not found",
                    checks=checks,
                    checked_at=checked_at,
                    calls_remote=True,
                )
            if pr_response.status_code in {401, 403}:
                return self._status_result(
                    provider=repo_ref.provider,
                    provider_supported=True,
                    repository=repo_ref.full_name,
                    refresh_status="failed",
                    blockers=["remote_credential_rejected"],
                    failure_stage="credential_validation",
                    failure_reason="provider rejected the configured credential",
                    checks=checks,
                    checked_at=checked_at,
                    calls_remote=True,
                )
            if pr_response.status_code >= 400 or not isinstance(pr_response.json_body, dict):
                return self._status_result(
                    provider=repo_ref.provider,
                    provider_supported=True,
                    repository=repo_ref.full_name,
                    refresh_status="failed",
                    blockers=["remote_pr_status_refresh_failed"],
                    failure_stage="pull_request_lookup",
                    failure_reason=f"provider returned status {pr_response.status_code}",
                    checks=checks,
                    checked_at=checked_at,
                    calls_remote=True,
                )

            pr_body = pr_response.json_body
            parsed = self._parse_pr_body(pr_body)
            head = pr_body.get("head") if isinstance(pr_body.get("head"), dict) else {}
            base = pr_body.get("base") if isinstance(pr_body.get("base"), dict) else {}
            head_sha = ((head.get("sha")) or "").strip()
            checks["head_sha"] = head_sha
            checks["head_ref"] = head.get("ref")
            checks["base_ref"] = base.get("ref")
            checks["draft"] = bool(pr_body.get("draft"))
            checks["mergeable"] = pr_body.get("mergeable")
            blockers: list[str] = []
            if expected_remote_commit_sha and head_sha and head_sha != expected_remote_commit_sha:
                blockers.append("remote_pr_head_commit_mismatch")

            reviews_response = await self._get(f"{repo_path}/pulls/{pr_number}/reviews", credential_value)
            checks["reviews_status_code"] = reviews_response.status_code
            reviews = reviews_response.json_body if isinstance(reviews_response.json_body, list) else []
            review_status = self._review_status(reviews)
            if reviews_response.status_code >= 400:
                review_status = "unknown"
                blockers.append("remote_pr_reviews_unavailable")

            status_response = await self._get(f"{repo_path}/commits/{quote(expected_remote_commit_sha, safe='')}/status", credential_value)
            checks["combined_status_status_code"] = status_response.status_code
            checks_status = None
            if status_response.status_code == 200 and isinstance(status_response.json_body, dict):
                checks_status = str(status_response.json_body.get("state") or "unknown")
            elif status_response.status_code >= 400:
                checks_status = "unknown"

            if blockers:
                return self._status_result(
                    provider=repo_ref.provider,
                    provider_supported=True,
                    repository=repo_ref.full_name,
                    refresh_status="blocked",
                    pr_url=parsed["pr_url"] if parsed else None,
                    pr_number=parsed["pr_number"] if parsed else pr_number,
                    remote_pr_id=parsed["remote_pr_id"] if parsed else remote_pr_id,
                    pr_remote_state=str(pr_body.get("state") or "unknown"),
                    pr_merged=bool(pr_body.get("merged")),
                    pr_review_status=review_status,
                    pr_checks_status=checks_status,
                    blockers=blockers,
                    failure_stage="pull_request_status_validation",
                    failure_reason=",".join(blockers),
                    checks=checks,
                    checked_at=checked_at,
                    calls_remote=True,
                )

            return self._status_result(
                provider=repo_ref.provider,
                provider_supported=True,
                repository=repo_ref.full_name,
                refresh_status="refreshed",
                pr_url=parsed["pr_url"] if parsed else None,
                pr_number=parsed["pr_number"] if parsed else pr_number,
                remote_pr_id=parsed["remote_pr_id"] if parsed else remote_pr_id,
                pr_remote_state="merged" if bool(pr_body.get("merged")) else str(pr_body.get("state") or "unknown"),
                pr_merged=bool(pr_body.get("merged")),
                pr_review_status=review_status,
                pr_checks_status=checks_status,
                checks=checks,
                checked_at=checked_at,
                calls_remote=True,
            )
        except httpx.HTTPError:
            return self._status_result(
                provider=repo_ref.provider,
                provider_supported=True,
                repository=repo_ref.full_name,
                refresh_status="failed",
                blockers=["remote_provider_unavailable"],
                failure_stage="remote_http_request",
                failure_reason="remote provider request failed",
                checks=checks,
                checked_at=checked_at,
                calls_remote=True,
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
        checked_at = datetime.now(timezone.utc)
        repo_ref = self.parse_repository(remote_url_sanitized)
        if repo_ref is None:
            return self._merge_result(
                provider=None,
                provider_supported=False,
                repository=None,
                merge_status="merge_blocked",
                pr_number=pr_number,
                remote_pr_id=remote_pr_id,
                merge_method=merge_method,
                blockers=["remote_provider_unsupported"],
                failure_stage="provider_detection",
                failure_reason="remote URL is not a supported GitHub repository",
                checks={},
                checked_at=checked_at,
                calls_remote=False,
                mutates_remote=False,
                remote_mutation_attempted=False,
            )

        repo_path = f"/repos/{quote(repo_ref.owner, safe='')}/{quote(repo_ref.repo, safe='')}"
        checks: dict[str, Any] = {
            "http_methods": ["GET", "PUT"],
            "uses_cli": False,
            "uses_shell": False,
            "deploys": False,
            "merge_method": merge_method,
            "expected_head_sha": expected_head_sha,
        }
        try:
            pr_response = await self._get(f"{repo_path}/pulls/{pr_number}", credential_value)
            checks["pre_merge_pull_request_status_code"] = pr_response.status_code
            if pr_response.status_code == 404:
                return self._merge_result(
                    provider=repo_ref.provider,
                    provider_supported=True,
                    repository=repo_ref.full_name,
                    merge_status="merge_blocked",
                    pr_number=pr_number,
                    remote_pr_id=remote_pr_id,
                    merge_method=merge_method,
                    blockers=["remote_pr_not_found"],
                    failure_stage="pull_request_lookup",
                    failure_reason="remote pull request was not found",
                    checks=checks,
                    checked_at=checked_at,
                    calls_remote=True,
                    mutates_remote=False,
                    remote_mutation_attempted=False,
                )
            if pr_response.status_code in {401, 403}:
                return self._merge_result(
                    provider=repo_ref.provider,
                    provider_supported=True,
                    repository=repo_ref.full_name,
                    merge_status="merge_failed",
                    pr_number=pr_number,
                    remote_pr_id=remote_pr_id,
                    merge_method=merge_method,
                    blockers=["remote_credential_rejected"],
                    failure_stage="credential_validation",
                    failure_reason="provider rejected the configured credential",
                    checks=checks,
                    checked_at=checked_at,
                    calls_remote=True,
                    mutates_remote=False,
                    remote_mutation_attempted=False,
                )
            if pr_response.status_code >= 400 or not isinstance(pr_response.json_body, dict):
                return self._merge_result(
                    provider=repo_ref.provider,
                    provider_supported=True,
                    repository=repo_ref.full_name,
                    merge_status="merge_failed",
                    pr_number=pr_number,
                    remote_pr_id=remote_pr_id,
                    merge_method=merge_method,
                    blockers=["remote_pr_status_refresh_failed"],
                    failure_stage="pull_request_lookup",
                    failure_reason=f"provider returned status {pr_response.status_code}",
                    checks=checks,
                    checked_at=checked_at,
                    calls_remote=True,
                    mutates_remote=False,
                    remote_mutation_attempted=False,
                )
            pr_body = pr_response.json_body
            checks["head_sha"] = ((pr_body.get("head") or {}).get("sha") or "").strip()
            checks["mergeable"] = pr_body.get("mergeable")
            checks["draft"] = bool(pr_body.get("draft"))
            checks["state"] = str(pr_body.get("state") or "unknown")
            if checks["head_sha"] != expected_head_sha:
                return self._merge_result(
                    provider=repo_ref.provider,
                    provider_supported=True,
                    repository=repo_ref.full_name,
                    merge_status="merge_blocked",
                    pr_number=pr_number,
                    remote_pr_id=remote_pr_id,
                    merge_method=merge_method,
                    blockers=["remote_pr_head_commit_mismatch"],
                    failure_stage="pull_request_status_validation",
                    failure_reason="remote PR head SHA changed before merge",
                    checks=checks,
                    checked_at=checked_at,
                    calls_remote=True,
                    mutates_remote=False,
                    remote_mutation_attempted=False,
                )
            if checks["mergeable"] is not True:
                blocker = "remote_pr_mergeability_unknown" if checks["mergeable"] is None else "remote_pr_not_mergeable"
                return self._merge_result(
                    provider=repo_ref.provider,
                    provider_supported=True,
                    repository=repo_ref.full_name,
                    merge_status="merge_blocked",
                    pr_number=pr_number,
                    remote_pr_id=remote_pr_id,
                    merge_method=merge_method,
                    blockers=[blocker],
                    failure_stage="pull_request_mergeability",
                    failure_reason=blocker,
                    checks=checks,
                    checked_at=checked_at,
                    calls_remote=True,
                    mutates_remote=False,
                    remote_mutation_attempted=False,
                )

            merge_response = await self._put(
                f"{repo_path}/pulls/{pr_number}/merge",
                credential_value,
                json_body={"sha": expected_head_sha, "merge_method": merge_method},
            )
            checks["merge_status_code"] = merge_response.status_code
            merge_body = merge_response.json_body if isinstance(merge_response.json_body, dict) else {}
            if merge_response.status_code in {200, 201} and bool(merge_body.get("merged")):
                return self._merge_result(
                    provider=repo_ref.provider,
                    provider_supported=True,
                    repository=repo_ref.full_name,
                    merge_status="merged",
                    pr_number=pr_number,
                    remote_pr_id=remote_pr_id,
                    merge_method=merge_method,
                    merge_commit_sha=str(merge_body.get("sha") or ""),
                    checks=checks,
                    checked_at=checked_at,
                    calls_remote=True,
                    mutates_remote=True,
                    remote_mutation_attempted=True,
                )
            if merge_response.status_code in {409, 422}:
                return self._merge_result(
                    provider=repo_ref.provider,
                    provider_supported=True,
                    repository=repo_ref.full_name,
                    merge_status="merge_failed",
                    pr_number=pr_number,
                    remote_pr_id=remote_pr_id,
                    merge_method=merge_method,
                    blockers=["remote_pr_merge_conflict"],
                    failure_stage="remote_merge",
                    failure_reason="provider rejected merge due to conflict or invalid state",
                    checks=checks,
                    checked_at=checked_at,
                    calls_remote=True,
                    mutates_remote=True,
                    remote_mutation_attempted=True,
                )
            return self._merge_result(
                provider=repo_ref.provider,
                provider_supported=True,
                repository=repo_ref.full_name,
                merge_status="merge_uncertain",
                pr_number=pr_number,
                remote_pr_id=remote_pr_id,
                merge_method=merge_method,
                blockers=["remote_pr_merge_response_ambiguous"],
                failure_stage="remote_merge_response",
                failure_reason=f"provider returned status {merge_response.status_code}",
                checks=checks,
                checked_at=checked_at,
                calls_remote=True,
                mutates_remote=True,
                remote_mutation_attempted=True,
            )
        except httpx.HTTPError:
            return self._merge_result(
                provider=repo_ref.provider,
                provider_supported=True,
                repository=repo_ref.full_name,
                merge_status="merge_uncertain",
                pr_number=pr_number,
                remote_pr_id=remote_pr_id,
                merge_method=merge_method,
                blockers=["remote_provider_unavailable"],
                failure_stage="remote_http_request",
                failure_reason="remote provider request failed",
                checks=checks,
                checked_at=checked_at,
                calls_remote=True,
                mutates_remote=True,
                remote_mutation_attempted=True,
            )

    def parse_repository(self, remote_url_sanitized: str | None) -> RemoteRepositoryRef | None:
        if not remote_url_sanitized:
            return None
        if remote_url_sanitized.startswith("git@github.com:"):
            path = remote_url_sanitized.split(":", 1)[1]
        elif "://" in remote_url_sanitized:
            parsed = urlsplit(remote_url_sanitized)
            if parsed.hostname != "github.com":
                return None
            path = parsed.path.lstrip("/")
        else:
            return None
        if path.endswith(".git"):
            path = path[:-4]
        parts = [part for part in path.split("/") if part]
        if len(parts) != 2:
            return None
        return RemoteRepositoryRef(provider="github", owner=parts[0], repo=parts[1])

    def _branch_inspection_result(
        self,
        *,
        provider: str | None,
        provider_supported: bool,
        repository: str | None,
        reconciliation_status: str,
        remote_branch: str | None,
        remote_branch_exists: bool | None,
        remote_commit_sha: str | None,
        blockers: list[str],
        failure_stage: str | None,
        failure_reason: str | None,
        checks: dict,
        checked_at: datetime,
        calls_remote: bool,
        warnings: list[str] | None = None,
    ) -> RemoteProviderBranchInspectionResult:
        return RemoteProviderBranchInspectionResult(
            provider=provider,
            provider_supported=provider_supported,
            repository=repository,
            reconciliation_status=reconciliation_status,
            remote_branch=remote_branch,
            remote_branch_exists=remote_branch_exists,
            remote_commit_sha=remote_commit_sha,
            blockers=sorted(set(blockers)),
            warnings=warnings or [],
            failure_stage=failure_stage,
            failure_reason=failure_reason,
            checks=checks,
            checked_at=checked_at,
            calls_remote=calls_remote,
            mutates_remote=False,
        )

    async def _get(self, path: str, credential_value: str) -> RemoteHttpResponse:
        async with httpx.AsyncClient(timeout=10) as client:
            response = await client.get(
                f"{self.api_base_url}{path}",
                headers={
                    "Accept": "application/vnd.github+json",
                    "Authorization": f"Bearer {credential_value}",
                    "X-GitHub-Api-Version": "2022-11-28",
                },
            )
        try:
            body = response.json()
        except ValueError:
            body = {}
        return RemoteHttpResponse(status_code=response.status_code, json_body=body if isinstance(body, (dict, list)) else {})

    async def _post(self, path: str, credential_value: str, *, json_body: dict) -> RemoteHttpResponse:
        async with httpx.AsyncClient(timeout=10) as client:
            response = await client.post(
                f"{self.api_base_url}{path}",
                headers={
                    "Accept": "application/vnd.github+json",
                    "Authorization": f"Bearer {credential_value}",
                    "X-GitHub-Api-Version": "2022-11-28",
                },
                json=json_body,
            )
        try:
            body = response.json()
        except ValueError:
            body = {}
        return RemoteHttpResponse(status_code=response.status_code, json_body=body if isinstance(body, (dict, list)) else {})

    async def _put(self, path: str, credential_value: str, *, json_body: dict) -> RemoteHttpResponse:
        async with httpx.AsyncClient(timeout=10) as client:
            response = await client.put(
                f"{self.api_base_url}{path}",
                headers={
                    "Accept": "application/vnd.github+json",
                    "Authorization": f"Bearer {credential_value}",
                    "X-GitHub-Api-Version": "2022-11-28",
                },
                json=json_body,
            )
        try:
            body = response.json()
        except ValueError:
            body = {}
        return RemoteHttpResponse(status_code=response.status_code, json_body=body if isinstance(body, (dict, list)) else {})

    async def _get_existing_pull_request(
        self,
        repo_ref: RemoteRepositoryRef,
        repo_path: str,
        source_branch: str,
        target_branch: str,
        credential_value: str,
    ) -> dict:
        head = quote(f"{repo_ref.owner}:{source_branch}", safe="")
        base = quote(target_branch, safe="")
        response = await self._get(f"{repo_path}/pulls?state=open&head={head}&base={base}", credential_value)
        checks = {"existing_pr_lookup_status_code": response.status_code}
        if response.status_code != 200 or not isinstance(response.json_body, list) or not response.json_body:
            return {"checks": checks, "parsed": None}
        first = response.json_body[0] if isinstance(response.json_body[0], dict) else {}
        return {"checks": checks, "parsed": self._parse_pr_body(first)}

    def _parse_pr_body(self, body: dict) -> dict | None:
        pr_url = body.get("html_url")
        pr_number = body.get("number")
        remote_pr_id = body.get("id")
        if not pr_url or pr_number is None or remote_pr_id is None:
            return None
        return {
            "pr_url": str(pr_url),
            "pr_number": int(pr_number),
            "remote_pr_id": str(remote_pr_id),
            "pr_state": str(body.get("state") or "unknown"),
        }

    def _review_status(self, reviews: list) -> str:
        states = [str(review.get("state") or "").upper() for review in reviews if isinstance(review, dict)]
        if "CHANGES_REQUESTED" in states:
            return "changes_requested"
        if "APPROVED" in states:
            return "approved"
        if "COMMENTED" in states:
            return "commented"
        if states:
            return "reviewed"
        return "none"

    def _permission_status(self, permissions: dict) -> str:
        if not permissions:
            return PERMISSION_UNKNOWN_WITHOUT_MUTATION
        if any(bool(permissions.get(name)) for name in ("admin", "maintain", "push")):
            return "sufficient"
        return "insufficient"

    def _validation_status(self, blockers: list[str], warnings: list[str]) -> str:
        if blockers:
            return "blocked"
        if warnings:
            return "partial"
        return "validated"

    def _result(
        self,
        repo_ref: RemoteRepositoryRef,
        *,
        blockers: list[str],
        warnings: list[str],
        failure_stage: str | None,
        failure_reason: str | None,
        checks: dict,
        checked_at: datetime,
        calls_remote: bool,
        validation_status: str,
        credential_validated_remotely: bool = False,
        remote_repository_validated: bool = False,
        remote_permission_status: str = "not_checked",
        remote_permission_validated: bool = False,
        target_branch_validated_remotely: bool = False,
        source_branch_conflict_checked: bool = False,
        source_branch_exists: bool | None = None,
    ) -> RemoteProviderValidationResult:
        return RemoteProviderValidationResult(
            provider=repo_ref.provider,
            provider_supported=True,
            repository=repo_ref.full_name,
            remote_repository_validated=remote_repository_validated,
            credential_validated_remotely=credential_validated_remotely,
            remote_permission_validated=remote_permission_validated,
            remote_permission_status=remote_permission_status,
            target_branch_validated_remotely=target_branch_validated_remotely,
            source_branch_conflict_checked=source_branch_conflict_checked,
            source_branch_exists=source_branch_exists,
            validation_status=validation_status,
            blockers=sorted(set(blockers)),
            warnings=warnings,
            failure_stage=failure_stage,
            failure_reason=failure_reason,
            checks=checks,
            checked_at=checked_at,
            calls_remote=calls_remote,
        )

    def _creation_result(
        self,
        *,
        provider: str | None,
        provider_supported: bool,
        repository: str | None,
        creation_status: str,
        blockers: list[str] | None = None,
        warnings: list[str] | None = None,
        failure_stage: str | None = None,
        failure_reason: str | None = None,
        checks: dict | None = None,
        checked_at: datetime | None = None,
        calls_remote: bool = False,
        mutates_remote: bool = False,
        remote_mutation_attempted: bool = False,
        pr_created: bool = False,
        pr_url: str | None = None,
        pr_number: int | None = None,
        remote_pr_id: str | None = None,
        pr_state: str | None = None,
        created_by_forgedesk: bool = False,
    ) -> RemoteProviderPrCreationResult:
        return RemoteProviderPrCreationResult(
            provider=provider,
            provider_supported=provider_supported,
            repository=repository,
            creation_status=creation_status,
            pr_created=pr_created,
            pr_url=pr_url,
            pr_number=pr_number,
            remote_pr_id=remote_pr_id,
            pr_state=pr_state,
            created_by_forgedesk=created_by_forgedesk,
            blockers=sorted(set(blockers or [])),
            warnings=warnings or [],
            failure_stage=failure_stage,
            failure_reason=failure_reason,
            checks=checks or {},
            checked_at=checked_at or datetime.now(timezone.utc),
            calls_remote=calls_remote,
            mutates_remote=mutates_remote,
            remote_mutation_attempted=remote_mutation_attempted,
        )

    def _merge_result(
        self,
        *,
        provider: str | None,
        provider_supported: bool,
        repository: str | None,
        merge_status: str,
        pr_number: int | None,
        remote_pr_id: str | None,
        merge_method: str | None,
        merge_commit_sha: str | None = None,
        blockers: list[str] | None = None,
        warnings: list[str] | None = None,
        failure_stage: str | None = None,
        failure_reason: str | None = None,
        checks: dict | None = None,
        checked_at: datetime,
        calls_remote: bool,
        mutates_remote: bool,
        remote_mutation_attempted: bool,
    ) -> RemoteProviderPrMergeResult:
        return RemoteProviderPrMergeResult(
            provider=provider,
            provider_supported=provider_supported,
            repository=repository,
            merge_status=merge_status,
            pr_url=None,
            pr_number=pr_number,
            remote_pr_id=remote_pr_id,
            merge_method=merge_method,
            merge_commit_sha=merge_commit_sha,
            blockers=sorted(set(blockers or [])),
            warnings=warnings or [],
            failure_stage=failure_stage,
            failure_reason=failure_reason,
            checks=checks or {},
            checked_at=checked_at,
            calls_remote=calls_remote,
            mutates_remote=mutates_remote,
            remote_mutation_attempted=remote_mutation_attempted,
        )

    def _status_result(
        self,
        *,
        provider: str | None,
        provider_supported: bool,
        repository: str | None,
        refresh_status: str,
        blockers: list[str] | None = None,
        warnings: list[str] | None = None,
        failure_stage: str | None = None,
        failure_reason: str | None = None,
        checks: dict | None = None,
        checked_at: datetime,
        calls_remote: bool,
        pr_url: str | None = None,
        pr_number: int | None = None,
        remote_pr_id: str | None = None,
        pr_remote_state: str | None = None,
        pr_merged: bool = False,
        pr_review_status: str | None = None,
        pr_checks_status: str | None = None,
    ) -> RemoteProviderPrStatusResult:
        return RemoteProviderPrStatusResult(
            provider=provider,
            provider_supported=provider_supported,
            repository=repository,
            refresh_status=refresh_status,
            pr_url=pr_url,
            pr_number=pr_number,
            remote_pr_id=remote_pr_id,
            pr_remote_state=pr_remote_state,
            pr_merged=pr_merged,
            pr_review_status=pr_review_status,
            pr_checks_status=pr_checks_status,
            blockers=sorted(set(blockers or [])),
            warnings=warnings or [],
            failure_stage=failure_stage,
            failure_reason=failure_reason,
            checks=checks or {},
            checked_at=checked_at,
            calls_remote=calls_remote,
            mutates_remote=False,
        )
