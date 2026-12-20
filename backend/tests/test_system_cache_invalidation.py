"""BUG-01: system reset/import must drop stale preference/workload TTL caches."""

from __future__ import annotations

from collections.abc import Generator
from unittest.mock import MagicMock

import pytest
from fastapi.testclient import TestClient

from app.core.config import get_settings
from app.core.exceptions import ValidationAppError
from app.core.ttl_cache import (
    BOARD_CACHE_TTL_S,
    GENERATE_CACHE_TTL_S,
    preference_board_cache,
    workload_generate_cache,
)
from app.schemas.preferences import PreferenceBoardResponse
from app.services.system import RESET_CONFIRM_PHRASE, SystemService
from app.services.system_backup import BACKUP_FORMAT, BACKUP_VERSION
from app.services.workload_generation.models import GeneratedWorkload
from tests.conftest import (
    VALID_ADMIN_TOKEN,
    DummySession,
    FakeCourseService,
)

STALE_BOARD_NAME = "stale-pre-mutation"
FRESH_BOARD_NAME = "fresh-post-mutation"
BOARD_KEY = "board:1"
GENERATE_KEY = "generate:1:5"


def _board(term_name: str) -> PreferenceBoardResponse:
    return PreferenceBoardResponse(
        term_id=1,
        term_name=term_name,
        assignee_options=[],
        note_options=[],
        groups=[],
    )


def _seed_stale_caches() -> None:
    preference_board_cache.set(
        BOARD_KEY, _board(STALE_BOARD_NAME), ttl_s=BOARD_CACHE_TTL_S
    )
    workload_generate_cache.set(
        GENERATE_KEY,
        {
            "term_id": 1,
            "term_name": STALE_BOARD_NAME,
            "max_slots": 5,
            "unassigned_offering_count": 0,
            "unassigned_offerings": [],
            "people": [],
        },
        ttl_s=GENERATE_CACHE_TTL_S,
    )


@pytest.fixture(autouse=True)
def _clean_ttl_caches() -> Generator[None, None, None]:
    preference_board_cache.clear()
    workload_generate_cache.clear()
    yield
    preference_board_cache.clear()
    workload_generate_cache.clear()


@pytest.fixture
def mutation_client(
    monkeypatch: pytest.MonkeyPatch,
) -> Generator[TestClient, None, None]:
    """HTTP client with real SystemService and mocked DB/audit."""
    monkeypatch.setenv("APP_ENV", "development")
    monkeypatch.setenv("FWMS_ADMIN_TOKEN", VALID_ADMIN_TOKEN)
    monkeypatch.setenv(
        "DATABASE_URL",
        "postgresql+psycopg://fwms:fwms@localhost:5432/fwms",
    )
    get_settings.cache_clear()
    monkeypatch.setattr("app.db.session.SessionLocal", DummySession)
    monkeypatch.setattr(
        "app.db.schema_patches.ensure_schema_patches",
        lambda _db: None,
    )
    monkeypatch.setattr("app.services.system.record_audit", lambda *args, **kwargs: None)

    db = MagicMock()
    db.commit.return_value = None
    db.rollback.return_value = None
    db.execute.return_value = None

    class ImmediateBackup:
        def __init__(self, _db: object) -> None:
            pass

        def import_all(self, payload: dict) -> dict:
            fmt = str(payload.get("format") or "").strip()
            if fmt != BACKUP_FORMAT:
                raise ValidationAppError(
                    f"Unsupported backup format '{fmt or '<missing>'}'",
                    details={"expected": BACKUP_FORMAT},
                )
            version = int(payload.get("version") or 0)
            if version != BACKUP_VERSION:
                raise ValidationAppError(
                    f"Unsupported backup version '{version}'",
                    details={"expected": BACKUP_VERSION},
                )
            return {"success": True, "message": "imported", "counts": {}}

    monkeypatch.setattr("app.services.system.SystemBackupService", ImmediateBackup)

    class TrackingPreferenceService:
        term_name = STALE_BOARD_NAME

        def get_board(self, term_id: int) -> PreferenceBoardResponse:
            return _board(self.term_name)

    pref_service = TrackingPreferenceService()

    class FreshGenerateService:
        def __init__(self, _db: object) -> None:
            pass

        def generate(self, term_id: int, max_slots: int = 5) -> GeneratedWorkload:
            return GeneratedWorkload(
                term_id=term_id,
                term_name=FRESH_BOARD_NAME,
                max_slots=max_slots,
            )

    monkeypatch.setattr(
        "app.api.v1.routers.workload.WorkloadGenerationService",
        FreshGenerateService,
    )

    from app.api.deps import get_course_service, get_db, get_preference_service
    from app.main import create_app

    app = create_app()

    def fake_db() -> Generator[object, None, None]:
        yield db

    app.dependency_overrides[get_db] = fake_db
    app.dependency_overrides[get_course_service] = lambda: FakeCourseService()
    app.dependency_overrides[get_preference_service] = lambda: pref_service

    with TestClient(app) as test_client:
        test_client.pref_service = pref_service  # type: ignore[attr-defined]
        yield test_client
    get_settings.cache_clear()


def _auth() -> dict[str, str]:
    return {"Authorization": f"Bearer {VALID_ADMIN_TOKEN}"}


