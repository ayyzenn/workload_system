"""BUG-03: system reset is a full wipe; catalog/faculty are not preserved."""

from __future__ import annotations

from unittest.mock import MagicMock

import pytest

from app.core.exceptions import ValidationAppError
from app.core.ttl_cache import preference_board_cache, workload_generate_cache
from app.services.system import RESET_CONFIRM_PHRASE, RESET_TABLES, SystemService
from app.services.system_backup import BACKUP_TABLES

FULL_WIPE_TABLES = (
    "departments",
    "courses",
    "faculty",
    "assignees",
    "terms",
    "course_offerings",
    "teaching_assignments",
    "preference_drafts",
    "workload_rule_definitions",
    "audit_logs",
)


def test_reset_targets_every_backup_table() -> None:
    assert RESET_TABLES == BACKUP_TABLES
    for name in FULL_WIPE_TABLES:
        assert name in RESET_TABLES


def test_successful_reset_truncates_catalog_faculty_and_operational_data(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    order: list[str] = []
    db = MagicMock()
    db.commit.side_effect = lambda: order.append("commit")

    monkeypatch.setattr(
        "app.services.system.invalidate_preference_derived_caches",
        lambda: order.append("cache"),
    )

    def fake_audit(*_args, **kwargs) -> None:
        order.append("audit")
        assert kwargs.get("action") == "system.reset"
        details = kwargs.get("details") or {}
        assert set(details.get("truncated_tables") or []) == set(BACKUP_TABLES)

    monkeypatch.setattr("app.services.system.record_audit", fake_audit)

    result = SystemService(db).reset_all_data(RESET_CONFIRM_PHRASE)

    executed = str(db.execute.call_args[0][0])
    assert executed.upper().startswith("TRUNCATE TABLE")
    for name in FULL_WIPE_TABLES:
        assert name in executed

    assert result["success"] is True
    assert result["preserved_tables"] == []
    assert set(result["truncated_tables"]) == set(BACKUP_TABLES)
    assert "faculty" in result["message"].lower()
    assert "courses" in result["message"].lower()
    assert order == ["commit", "cache", "audit"]


def test_reset_audit_is_recorded_after_truncate(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Truncate includes audit_logs; the system.reset row is written afterward."""
    db = MagicMock()
    monkeypatch.setattr(
        "app.services.system.invalidate_preference_derived_caches",
        lambda: None,
    )
    recorded: dict[str, object] = {}

    def fake_audit(_db, **kwargs) -> None:
        recorded.update(kwargs)

    monkeypatch.setattr("app.services.system.record_audit", fake_audit)
    SystemService(db).reset_all_data(RESET_CONFIRM_PHRASE)

    sql = str(db.execute.call_args[0][0])
    assert "audit_logs" in sql
    db.commit.assert_called()
    assert recorded["action"] == "system.reset"
    assert recorded.get("commit") is True


def test_failed_reset_does_not_report_a_partial_wipe(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    db = MagicMock()
    db.execute.side_effect = RuntimeError("truncate failed")
    monkeypatch.setattr("app.services.system.record_audit", lambda *a, **k: None)
    with pytest.raises(RuntimeError, match="truncate failed"):
        SystemService(db).reset_all_data(RESET_CONFIRM_PHRASE)
    db.commit.assert_not_called()


def test_wrong_confirm_does_not_truncate() -> None:
    db = MagicMock()
    with pytest.raises(ValidationAppError):
        SystemService(db).reset_all_data("RESET")
    db.execute.assert_not_called()
    db.commit.assert_not_called()


def test_failed_reset_leaves_caches_intact(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    preference_board_cache.set("board:1", {"term_name": "keep"}, ttl_s=60)
    workload_generate_cache.set("generate:1:5", {"term_name": "keep"}, ttl_s=60)
    db = MagicMock()
    db.commit.side_effect = RuntimeError("commit failed")
    monkeypatch.setattr("app.services.system.record_audit", lambda *a, **k: None)
    try:
        with pytest.raises(RuntimeError):
            SystemService(db).reset_all_data(RESET_CONFIRM_PHRASE)
        assert preference_board_cache.get("board:1") is not None
        assert workload_generate_cache.get("generate:1:5") is not None
    finally:
        preference_board_cache.clear()
        workload_generate_cache.clear()
