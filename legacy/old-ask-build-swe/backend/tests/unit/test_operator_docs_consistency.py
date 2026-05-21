from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[3]
DOC_PATHS = [
    REPO_ROOT / "README.md",
    REPO_ROOT / "docs" / "USAGE.md",
    REPO_ROOT / "docs" / "SETUP.md",
]


def _read_doc(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def test_operator_docs_cover_ask_build_and_forgedesk_path_consistently() -> None:
    required_phrases = [
        "Ask",
        "Build",
        "/host-projects/ForgeDesk",
    ]

    for path in DOC_PATHS:
        content = _read_doc(path)
        for phrase in required_phrases:
            assert phrase in content, f"{path.relative_to(REPO_ROOT)} is missing {phrase!r}"


def test_operator_docs_repeat_compose_safe_registration_and_windows_path_caveat() -> None:
    for path in DOC_PATHS:
        content = _read_doc(path)

        assert "host_path" in content, f"{path.relative_to(REPO_ROOT)} should mention host_path"
        assert "container_path" in content, f"{path.relative_to(REPO_ROOT)} should mention container_path"
        assert "/host-projects/ForgeDesk" in content, f"{path.relative_to(REPO_ROOT)} should show the ForgeDesk Compose-safe example"
        assert "Windows path" in content or "Windows paths" in content, (
            f"{path.relative_to(REPO_ROOT)} should include the Windows-path caveat"
        )
