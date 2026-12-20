"""BUG-02: Settings Export all includes and restores audit_logs."""

from __future__ import annotations

from datetime import datetime, timezone
from unittest.mock import MagicMock

import pytest

from app.core.exceptions import ValidationAppError
from app.db.base import Base
from app.services.system import SystemService
from app.services.system_backup import (
    BACKUP_FORMAT,
    BACKUP_TABLES,
    BACKUP_VERSION,
    OPTIONAL_BACKUP_TABLES,
    SystemBackupService,
)

AUDIT_ACTION = "course.create"
AUDIT_MESSAGE = "Created CS101"
AUDIT_ID = 42


def _audit_row() -> dict:
    return {
        "id": AUDIT_ID,
        "occurred_at": datetime(2026, 1, 15, 10, 0, tzinfo=timezone.utc),
        "action": AUDIT_ACTION,
        "message": AUDIT_MESSAGE,
        "entity_type": "course",
        "entity_id": 7,
        "actor": "system",
        "actor_ip": "192.168.1.10",
        "actor_label": None,
        "details": {"code": "CS101"},
    }


def _payload_with_audit(rows: list[dict] | None = None) -> dict:
    tables = {name: [] for name in BACKUP_TABLES}
    tables["audit_logs"] = rows if rows is not None else [
        {
            "id": AUDIT_ID,
            "occurred_at": "2026-01-15T10:00:00+00:00",
            "action": AUDIT_ACTION,
            "message": AUDIT_MESSAGE,
            "entity_type": "course",
            "entity_id": 7,
            "actor": "system",
            "actor_ip": "192.168.1.10",
            "actor_label": None,
            "details": {"code": "CS101"},
        }
    ]
    return {
        "format": BACKUP_FORMAT,
        "version": BACKUP_VERSION,
        "tables": tables,
    }


def test_backup_contract_includes_audit_logs() -> None:
    assert "audit_logs" in BACKUP_TABLES
    assert "audit_logs" in OPTIONAL_BACKUP_TABLES
    id_col = Base.metadata.tables["audit_logs"].c.id
    assert id_col.identity is not None


def test_export_payload_contains_existing_audit_row() -> None:
    db = MagicMock()

    def execute(stmt, *args, **kwargs):
        result = MagicMock()
        froms = stmt.get_final_froms() if hasattr(stmt, "get_final_froms") else None
        name = froms[0].name if froms else None
        if name == "audit_logs":
            result.mappings.return_value.all.return_value = [_audit_row()]
        else:
            result.mappings.return_value.all.return_value = []
        return result

    db.execute.side_effect = execute
    payload = SystemBackupService(db).build_payload()

    assert "audit_logs" in payload["tables"]
    assert payload["counts"]["audit_logs"] == 1
    exported = payload["tables"]["audit_logs"][0]
    assert exported["id"] == AUDIT_ID
    assert exported["action"] == AUDIT_ACTION
    assert exported["message"] == AUDIT_MESSAGE
    assert exported["actor_ip"] == "192.168.1.10"
    assert "password" not in str(exported).lower()
    assert "token" not in str(exported).lower()
    assert exported["occurred_at"] == "2026-01-15T10:00:00+00:00"


def test_import_restores_audit_rows_with_identity_override() -> None:
    db = MagicMock()
    inserts: list[tuple[str, object]] = []

    def execute(stmt, params=None):
        sql = str(stmt)
        if "INSERT" in sql.upper():
            inserts.append((sql, params))
        return MagicMock()

    db.execute.side_effect = execute
    result = SystemBackupService(db).import_all(_payload_with_audit())

    assert result["success"] is True
    assert result["counts"]["audit_logs"] == 1
    db.commit.assert_called_once()
    db.rollback.assert_not_called()

    audit_inserts = [
        (sql, params)
        for sql, params in inserts
        if "audit_logs" in sql
    ]
    assert len(audit_inserts) == 1
    sql, params = audit_inserts[0]
    assert "OVERRIDING SYSTEM VALUE" in sql
    assert isinstance(params, list)
    assert params[0]["id"] == AUDIT_ID
    assert params[0]["action"] == AUDIT_ACTION
    assert params[0]["message"] == AUDIT_MESSAGE


def test_import_without_audit_table_still_succeeds() -> None:
    """Older backups omitted audit_logs; import treats them as empty."""
    db = MagicMock()
    payload = {
        "format": BACKUP_FORMAT,
        "version": BACKUP_VERSION,
        "tables": {name: [] for name in BACKUP_TABLES if name != "audit_logs"},
    }
    result = SystemBackupService(db).import_all(payload)
    assert result["success"] is True
    assert result["counts"]["audit_logs"] == 0
    db.commit.assert_called_once()


def test_failed_import_rolls_back_and_does_not_commit() -> None:
    db = MagicMock()

    def execute(stmt, params=None):
        sql = str(stmt)
        if "INSERT" in sql.upper() and "audit_logs" in sql:
            raise RuntimeError("insert failed")
        return MagicMock()

    db.execute.side_effect = execute
    with pytest.raises(RuntimeError, match="insert failed"):
        SystemBackupService(db).import_all(_payload_with_audit())
    db.rollback.assert_called()
    db.commit.assert_not_called()


def test_system_import_records_audit_after_restore(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    order: list[str] = []

    class FakeBackup:
        def __init__(self, _db: object) -> None:
            pass

        def import_all(self, payload: dict) -> dict:
            order.append("restore")
            assert payload["tables"]["audit_logs"][0]["id"] == AUDIT_ID
            return {"success": True, "message": "ok", "counts": {"audit_logs": 1}}

    def fake_audit(*_args, **_kwargs) -> None:
        order.append("audit")

    monkeypatch.setattr("app.services.system.SystemBackupService", FakeBackup)
    monkeypatch.setattr("app.services.system.record_audit", fake_audit)
    monkeypatch.setattr(
        "app.services.system.invalidate_preference_derived_caches",
        lambda: None,
    )

    result = SystemService(MagicMock()).import_all(_payload_with_audit())
    assert result["success"] is True
    assert order == ["restore", "audit"]


def test_invalid_backup_does_not_touch_audit_table() -> None:
    db = MagicMock()
    with pytest.raises(ValidationAppError):
        SystemBackupService(db).import_all({"format": "nope", "tables": {}})
    db.execute.assert_not_called()
    db.commit.assert_not_called()