def test_reset_drops_stale_board_and_workload_reads(
    mutation_client: TestClient,
) -> None:
    _seed_stale_caches()
    stale_board = mutation_client.get("/api/v1/preferences/board", params={"term_id": 1})
    assert stale_board.status_code == 200
    assert stale_board.json()["term_name"] == STALE_BOARD_NAME

    stale_workload = mutation_client.get(
        "/api/v1/workload/generate", params={"term_id": 1}
    )
    assert stale_workload.status_code == 200
    assert stale_workload.json()["term_name"] == STALE_BOARD_NAME

    mutation_client.pref_service.term_name = FRESH_BOARD_NAME  # type: ignore[attr-defined]
    reset = mutation_client.post(
        "/api/v1/system/reset",
        json={"confirm": RESET_CONFIRM_PHRASE},
        headers=_auth(),
    )
    assert reset.status_code == 200
    assert reset.json()["success"] is True

    fresh_board = mutation_client.get(
        "/api/v1/preferences/board", params={"term_id": 1}
    )
    assert fresh_board.status_code == 200
    assert fresh_board.json()["term_name"] == FRESH_BOARD_NAME

    fresh_workload = mutation_client.get(
        "/api/v1/workload/generate", params={"term_id": 1}
    )
    assert fresh_workload.status_code == 200
    assert fresh_workload.json()["term_name"] == FRESH_BOARD_NAME


def test_import_drops_stale_board_and_workload_reads(
    mutation_client: TestClient,
) -> None:
    _seed_stale_caches()
    assert (
        mutation_client.get(
            "/api/v1/preferences/board", params={"term_id": 1}
        ).json()["term_name"]
        == STALE_BOARD_NAME
    )
    assert (
        mutation_client.get(
            "/api/v1/workload/generate", params={"term_id": 1}
        ).json()["term_name"]
        == STALE_BOARD_NAME
    )

    mutation_client.pref_service.term_name = FRESH_BOARD_NAME  # type: ignore[attr-defined]
    imported = mutation_client.post(
        "/api/v1/system/import",
        json={
            "payload": {
                "format": BACKUP_FORMAT,
                "version": BACKUP_VERSION,
                "tables": {},
            }
        },
    )
    assert imported.status_code == 200
    assert imported.json()["success"] is True

    assert (
        mutation_client.get(
            "/api/v1/preferences/board", params={"term_id": 1}
        ).json()["term_name"]
        == FRESH_BOARD_NAME
    )
    assert (
        mutation_client.get(
            "/api/v1/workload/generate", params={"term_id": 1}
        ).json()["term_name"]
        == FRESH_BOARD_NAME
    )


def test_failed_reset_keeps_valid_cache(mutation_client: TestClient) -> None:
    _seed_stale_caches()
    failed = mutation_client.post(
        "/api/v1/system/reset",
        json={"confirm": "NOPE"},
        headers=_auth(),
    )
    assert failed.status_code == 422
    assert (
        mutation_client.get(
            "/api/v1/preferences/board", params={"term_id": 1}
        ).json()["term_name"]
        == STALE_BOARD_NAME
    )
    assert (
        mutation_client.get(
            "/api/v1/workload/generate", params={"term_id": 1}
        ).json()["term_name"]
        == STALE_BOARD_NAME
    )


def test_failed_import_keeps_valid_cache(mutation_client: TestClient) -> None:
    _seed_stale_caches()
    failed = mutation_client.post(
        "/api/v1/system/import",
        json={"payload": {"format": "not-a-backup", "version": 1, "tables": {}}},
    )
    assert failed.status_code == 422
    assert preference_board_cache.get(BOARD_KEY) is not None
    assert workload_generate_cache.get(GENERATE_KEY) is not None
    assert (
        mutation_client.get(
            "/api/v1/preferences/board", params={"term_id": 1}
        ).json()["term_name"]
        == STALE_BOARD_NAME
    )


def test_reset_does_not_invalidate_before_commit(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr("app.services.system.record_audit", lambda *args, **kwargs: None)
    _seed_stale_caches()
    db = MagicMock()
    db.execute.side_effect = RuntimeError("truncate failed")
    with pytest.raises(RuntimeError, match="truncate failed"):
        SystemService(db).reset_all_data(RESET_CONFIRM_PHRASE)
    db.commit.assert_not_called()
    cached = preference_board_cache.get(BOARD_KEY)
    assert isinstance(cached, PreferenceBoardResponse)
    assert cached.term_name == STALE_BOARD_NAME
    assert workload_generate_cache.get(GENERATE_KEY) is not None


def test_reset_does_not_invalidate_when_commit_fails(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr("app.services.system.record_audit", lambda *args, **kwargs: None)
    _seed_stale_caches()
    db = MagicMock()
    db.commit.side_effect = RuntimeError("commit failed")
    with pytest.raises(RuntimeError, match="commit failed"):
        SystemService(db).reset_all_data(RESET_CONFIRM_PHRASE)
    assert preference_board_cache.get(BOARD_KEY) is not None
    assert workload_generate_cache.get(GENERATE_KEY) is not None


def test_import_does_not_invalidate_when_restore_rolls_back(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr("app.services.system.record_audit", lambda *args, **kwargs: None)
    _seed_stale_caches()

    class FailingBackup:
        def __init__(self, _db: object) -> None:
            pass

        def import_all(self, _payload: dict) -> dict:
            raise ValidationAppError("restore failed")

    monkeypatch.setattr("app.services.system.SystemBackupService", FailingBackup)
    with pytest.raises(ValidationAppError, match="restore failed"):
        SystemService(MagicMock()).import_all(
            {"format": BACKUP_FORMAT, "version": BACKUP_VERSION, "tables": {}}
        )
    assert preference_board_cache.get(BOARD_KEY) is not None
    assert workload_generate_cache.get(GENERATE_KEY) is not None


def test_wrong_confirm_does_not_touch_database_or_cache() -> None:
    _seed_stale_caches()
    db = MagicMock()
    with pytest.raises(ValidationAppError):
        SystemService(db).reset_all_data("WRONG")
    db.execute.assert_not_called()
    db.commit.assert_not_called()
    assert preference_board_cache.get(BOARD_KEY) is not None
