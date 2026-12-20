"""Preferences CRUD API (course offerings + teacher preference board)."""

import json
from typing import Annotated, Any

from fastapi import APIRouter, Depends, File, Query, Response, UploadFile, status

from app.api.deps import get_preference_service, pagination_params
from app.core.config import get_settings
from app.core.exceptions import ValidationAppError
from app.schemas.preferences import (
    PreferenceBackupExportResult,
    PreferenceBoardReorder,
    PreferenceBoardResponse,
    PreferenceBoardRowPatchResponse,
    PreferenceBoardRowUpdate,
    PreferenceCopyRequest,
    PreferenceCreate,
    PreferenceDraftCreate,
    PreferenceDraftListResponse,
    PreferenceDraftRead,
    PreferenceImportReport,
    PreferenceListResponse,
    PreferenceRead,
    PreferenceUnassignRequest,
    PreferenceUnassignResult,
    PreferenceUpdate,
)
from app.services.preference_board_excel import parse_entry_year_filters
from app.services.preferences import PreferenceService
from app.utils.http import download_filename_stamp, safe_download_filename

router = APIRouter(prefix="/preferences", tags=["preferences"])


@router.get("/board", response_model=PreferenceBoardResponse)
def get_preference_board(
    term_id: int = Query(..., gt=0),
    service: PreferenceService = Depends(get_preference_service),
) -> PreferenceBoardResponse:
    from app.core.ttl_cache import (
        BOARD_CACHE_TTL_S,
        preference_board_cache,
    )

    cache_key = f"board:{term_id}"
    cached = preference_board_cache.get(cache_key)
    if isinstance(cached, PreferenceBoardResponse):
        return cached
    board = service.get_board(term_id)
    preference_board_cache.set(cache_key, board, ttl_s=BOARD_CACHE_TTL_S)
    return board


@router.put("/board/reorder", response_model=PreferenceBoardResponse)
def reorder_preference_board(
    payload: PreferenceBoardReorder,
    service: PreferenceService = Depends(get_preference_service),
) -> PreferenceBoardResponse:
    from app.core.ttl_cache import invalidate_preference_derived_caches

    invalidate_preference_derived_caches()
    return service.reorder_board_rows(payload)


@router.post("/export", response_model=PreferenceBackupExportResult)
def export_preference_board(
    term_id: int = Query(..., gt=0),
    service: PreferenceService = Depends(get_preference_service),
) -> PreferenceBackupExportResult:
    """Save a portable JSON snapshot of the term Preferences board into backup/preferences/."""
    return service.export_board_to_backup(term_id)


@router.post("/export/excel", response_model=PreferenceBackupExportResult)
def export_preference_board_excel(
    term_id: int = Query(..., gt=0),
    batch_id: int | None = Query(None, gt=0),
    department_code: str | None = Query(
        None,
        description="Pref 1 department: CS, SH, or EE_CE.",
    ),
    offering_kind: str | None = Query(
        None,
        description="courses, labs, or both (default).",
    ),
    program_code: str | None = Query(
        None,
        description="Batch program code(s), comma-separated (e.g. CS,SE).",
    ),
    entry_year: int | None = Query(None, ge=2000, le=2100),
    entry_years: str | None = Query(
        None,
        description="Batch entry year(s), comma-separated (e.g. 2025,2026).",
    ),
    type_category: str | None = Query(
        None,
        description="Type category from note: core, elective, supporting, thesis, fyp, nc, other.",
    ),
    type_note: str | None = Query(
        None,
        description="Exact Type/note label, e.g. “BS CS Core” or “BS CS Elec.”.",
    ),
    offering_group: str | None = Query(
        None,
        description="regular, repeat, ms_cs, or ms_ds.",
    ),
    service: PreferenceService = Depends(get_preference_service),
) -> PreferenceBackupExportResult:
    """Save term offerings as Excel into backup/preferences/."""
    return service.export_board_excel_to_backup(
        term_id,
        batch_id=batch_id,
        department_code=department_code,
        offering_kind=offering_kind,
        program_code=program_code,
        entry_years=parse_entry_year_filters(entry_year, entry_years),
        type_category=type_category,
        type_note=type_note,
        offering_group=offering_group,
    )


