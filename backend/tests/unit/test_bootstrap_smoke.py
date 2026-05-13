from fastapi import FastAPI

from app.main import app


def test_bootstrap_import_exposes_fastapi_app() -> None:
    assert isinstance(app, FastAPI)


def test_bootstrap_app_title_matches_architecture_contract() -> None:
    assert app.title == "ForgeDesk API"
