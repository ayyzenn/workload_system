"""System / admin API (backup + reset)."""

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.api.deps import get_db, require_admin
from app.schemas.system import (
    SystemBackupExportResult,
    SystemBackupImportRequest,
    SystemBackupImportResult,
    SystemResetRequest,
    SystemResetResult,
)
from app.services.system import SystemService

router = APIRouter(prefix="/system", tags=["system"])


@router.post(
    "/export",
    response_model=SystemBackupExportResult,
    status_code=status.HTTP_200_OK,
    summary="Export full system backup to backup/settings/",
)
def export_all(db: Session = Depends(get_db)) -> SystemBackupExportResult:
    result = SystemService(db).export_all()
    return SystemBackupExportResult(**result)


@router.post(
    "/import",
    response_model=SystemBackupImportResult,
    status_code=status.HTTP_200_OK,
    summary="Import full system configuration",
)
def import_all(
    payload: SystemBackupImportRequest,
    db: Session = Depends(get_db),
) -> SystemBackupImportResult:
    result = SystemService(db).import_all(payload.payload)
    return SystemBackupImportResult(**result)


@router.post(
    "/reset",
    response_model=SystemResetResult,
    status_code=status.HTTP_200_OK,
    summary="Reset all application data",
    dependencies=[Depends(require_admin)],
)
def reset_all_data(
    payload: SystemResetRequest,
    db: Session = Depends(get_db),
) -> SystemResetResult:
    """
    Wipe **all** application data: catalog, faculty, preferences, workload,
    electives, rules, terms, and audit history.

    This is a full database reset, not a semester-only clear. Restore from a
    Settings backup export if the data is needed again. Requires
    confirm = \"RESET_ALL_DATA\" and an administrator Bearer token.
    """
    result = SystemService(db).reset_all_data(payload.confirm)
    return SystemResetResult(**result)
