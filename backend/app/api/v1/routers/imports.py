"""Excel import API."""

import tempfile
from pathlib import Path

from fastapi import APIRouter, Depends, File, Form, UploadFile, status
from sqlalchemy.orm import Session

from app.api.deps import get_db
from app.core.config import settings
from app.core.constants import (
    IMPORT_MODES,
    XLSX_MAGIC,
    XLSX_SUFFIXES,
    YEAR_MAX,
    YEAR_MIN,
)
from app.core.exceptions import ValidationAppError
from app.models.enums import TermSeason
from app.schemas.imports import ExcelImportReportRead
from app.services.excel_import import ExcelImportService
from app.services.course_import import CourseCatalogImportService

router = APIRouter(prefix="/imports", tags=["imports"])


@router.post(
    "/excel",
    response_model=ExcelImportReportRead,
    status_code=status.HTTP_200_OK,
)
async def import_excel(
    file: UploadFile = File(...),
    term_name: str = Form(...),
    season: TermSeason = Form(...),
    year: int = Form(...),
    dry_run: bool = Form(False),
    mode: str = Form("best_effort"),
    db: Session = Depends(get_db),
) -> ExcelImportReportRead:
    """
    Import an FWMS workbook.

    Safety: existing natural-key rows are never updated. They are skipped and
    listed in the report. Use dry_run=true to validate without committing.
    """
    filename = file.filename or "upload.xlsx"
    suffix = "." + filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    if suffix not in XLSX_SUFFIXES:
        raise ValidationAppError(
            "Only .xlsx workbooks are supported",
            details={"filename": filename},
        )
    if mode not in IMPORT_MODES:
        raise ValidationAppError(
            "mode must be best_effort or strict",
            details={"mode": mode},
        )
    if year < YEAR_MIN or year > YEAR_MAX:
        raise ValidationAppError("year out of range", details={"year": year})

    raw = await file.read(settings.max_upload_bytes + 1)
    if len(raw) > settings.max_upload_bytes:
        raise ValidationAppError(
            "Uploaded file exceeds size limit",
            details={"max_bytes": settings.max_upload_bytes},
        )
    if not raw:
        raise ValidationAppError("Uploaded file is empty")
    if not raw.startswith(XLSX_MAGIC):
        raise ValidationAppError(
            "Uploaded file is not a valid .xlsx workbook",
            details={"filename": filename},
        )

    with tempfile.NamedTemporaryFile(suffix=".xlsx", delete=False) as tmp:
        tmp.write(raw)
        tmp_path = Path(tmp.name)

    try:
        report = ExcelImportService(db).import_workbook(
            file_path=tmp_path,
            term_name=term_name.strip(),
            season=season,
            year=year,
            dry_run=dry_run,
            mode=mode,
        )
    finally:
        tmp_path.unlink(missing_ok=True)

    # Preserve original filename in report
    report.source_file = filename
    return ExcelImportReportRead.model_validate(report.model_dump())


@router.post(
    "/courses",
    response_model=ExcelImportReportRead,
    status_code=status.HTTP_200_OK,
)
async def import_courses_catalog(
    file: UploadFile = File(...),
    dry_run: bool = Form(False),
    db: Session = Depends(get_db),
) -> ExcelImportReportRead:
    """
    Import only the Courses sheet into the permanent course catalog.

    Existing courses (by code) are skipped with a clear
    "already entered" message — never overwritten.
    """
    filename = file.filename or "upload.xlsx"
    suffix = "." + filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    if suffix not in XLSX_SUFFIXES:
        raise ValidationAppError(
            "Only .xlsx workbooks are supported",
            details={"filename": filename},
        )

    raw = await file.read(settings.max_upload_bytes + 1)
    if len(raw) > settings.max_upload_bytes:
        raise ValidationAppError(
            "Uploaded file exceeds size limit",
            details={"max_bytes": settings.max_upload_bytes},
        )
    if not raw:
        raise ValidationAppError("Uploaded file is empty")
    if not raw.startswith(XLSX_MAGIC):
        raise ValidationAppError(
            "Uploaded file is not a valid .xlsx workbook",
            details={"filename": filename},
        )

    with tempfile.NamedTemporaryFile(suffix=".xlsx", delete=False) as tmp:
        tmp.write(raw)
        tmp_path = Path(tmp.name)

    try:
        report = CourseCatalogImportService(db).import_courses(
            file_path=tmp_path,
            dry_run=dry_run,
        )
    finally:
        tmp_path.unlink(missing_ok=True)

    report.source_file = filename
    return ExcelImportReportRead.model_validate(report.model_dump())
