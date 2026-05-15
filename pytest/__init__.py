from __future__ import annotations

"""Prefer the installed pytest package when available."""

import importlib.machinery
import importlib.util
import sys
from pathlib import Path


def _load_installed_pytest() -> object | None:
    package_dir = Path(__file__).resolve().parent
    repo_root = package_dir.parent
    search_path = [path for path in sys.path if Path(path or ".").resolve() != repo_root]
    spec = importlib.machinery.PathFinder.find_spec("pytest", search_path)

    if spec is None or spec.loader is None or spec.origin == __file__:
        return None

    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


_installed_pytest = _load_installed_pytest()

if _installed_pytest is not None:
    globals().update(_installed_pytest.__dict__)
