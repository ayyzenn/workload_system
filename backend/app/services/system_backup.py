"""System-wide backup export/import for persistent configuration data."""

from __future__ import annotations

from datetime import date, datetime, timezone
from decimal import Decimal
from typing import Any
from zoneinfo import ZoneInfo

from psycopg.types.json import Jsonb
from sqlalchemy import JSON, Numeric, Table, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Session
from sqlalchemy.sql.sqltypes import Date, DateTime

import app.models  # noqa: F401  # Ensure all ORM tables are registered.
from app.core.exceptions import ValidationAppError
from app.db.base import Base
from app.utils.backup_storage import settings_backup_dir, write_json_backup

BACKUP_FORMAT = "fwms.system_backup"
BACKUP_VERSION = 1
BACKUP_TZ = ZoneInfo("Asia/Karachi")


def _local_now() -> datetime:
    """Wall-clock time in Asia/Karachi (Pakistan Standard Time, UTC+5)."""
    return datetime.now(BACKUP_TZ)


def _backup_filename_stamp(when: datetime) -> str:
    """12-hour stamp, e.g. 2026-07-28_10-30-15_PM."""
    return when.astimezone(BACKUP_TZ).strftime("%Y-%m-%d_%I-%M-%S_%p")


def _backup_exported_at_label(when: datetime) -> str:
    """Human-readable 12-hour Pakistan timestamp for backup metadata."""
    local = when.astimezone(BACKUP_TZ)
    return local.strftime("%Y-%m-%d %I:%M:%S %p %Z").strip()

# Full product state including audit history.
BACKUP_TABLES: tuple[str, ...] = (
    "departments",
    "programs",
    "faculty_ranks",
    "role_types",
    "curriculum_slots",
    "terms",
    "courses",
    "course_type_tags",
    "sections",
    "faculty",
    "assignees",
    "batches",
    "faculty_roles",
    "batch_advisors",
    "course_prerequisites",
    "course_prerequisite_programs",
    "course_type_assignments",
    "workload_rule_definitions",
    "workload_rule_values",
    "faculty_constraint_overrides",
    "course_offerings",
    "teaching_assignments",
    "preference_drafts",
    "elective_offerings_history",
    "planned_core_strengths",
    "planned_core_strength_breakdowns",
    "audit_logs",
)

# Older backups omitted these; import treats them as empty rather than failing.
OPTIONAL_BACKUP_TABLES: frozenset[str] = frozenset({"audit_logs"})


def _encode_value(value: Any) -> Any:
    if isinstance(value, datetime):
        return value.isoformat()
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, Decimal):
        return str(value)
    return value


def _decode_value(column, value: Any) -> Any:
    if value is None:
        return None
    if isinstance(column.type, DateTime) and isinstance(value, str):
        return datetime.fromisoformat(value)
    if isinstance(column.type, Date) and isinstance(value, str):
        return date.fromisoformat(value)
    if isinstance(column.type, Numeric):
        return Decimal(str(value))
    # Raw text() inserts do not auto-adapt Python dict/list (or JSON scalars)
    # for JSON/JSONB columns — wrap for psycopg.
    if isinstance(column.type, (JSON, JSONB)):
        return Jsonb(value)
    return value


def _table_or_error(table_name: str) -> Table:
    table = Base.metadata.tables.get(table_name)
    if table is None:
        raise ValidationAppError(
            f"Backup table '{table_name}' is not available in metadata",
            details={"table": table_name},
        )
    return table


def _quote_ident(name: str) -> str:
    return '"' + name.replace('"', '""') + '"'


def _insert_rows_with_optional_override(
    db: Session,
    table: Table,
    rows: list[dict[str, Any]],
    *,
    override_system_value: bool,
) -> None:
    if not rows:
        return
    ordered_cols = [column.name for column in table.columns if column.name in rows[0]]
    if not ordered_cols:
        return
    column_list = ", ".join(_quote_ident(col) for col in ordered_cols)
    values_list = ", ".join(f":{col}" for col in ordered_cols)
    override_clause = " OVERRIDING SYSTEM VALUE" if override_system_value else ""
    sql = (
        f"INSERT INTO {_quote_ident(table.name)} ({column_list})"
        f"{override_clause} VALUES ({values_list})"
    )
    stmt = text(sql)
    payload = [{col: row.get(col) for col in ordered_cols} for row in rows]
    db.execute(stmt, payload)


