from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[3]


def test_current_documentation_is_the_operational_readiness_source() -> None:
    current_state = (REPO_ROOT / "docs" / "CURRENT_STATE.md").read_text(encoding="utf-8")
    product_spec = (REPO_ROOT / "docs" / "FORGEDESK_PRODUCT_SPEC.md").read_text(encoding="utf-8")
    workflow_contract = (REPO_ROOT / "docs" / "WORKFLOW_CONTRACT.md").read_text(encoding="utf-8")

    assert ".artifacts/plan/consolidation-report.md" not in current_state
    assert "nova fonte de verdade conceitual" in product_spec
    assert "A unidade central do produto é a `Task`." in workflow_contract


def test_removed_consolidation_artifact_is_not_required_for_readiness() -> None:
    assert not (REPO_ROOT / ".artifacts" / "plan" / "consolidation-report.md").exists()
    assert (REPO_ROOT / "docs" / "CURRENT_STATE.md").exists()
