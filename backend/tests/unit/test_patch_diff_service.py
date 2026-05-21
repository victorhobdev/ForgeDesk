from pathlib import Path

import pytest

from app.core.errors import ValidationError
from app.services.patch_diff_service import PatchDiffService


def test_patch_diff_service_accepts_small_scoped_unified_diff(tmp_path: Path) -> None:
    project_root = tmp_path / "repo"
    project_root.mkdir()
    (project_root / "README.md").write_text("old\n", encoding="utf-8")
    unified_diff = """--- a/README.md
+++ b/README.md
@@ -1 +1 @@
-old
+new
"""

    parsed = PatchDiffService().parse_and_validate(
        unified_diff=unified_diff,
        project_root=project_root,
        allowed_paths=["README.md"],
    )

    assert parsed.changed_paths == ("README.md",)
    assert parsed.size_bytes == len(unified_diff.encode("utf-8"))


def test_patch_diff_service_blocks_absolute_path(tmp_path: Path) -> None:
    unified_diff = """--- a/README.md
+++ b//tmp/outside.txt
@@ -1 +1 @@
-old
+new
"""

    with pytest.raises(ValidationError, match="relative"):
        PatchDiffService().parse_and_validate(unified_diff=unified_diff, project_root=tmp_path)


def test_patch_diff_service_blocks_path_traversal(tmp_path: Path) -> None:
    unified_diff = """--- a/README.md
+++ b/../outside.txt
@@ -1 +1 @@
-old
+new
"""

    with pytest.raises(ValidationError, match="traversal"):
        PatchDiffService().parse_and_validate(unified_diff=unified_diff, project_root=tmp_path)


def test_patch_diff_service_blocks_symlink_escape(tmp_path: Path) -> None:
    project_root = tmp_path / "repo"
    outside_root = tmp_path / "outside"
    project_root.mkdir()
    outside_root.mkdir()
    try:
        (project_root / "linked").symlink_to(outside_root, target_is_directory=True)
    except OSError as exc:
        pytest.skip(f"symlink creation is unavailable in this environment: {exc}")

    unified_diff = """--- /dev/null
+++ b/linked/new.txt
@@ -0,0 +1 @@
+new
"""

    with pytest.raises(ValidationError, match="escapes project root"):
        PatchDiffService().parse_and_validate(unified_diff=unified_diff, project_root=project_root)


def test_patch_diff_service_blocks_large_patch(tmp_path: Path) -> None:
    unified_diff = """--- a/README.md
+++ b/README.md
@@ -1 +1 @@
-old
+new
"""

    with pytest.raises(ValidationError, match="maximum size"):
        PatchDiffService(max_patch_bytes=8).parse_and_validate(unified_diff=unified_diff, project_root=tmp_path)


def test_patch_diff_service_blocks_path_outside_allowed_scope(tmp_path: Path) -> None:
    unified_diff = """--- a/README.md
+++ b/README.md
@@ -1 +1 @@
-old
+new
"""

    with pytest.raises(ValidationError, match="outside allowed scope"):
        PatchDiffService().parse_and_validate(
            unified_diff=unified_diff,
            project_root=tmp_path,
            allowed_paths=["docs"],
        )
