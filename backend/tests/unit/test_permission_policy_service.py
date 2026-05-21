from pathlib import Path

from app.services.permission_policy_service import PermissionPolicyService


REPO_ROOT = Path(__file__).resolve().parents[3]


def test_permission_policy_classifies_known_future_actions() -> None:
    service = PermissionPolicyService()

    read_only = service.classify_action("read_only")
    write_files = service.classify_action("write_project_files")
    run_tests = service.classify_action("run_tests")
    deploy = service.classify_action("deploy")

    assert read_only.decision == "allowed_for_planning"
    assert read_only.requires_human_approval is False
    assert read_only.is_destructive is False
    assert read_only.requires_sandbox is True
    assert read_only.requires_logging is True
    assert read_only.allowed_in_current_runtime is True
    assert write_files.decision == "requires_human_approval"
    assert write_files.requires_human_approval is True
    assert write_files.is_destructive is True
    assert write_files.requires_sandbox is True
    assert write_files.requires_logging is True
    assert write_files.requires_rollback_plan is True
    assert run_tests.decision == "requires_human_approval"
    assert run_tests.requires_human_approval is True
    assert run_tests.is_destructive is False
    assert run_tests.allowed_in_current_runtime is False
    assert deploy.decision == "blocked"
    assert deploy.requires_human_approval is True
    assert deploy.is_destructive is True


def test_permission_policy_matrix_covers_future_tool_classes() -> None:
    service = PermissionPolicyService()

    expected_classes = {
        "file_read",
        "file_write",
        "run_tests",
        "run_commands",
        "git_read",
        "git_write",
        "network",
        "deploy",
        "secrets_access",
    }

    policies = {action_class: service.classify_action(action_class) for action_class in expected_classes}

    assert policies["file_read"].decision == "allowed_for_planning"
    assert policies["git_read"].decision == "allowed_for_planning"
    assert policies["file_write"].requires_approval is True
    assert policies["git_write"].requires_approval is True
    assert policies["run_commands"].requires_approval is True
    assert policies["network"].requires_approval is True
    assert policies["deploy"].decision == "blocked"
    assert policies["secrets_access"].decision == "blocked"
    assert all(policy.allowed_in_current_runtime is False for policy in policies.values())


def test_permission_policy_blocks_unknown_action_classes_by_default() -> None:
    service = PermissionPolicyService()

    policy = service.classify_action("unknown_tool")

    assert policy.decision == "blocked"
    assert policy.requires_approval is True
    assert policy.is_destructive is True
    assert policy.requires_sandbox is True
    assert policy.requires_logging is True
    assert policy.allowed_in_current_runtime is False


def test_destructive_permission_classes_require_approval_sandbox_logging_and_rollback() -> None:
    service = PermissionPolicyService()

    for action_class in ("file_write", "run_commands", "git_write", "deploy", "external_executor"):
        policy = service.classify_action(action_class)

        assert policy.is_destructive is True
        assert policy.requires_approval is True
        assert policy.requires_sandbox is True
        assert policy.requires_logging is True
        assert policy.requires_rollback_plan is True


def test_permission_policy_service_has_no_runtime_or_provider_calls() -> None:
    source = (REPO_ROOT / "backend" / "app" / "services" / "permission_policy_service.py").read_text()

    assert "subprocess" not in source
    assert "os.system" not in source
    assert "Popen" not in source
    assert "asyncio.create_subprocess" not in source
    assert "git_service" not in source
    assert "httpx" not in source
    assert "requests" not in source
