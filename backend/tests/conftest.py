"""Shared fixtures for administrative authorization tests."""

from __future__ import annotations

from collections.abc import Generator
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.core.config import get_settings
from app.schemas.courses import CourseBulkDeleteResult

VALID_ADMIN_TOKEN = "unit-test-admin-token-value"
# Distinctive so leak assertions can search for it.
LEAK_PROBE_TOKEN = "sec01-leak-probe-token-xyz"


class DummySession:
    def close(self) -> None:
        return None


class FakeSystemService:
    def __init__(self, _db: object) -> None:
        pass

    def export_all(self) -> dict[str, Any]:
        return {
            "success": True,
            "message": "exported",
            "path": "/tmp/fake.json",
            "filename": "fake.json",
            "counts": {},
            "exported_at": "2026-01-01T00:00:00Z",
        }

    def import_all(self, _payload: dict[str, Any]) -> dict[str, Any]:
        return {"success": True, "message": "imported", "counts": {}}

    def reset_all_data(self, _confirm: str) -> dict[str, Any]:
        return {
            "success": True,
            "message": "reset",
            "truncated_tables": [],
            "preserved_tables": [],
        }


class FakeCourseService:
    def delete_all_courses(self) -> CourseBulkDeleteResult:
        return CourseBulkDeleteResult(
            deleted_courses=0,
            deleted_offerings=0,
            deleted_prerequisites=0,
            deleted_planned_core_strengths=0,
        )


def _patch_lifespan(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("app.db.session.SessionLocal", DummySession)
    monkeypatch.setattr(
        "app.db.schema_patches.ensure_schema_patches",
        lambda _db: None,
    )
    monkeypatch.setattr(
        "app.api.v1.routers.system.SystemService",
        FakeSystemService,
    )


def _build_client(monkeypatch: pytest.MonkeyPatch, token: str) -> TestClient:
    monkeypatch.setenv("APP_ENV", "development")
    monkeypatch.setenv("FWMS_ADMIN_TOKEN", token)
    monkeypatch.setenv(
        "DATABASE_URL",
        "postgresql+psycopg://fwms:fwms@localhost:5432/fwms",
    )
    get_settings.cache_clear()
    _patch_lifespan(monkeypatch)

    from app.api.deps import get_course_service, get_db
    from app.main import create_app

    app = create_app()

    def fake_db() -> Generator[DummySession, None, None]:
        yield DummySession()

    app.dependency_overrides[get_db] = fake_db
    app.dependency_overrides[get_course_service] = lambda: FakeCourseService()
    return TestClient(app)


@pytest.fixture(autouse=True)
def _reset_settings_cache() -> Generator[None, None, None]:
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


@pytest.fixture
def client(monkeypatch: pytest.MonkeyPatch) -> Generator[TestClient, None, None]:
    with _build_client(monkeypatch, VALID_ADMIN_TOKEN) as test_client:
        yield test_client
    get_settings.cache_clear()


@pytest.fixture
def client_no_token(
    monkeypatch: pytest.MonkeyPatch,
) -> Generator[TestClient, None, None]:
    with _build_client(monkeypatch, "") as test_client:
        yield test_client
    get_settings.cache_clear()


@pytest.fixture
def leak_client(
    monkeypatch: pytest.MonkeyPatch,
) -> Generator[TestClient, None, None]:
    with _build_client(monkeypatch, LEAK_PROBE_TOKEN) as test_client:
        yield test_client
    get_settings.cache_clear()
