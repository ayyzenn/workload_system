"""Schemas for Excel import API."""

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field

from app.models.enums import TermSeason


class ExcelImportRequestMeta(BaseModel):
    term_name: str = Field(..., min_length=3, max_length=64)
    season: TermSeason
    year: int = Field(..., ge=2000, le=2100)
    dry_run: bool = False
    mode: str = Field(
        default="best_effort",
        pattern="^(best_effort|strict)$",
        description="best_effort inserts valid new rows; strict aborts commit if any error",
    )


class ImportIssueRead(BaseModel):
    severity: str
    sheet: str
    row: int | None = None
    column: str | None = None
    code: str
    message: str
    raw_value: Any = None


class StepStatsRead(BaseModel):
    step: str
    inserted: int
    skipped_existing: int
    skipped_invalid: int


class ExcelImportReportRead(BaseModel):
    success: bool
    dry_run: bool
    mode: str
    source_file: str
    started_at: datetime
    finished_at: datetime
    term_name: str
    stats: list[StepStatsRead]
    issues: list[ImportIssueRead]
    summary: dict[str, int]