def _sync_identity_sequences(db: Session, table_names: tuple[str, ...]) -> None:
    """Advance identity sequences to MAX(id) after restoring explicit ids.

    Backup import uses ``OVERRIDING SYSTEM VALUE``, which does not bump sequences.
    Without this, the next insert can collide on primary keys (409 integrity_error).
    """
    for table_name in table_names:
        table = Base.metadata.tables.get(table_name)
        if table is None or "id" not in table.columns:
            continue
        # Only sync when ``id`` is an identity/serial-backed column.
        id_col = table.columns["id"]
        if getattr(id_col, "identity", None) is None and not bool(
            getattr(id_col, "autoincrement", False)
        ):
            # Still attempt sync when a sequence exists for this column.
            pass
        quoted_table = _quote_ident(table_name)
        db.execute(
            text(
                f"""
                DO $$
                DECLARE
                    seq_name text;
                    max_id bigint;
                BEGIN
                    seq_name := pg_get_serial_sequence('public.{table_name}', 'id');
                    IF seq_name IS NULL THEN
                        RETURN;
                    END IF;
                    EXECUTE 'SELECT MAX(id) FROM {quoted_table}' INTO max_id;
                    IF max_id IS NULL THEN
                        PERFORM setval(seq_name, 1, false);
                    ELSE
                        PERFORM setval(seq_name, max_id, true);
                    END IF;
                END $$;
                """
            )
        )


class SystemBackupService:
    def __init__(self, db: Session) -> None:
        self.db = db

    def build_payload(self) -> dict[str, Any]:
        tables: dict[str, list[dict[str, Any]]] = {}
        counts: dict[str, int] = {}

        for table_name in BACKUP_TABLES:
            table = _table_or_error(table_name)
            pk_cols = list(table.primary_key.columns)
            stmt = table.select()
            if pk_cols:
                stmt = stmt.order_by(*pk_cols)
            rows = self.db.execute(stmt).mappings().all()
            payload_rows: list[dict[str, Any]] = []
            for row in rows:
                payload_rows.append({key: _encode_value(val) for key, val in row.items()})
            tables[table_name] = payload_rows
            counts[table_name] = len(payload_rows)

        return {
            "format": BACKUP_FORMAT,
            "version": BACKUP_VERSION,
            "exported_at": _backup_exported_at_label(_local_now()),
            "tables": tables,
            "counts": counts,
        }

    def export_all(self) -> dict[str, Any]:
        """Write a full DB configuration backup into ``backup/settings/``."""
        when = _local_now()
        payload = self.build_payload()
        payload["exported_at"] = _backup_exported_at_label(when)
        stamp = _backup_filename_stamp(when)
        filename = f"fwms-backup-{stamp}.json"
        written = write_json_backup(settings_backup_dir(), filename, payload)

        return {
            "success": True,
            "message": f"Backup saved to {written['path']}",
            "path": written["path"],
            "filename": written["filename"],
            "counts": payload["counts"],
            "exported_at": payload["exported_at"],
        }

    def import_all(self, payload: dict[str, Any]) -> dict[str, Any]:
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
        table_payload = payload.get("tables")
        if not isinstance(table_payload, dict):
            raise ValidationAppError("Backup payload must include a tables object")

        missing = [
            name
            for name in BACKUP_TABLES
            if name not in table_payload and name not in OPTIONAL_BACKUP_TABLES
        ]
        if missing:
            raise ValidationAppError(
                "Backup payload is missing required tables",
                details={"missing_tables": missing},
            )

        try:
            table_list = ", ".join(BACKUP_TABLES)
            self.db.execute(text(f"TRUNCATE TABLE {table_list} RESTART IDENTITY CASCADE"))

            counts: dict[str, int] = {}
            for table_name in BACKUP_TABLES:
                rows = table_payload.get(table_name, [])
                if rows is None:
                    rows = []
                if not isinstance(rows, list):
                    raise ValidationAppError(
                        f"Table '{table_name}' must be an array in backup payload"
                    )
                table = _table_or_error(table_name)
                column_map = {column.name: column for column in table.columns}
                prepared_rows: list[dict[str, Any]] = []
                for raw in rows:
                    if not isinstance(raw, dict):
                        raise ValidationAppError(
                            f"Table '{table_name}' contains a non-object row"
                        )
                    item: dict[str, Any] = {}
                    for key, value in raw.items():
                        column = column_map.get(key)
                        if column is None:
                            continue
                        item[key] = _decode_value(column, value)
                    prepared_rows.append(item)
                if prepared_rows:
                    # PostgreSQL identity columns are GENERATED ALWAYS, so restores
                    # that carry explicit ids must override system-generated values.
                    identity_cols = [
                        column.name
                        for column in table.columns
                        if getattr(column, "identity", None) is not None
                    ]
                    override_system_value = bool(identity_cols) and any(
                        any(col in row for col in identity_cols)
                        for row in prepared_rows
                    )
                    _insert_rows_with_optional_override(
                        self.db,
                        table,
                        prepared_rows,
                        override_system_value=override_system_value,
                    )
                counts[table_name] = len(prepared_rows)

            # Keep identity counters ahead of restored ids so later CRUD works.
            _sync_identity_sequences(self.db, BACKUP_TABLES)
            self.db.commit()
        except Exception:
            self.db.rollback()
            raise

        return {
            "success": True,
            "message": "Backup imported successfully.",
            "counts": counts,
        }