@router.get("/export/excel/file")
def download_preference_board_excel(
    term_id: int = Query(..., gt=0),
    batch_id: int | None = Query(None, gt=0),
    department_code: str | None = Query(
        None,
        description="Pref 1 department: CS, SH, or EE_CE.",
    ),
    offering_kind: str | None = Query(
        None,
        description="courses, labs, or both (default).",
    ),
    program_code: str | None = Query(
        None,
        description="Batch program code(s), comma-separated (e.g. CS,SE).",
    ),
    entry_year: int | None = Query(None, ge=2000, le=2100),
    entry_years: str | None = Query(
        None,
        description="Batch entry year(s), comma-separated (e.g. 2025,2026).",
    ),
    type_category: str | None = Query(
        None,
        description="Type category from note: core, elective, supporting, thesis, fyp, nc, other.",
    ),
    type_note: str | None = Query(
        None,
        description="Exact Type/note label, e.g. “BS CS Core” or “BS CS Elec.”.",
    ),
    offering_group: str | None = Query(
        None,
        description="regular, repeat, ms_cs, or ms_ds.",
    ),
    service: PreferenceService = Depends(get_preference_service),
) -> Response:
    """Browser download of offerings Excel (same filters as Preferences Filtering)."""
    years = parse_entry_year_filters(entry_year, entry_years)
    content, term_name, filters = service.export_board_excel(
        term_id,
        batch_id=batch_id,
        department_code=department_code,
        offering_kind=offering_kind,
        program_code=program_code,
        entry_years=years,
        type_category=type_category,
        type_note=type_note,
        offering_group=offering_group,
    )
    stamp = download_filename_stamp()
    bits = [f"offerings_{term_name}"]
    fallback_bits = [f"offerings_{term_id}"]
    dept_code = filters.get("department_code")
    kind = str(filters.get("offering_kind") or "both")
    batch_label = filters.get("batch_label")
    program = filters.get("program_code")
    category = filters.get("type_category")
    if isinstance(dept_code, str) and dept_code:
        bits.append(dept_code)
        fallback_bits.append(dept_code)
    if isinstance(program, str) and program:
        bits.append(program)
        fallback_bits.append(program)
    if isinstance(category, str) and category:
        bits.append(category)
        fallback_bits.append(category)
    if kind != "both":
        bits.append(kind)
        fallback_bits.append(kind)
    if isinstance(batch_label, str) and batch_label:
        bits.append(batch_label)
        fallback_bits.append(f"batch_{batch_id}")
    bits.append(stamp)
    fallback_bits.append(stamp)
    filename = safe_download_filename(
        "_".join(bits), fallback="_".join(fallback_bits), extension=".xlsx"
    )
    return Response(
        content=content,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.post("/board/unassign", response_model=PreferenceUnassignResult)
def unassign_preference_assignments(
    payload: PreferenceUnassignRequest,
    service: PreferenceService = Depends(get_preference_service),
) -> PreferenceUnassignResult:
    """Clear Pref 1 / Pref 2 for selected or all offerings."""
    from app.core.ttl_cache import invalidate_preference_derived_caches

    result = service.unassign_preferences(payload)
    invalidate_preference_derived_caches()
    return result


@router.post("/import", response_model=PreferenceImportReport)
async def import_preference_board(
    term_id: int = Query(..., gt=0),
    file: UploadFile = File(...),
    service: PreferenceService = Depends(get_preference_service),
) -> PreferenceImportReport:
    """
    Replace the selected term's Preferences board from a portable JSON export.

    Matching uses course code, section code, batch year+program, and faculty
    display/full name (or department code / placeholder label). Missing faculty
    clear that Pref slot and appear in ``warnings``.
    """
    settings = get_settings()
    raw_bytes = await file.read(settings.max_upload_bytes + 1)
    if len(raw_bytes) > settings.max_upload_bytes:
        raise ValidationAppError(
            "Uploaded file exceeds size limit",
            details={"max_bytes": settings.max_upload_bytes},
        )
    if not raw_bytes:
        raise ValidationAppError("Uploaded file is empty")
    try:
        raw: Any = json.loads(raw_bytes.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValidationAppError(
            "Import file must be UTF-8 JSON",
            details={"filename": file.filename},
        ) from exc
    return service.import_board(term_id, raw)


@router.post("/copy", response_model=PreferenceImportReport)
def copy_preference_board(
    payload: PreferenceCopyRequest,
    service: PreferenceService = Depends(get_preference_service),
) -> PreferenceImportReport:
    """
    Replace the target term's Preferences board with a same-DB copy of the
    source term (stable internal IDs). Source term is left unchanged.
    """
    return service.copy_board(payload.source_term_id, payload.target_term_id)


@router.get("/drafts", response_model=PreferenceDraftListResponse)
def list_preference_drafts(
    term_id: int = Query(..., gt=0),
    service: PreferenceService = Depends(get_preference_service),
) -> PreferenceDraftListResponse:
    return service.list_drafts(term_id)


@router.post(
    "/drafts",
    response_model=PreferenceDraftRead,
    status_code=status.HTTP_201_CREATED,
)
def create_preference_draft(
    payload: PreferenceDraftCreate,
    service: PreferenceService = Depends(get_preference_service),
) -> PreferenceDraftRead:
    return service.create_draft(payload)


@router.post("/drafts/{draft_id}/export", response_model=PreferenceBackupExportResult)
def export_preference_draft(
    draft_id: int,
    service: PreferenceService = Depends(get_preference_service),
) -> PreferenceBackupExportResult:
    """Save a draft as portable Preferences JSON into backup/preferences/."""
    return service.export_draft_to_backup(draft_id)


@router.post("/drafts/{draft_id}/load", response_model=PreferenceBoardResponse)
def load_preference_draft(
    draft_id: int,
    service: PreferenceService = Depends(get_preference_service),
) -> PreferenceBoardResponse:
    return service.load_draft(draft_id)


@router.delete("/drafts/{draft_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_preference_draft(
    draft_id: int,
    service: PreferenceService = Depends(get_preference_service),
) -> Response:
    service.delete_draft(draft_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.patch("/{preference_id}/board-row", response_model=PreferenceBoardRowPatchResponse)
def update_preference_board_row(
    preference_id: int,
    payload: PreferenceBoardRowUpdate,
    service: PreferenceService = Depends(get_preference_service),
) -> PreferenceBoardRowPatchResponse:
    from app.core.ttl_cache import invalidate_preference_derived_caches

    result = service.update_board_row(preference_id, payload)
    invalidate_preference_derived_caches()
    return result


@router.get("", response_model=PreferenceListResponse)
def list_preferences(
    pagination: Annotated[tuple[int, int], Depends(pagination_params)],
    term_id: int | None = Query(None, gt=0),
    course_id: int | None = Query(None, gt=0),
    section_id: int | None = Query(None, gt=0),
    batch_id: int | None = Query(None, gt=0),
    assignee_id: int | None = Query(None, gt=0),
    service: PreferenceService = Depends(get_preference_service),
) -> PreferenceListResponse:
    skip, limit = pagination
    return service.list_preferences(
        skip=skip,
        limit=limit,
        term_id=term_id,
        course_id=course_id,
        section_id=section_id,
        batch_id=batch_id,
        assignee_id=assignee_id,
    )


@router.get("/{preference_id}", response_model=PreferenceRead)
def get_preference(
    preference_id: int,
    service: PreferenceService = Depends(get_preference_service),
) -> PreferenceRead:
    return service.get_preference(preference_id)


@router.post("", response_model=PreferenceRead, status_code=status.HTTP_201_CREATED)
def create_preference(
    payload: PreferenceCreate,
    service: PreferenceService = Depends(get_preference_service),
) -> PreferenceRead:
    return service.create_preference(payload)


@router.put("/{preference_id}", response_model=PreferenceRead)
def update_preference(
    preference_id: int,
    payload: PreferenceUpdate,
    service: PreferenceService = Depends(get_preference_service),
) -> PreferenceRead:
    return service.update_preference(preference_id, payload)


@router.delete("/{preference_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_preference(
    preference_id: int,
    service: PreferenceService = Depends(get_preference_service),
) -> Response:
    service.delete_preference(preference_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
