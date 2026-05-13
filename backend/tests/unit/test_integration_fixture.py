from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest


CONFTST_PATH = Path(__file__).resolve().parents[1] / "conftest.py"


def _load_conftest_module():
    module_name = "backend_tests_conftest_for_unit_tests"
    existing_module = sys.modules.get(module_name)
    if existing_module is not None:
        return existing_module

    spec = importlib.util.spec_from_file_location(module_name, CONFTST_PATH)
    assert spec is not None
    assert spec.loader is not None

    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


def test_candidate_database_urls_prefers_explicit_database_url(monkeypatch: pytest.MonkeyPatch) -> None:
    fixture_module = _load_conftest_module()

    monkeypatch.setenv("TEST_DATABASE_URL", "postgresql+asyncpg://tester:secret@db.example:5433/qa_db")
    monkeypatch.setenv("DATABASE_URL", "postgresql+asyncpg://ignored:ignored@localhost:5432/ignored")

    candidates = fixture_module._candidate_database_urls()

    assert len(candidates) == 1
    assert candidates[0].render_as_string(hide_password=False) == "postgresql+asyncpg://tester:secret@db.example:5433/qa_db"


def test_connectable_database_url_retries_after_starting_postgres(monkeypatch: pytest.MonkeyPatch) -> None:
    fixture_module = _load_conftest_module()
    expected_url = fixture_module.make_url("postgresql+asyncpg://tester:secret@localhost:5432/forgedesk")
    attempts = iter((None, expected_url))

    monkeypatch.setattr(fixture_module, "_try_connectable_database_url", lambda: next(attempts))
    monkeypatch.setattr(fixture_module, "_start_postgres_service", lambda: True)
    monkeypatch.setattr(fixture_module.time, "sleep", lambda _seconds: None)

    connectable = fixture_module._connectable_database_url()

    assert connectable == expected_url


def test_start_postgres_service_falls_back_to_direct_docker_container(monkeypatch: pytest.MonkeyPatch) -> None:
    fixture_module = _load_conftest_module()

    monkeypatch.setattr(fixture_module, "_docker_compose_command", lambda: None)
    monkeypatch.setattr(fixture_module, "_start_postgres_container", lambda: True)

    assert fixture_module._start_postgres_service() is True


def test_connectable_database_url_reports_both_provisioners_unavailable(monkeypatch: pytest.MonkeyPatch) -> None:
    fixture_module = _load_conftest_module()

    monkeypatch.setattr(fixture_module, "_candidate_database_urls", lambda: ())
    monkeypatch.setattr(fixture_module, "_try_connectable_database_url", lambda: None)
    monkeypatch.setattr(fixture_module, "_start_postgres_service", lambda: False)

    with pytest.raises(RuntimeError, match="Docker Compose and direct Docker provisioning were not available"):
        fixture_module._connectable_database_url()


def test_database_urls_skips_cleanly_when_no_postgres_is_available(monkeypatch: pytest.MonkeyPatch) -> None:
    fixture_module = _load_conftest_module()

    monkeypatch.setattr(
        fixture_module,
        "_connectable_database_url",
        lambda: (_ for _ in ()).throw(RuntimeError("postgres unavailable for tests")),
    )

    with pytest.raises(pytest.skip.Exception, match="postgres unavailable for tests"):
        next(fixture_module.database_urls.__wrapped__())
