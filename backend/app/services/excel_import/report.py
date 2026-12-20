"""Excel import result / error report models."""

from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


class IssueSeverity(str, Enum):
    error = "error"
    warning = "warning"
    info = "info"


class ImportIssue(BaseModel):
    severity: IssueSeverity
    sheet: str
    row: int | None = None
    column: str | None = None
    code: str
    message: str
    raw_value: Any = None


class StepStats(BaseModel):
    step: str
    inserted: int = 0
    skipped_existing: int = 0
    skipped_invalid: int = 0


class ImportReport(BaseModel):
    success: bool
    dry_run: bool
    mode: str
    source_file: str
    started_at: datetime
    finished_at: datetime
    term_name: str
    stats: list[StepStats] = Field(default_factory=list)
    issues: list[ImportIssue] = Field(default_factory=list)
    summary: dict[str, int] = Field(default_factory=dict)

    def add_issue(self, issue: ImportIssue) -> None:
        self.issues.append(issue)

    def error_count(self) -> int:
        return sum(1 for i in self.issues if i.severity == IssueSeverity.error)

    def warning_count(self) -> int:
        return sum(1 for i in self.issues if i.severity == IssueSeverity.warning)

    def finalize(self) -> None:
        self.finished_at = datetime.now(timezone.utc)
        inserted = sum(s.inserted for s in self.stats)
        skipped_existing = sum(s.skipped_existing for s in self.stats)
        skipped_invalid = sum(s.skipped_invalid for s in self.stats)
        self.summary = {
            "errors": self.error_count(),
            "warnings": self.warning_count(),
            "inserted": inserted,
            "skipped_existing": skipped_existing,
            "skipped_invalid": skipped_invalid,
        }
        # Success means no errors; skipped existing is OK.
        self.success = self.error_count() == 0


def new_report(*, source_file: str, term_name: str, dry_run: bool, mode: str) -> ImportReport:
    now = datetime.now(timezone.utc)
    return ImportReport(
        success=False,
        dry_run=dry_run,
        mode=mode,
        source_file=source_file,
        started_at=now,
        finished_at=now,
        term_name=term_name,
    )
