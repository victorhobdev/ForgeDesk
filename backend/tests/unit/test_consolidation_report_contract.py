from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[3]


def test_current_docs_replace_removed_consolidation_report_artifact() -> None:
    artifact_report = REPO_ROOT / ".artifacts" / "plan" / "consolidation-report.md"
    current_state = REPO_ROOT / "docs" / "CURRENT_STATE.md"
    roadmap = REPO_ROOT / "docs" / "FORGEDESK_ROADMAP.md"

    assert not artifact_report.exists()
    assert current_state.exists()
    assert roadmap.exists()

    current_state_text = current_state.read_text(encoding="utf-8")
    roadmap_text = roadmap.read_text(encoding="utf-8")

    assert "## Rupturas Aplicadas" in current_state_text
    assert "SWE-AF saiu do health check" in current_state_text
    assert "Chat saiu do router" in current_state_text
    assert "## Fase 2 - Task Como Unidade Central" in roadmap_text
