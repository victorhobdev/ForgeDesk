from __future__ import annotations

import importlib.util
import inspect
import sys
import traceback
from pathlib import Path


def _ensure_backend_on_path() -> None:
    repo_root = Path(__file__).resolve().parent.parent
    backend_root = repo_root / "backend"
    if str(backend_root) not in sys.path:
        sys.path.insert(0, str(backend_root))


def _iter_test_files(arguments: list[str]) -> list[Path]:
    repo_root = Path.cwd()
    test_files: list[Path] = []

    for argument in arguments:
        if argument.startswith("-"):
            continue

        candidate = (repo_root / argument).resolve()
        if candidate.is_file() and candidate.suffix == ".py":
            test_files.append(candidate)
            continue

        if candidate.is_dir():
            test_files.extend(sorted(candidate.rglob("test_*.py")))

    if test_files:
        return test_files

    default_tests_dir = repo_root / "backend" / "tests"
    if default_tests_dir.exists():
        return sorted(default_tests_dir.rglob("test_*.py"))

    return []


def _load_module(module_path: Path):
    module_name = module_path.stem
    spec = importlib.util.spec_from_file_location(module_name, module_path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Unable to load test module: {module_path}")

    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _run_test_functions(module_path: Path) -> list[str]:
    module = _load_module(module_path)
    failures: list[str] = []

    for name, function in inspect.getmembers(module, inspect.isfunction):
        if not name.startswith("test_"):
            continue

        try:
            function()
        except Exception:
            failures.append(f"{module_path}:{name}")
            traceback.print_exc()

    return failures


def main() -> int:
    _ensure_backend_on_path()
    arguments = sys.argv[1:]
    failures: list[str] = []

    for module_path in _iter_test_files(arguments):
        failures.extend(_run_test_functions(module_path))

    if failures:
        print(f"{len(failures)} test(s) failed.")
        return 1

    print("All tests passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
