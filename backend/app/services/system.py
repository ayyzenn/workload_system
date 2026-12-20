"""System-level operations (destructive reset, backup export/import)."""

from __future__ import annotations

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.exceptions import ValidationAppError
from app.core.ttl_cache import invalidate_preference_derived_caches
from app.services.audit import record_audit
from app.services.system_backup import BACKUP_TABLES, SystemBackupService

RESET_TABLES: tuple[str, ...] = BACKUP_TABLES
# Intentionally the full backup set: Reset is a complete wipe, not a
# catalog-preserving semester clear.

RESET_CONFIRM_PHRASE = "RESET_ALL_DATA"


class SystemService:
    def __init__(self, db: Session) -> None:
        self.db = db

    def reset_all_data(self, confirm: str) -> dict:
        if confirm != RESET_CONFIRM_PHRASE:
            raise ValidationAppError(
                f'Confirmation phrase must be exactly "{RESET_CONFIRM_PHRASE}"',
                details={"expected": RESET_CONFIRM_PHRASE},
            )

        table_list = ", ".join(RESET_TABLES)
        self.db.execute(
            text(f"TRUNCATE TABLE {table_list} RESTART IDENTITY CASCADE")
        )
        self.db.commit()
        invalidate_preference_derived_caches()

        record_audit(
            self.db,
            action="system.reset",
            message="Wiped all application data (full database reset)",
            entity_type="system",
            details={
                "truncated_tables": list(RESET_TABLES),
            },
            commit=True,
        )

        return {
            "success": True,
            "message": (
                "All application data was wiped: departments, courses, faculty, "
                "preferences, workload, electives, rules, and audit history. "
                "Restore from a backup export if you need the data back."
            ),
            "truncated_tables": list(RESET_TABLES),
            "preserved_tables": [],
        }

    def export_all(self) -> dict:
        return SystemBackupService(self.db).export_all()

    def import_all(self, payload: dict) -> dict:
        result = SystemBackupService(self.db).import_all(payload)
        invalidate_preference_derived_caches()
        record_audit(
            self.db,
            action="system.import",
            message="Imported full system backup",
            entity_type="system",
            details={
                "counts": result.get("counts") or {},
                "format": payload.get("format"),
                "version": payload.get("version"),
            },
            commit=True,
        )
        return result
