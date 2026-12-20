"""Workload CRUD + generation/export API."""

from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response, status
from fastapi.responses import StreamingResponse
from sqlalchemy import exists, func, select
from sqlalchemy.orm import Session

from app.api.deps import get_db, get_workload_service, pagination_params
from app.core.exceptions import ValidationAppError
from app.core.constants import DEFAULT_WORKLOAD_SLOTS, MAX_WORKLOAD_SLOTS
from app.core.ttl_cache import GENERATE_CACHE_TTL_S, workload_generate_cache
from app.models.offerings import CourseOffering, TeachingAssignment
from app.utils.http import safe_download_filename, xlsx_attachment_response
from app.utils.course_kind import is_lab_course_code
from app.schemas.workload import (
    WorkloadAssignmentCreate,
    WorkloadAssignmentListResponse,
    WorkloadAssignmentRead,
    WorkloadAssignmentUpdate,
    WorkloadFinalizeResponse,
    WorkloadSummaryResponse,
)
from app.services.workload import WorkloadService
from app.services.workload_export import export_workload_excel, export_workload_pdf
from app.services.workload_export.excel_export import (
    _filter_workload_by_department,
    _normalize_department_code,
)
from app.services.unassigned_excel import export_unassigned_excel
from app.services.workload_generation import WorkloadGenerationService
from app.services.workload_generation.models import GeneratedWorkload, WorkloadUnassignedOffering
from app.services.audit import record_audit

router = APIRouter(prefix="/workload", tags=["workload"])


def _workload_payload(workload: GeneratedWorkload) -> dict:
    return {
        "term_id": workload.term_id,
        "term_name": workload.term_name,
        "max_slots": workload.max_slots,
        "unassigned_offering_count": workload.unassigned_offering_count,
        "unassigned_offerings": [
            {
                "offering_id": item.offering_id,
                "course_code": item.course_code,
                "course_title": item.course_title,
                "section_code": item.section_code,
                "course_type": item.course_type,
                "credit_hours": (
                    float(item.credit_hours) if item.credit_hours is not None else None
                ),
                "students": item.students,
                "offering_group": item.offering_group,
                "batch_label": item.batch_label,
            }
            for item in workload.unassigned_offerings
        ],
        "people": [
            {
                "serial_no": p.serial_no,
                "assignee_id": p.assignee_id,
                "faculty_id": p.faculty_id,
                "name": p.name,
                "designation": p.designation,
                "department_code": p.department_code,
                "pref1_count": p.pref1_count,
                "pref2_count": p.pref2_count,
                "total_credit_hours": float(p.total_credit_hours),
                "max_courses": p.max_courses,
                "slots": [
                    {
                        "course_no": s.course_no,
                        "course_code": s.course_code,
                        "course_title": s.course_title,
                        "section_code": s.section_code,
                        "course_type": s.course_type,
                        "credit_hours": (
                            float(s.credit_hours) if s.credit_hours is not None else None
                        ),
                        "students": s.students,
                        "offering_id": s.offering_id,
                        "is_visiting": s.is_visiting,
                        "load_level": s.load_level,
                        "load_message": s.load_message,
                    }
                    for s in p.slots
                ],
            }
            for p in workload.people
        ],
    }


@router.get("/summary", response_model=WorkloadSummaryResponse)
def workload_summary(
    term_id: int = Query(..., gt=0),
    service: WorkloadService = Depends(get_workload_service),
) -> WorkloadSummaryResponse:
    """Faculty credit/offering totals for a term (replaces Excel Workload-Overall)."""
    return service.summary(term_id)


@router.get("/unassigned-count")
def unassigned_offering_count(
    term_id: int = Query(..., gt=0),
    db: Session = Depends(get_db),
) -> dict:
    """Lightweight count of offerings still missing Preference 1."""
    has_pref1 = exists().where(
        TeachingAssignment.offering_id == CourseOffering.id,
        TeachingAssignment.preference_rank == 1,
    )
    count = db.scalar(
        select(func.count())
        .select_from(CourseOffering)
        .where(CourseOffering.term_id == term_id, ~has_pref1)
    )
    return {"term_id": term_id, "unassigned_offering_count": int(count or 0)}


@router.get("/generate")
def generate_workload(
    term_id: int = Query(..., gt=0),
    max_slots: int = Query(DEFAULT_WORKLOAD_SLOTS, ge=1, le=MAX_WORKLOAD_SLOTS),
    db: Session = Depends(get_db),
) -> dict:
    """
    Derive Workload-Overall / Final structures from primary assignments
    (Excel-equivalent generation; does not modify Preferences data).
    """
    cache_key = f"generate:{term_id}:{max_slots}"
    cached = workload_generate_cache.get(cache_key)
    if isinstance(cached, dict):
        return cached

    workload = WorkloadGenerationService(db).generate(term_id, max_slots=max_slots)
    payload = _workload_payload(workload)
    workload_generate_cache.set(cache_key, payload, ttl_s=GENERATE_CACHE_TTL_S)
    return payload


@router.get("/export/excel")
def export_excel(
    term_id: int = Query(..., gt=0),
    max_slots: int = Query(DEFAULT_WORKLOAD_SLOTS, ge=1, le=MAX_WORKLOAD_SLOTS),
    department_code: str | None = Query(
        None,
        description="Optional faculty department filter (CS, SH, EE_CE). Omit for all.",
    ),
    db: Session = Depends(get_db),
) -> StreamingResponse:
    """Download Excel workbook with Workload-Final + Workload-Overall sheets."""
    workload = WorkloadGenerationService(db).generate(term_id, max_slots=max_slots)
    dept = _normalize_department_code(department_code)
    scoped = _filter_workload_by_department(workload, department_code)
    if dept and not scoped.people:
        raise ValidationAppError(
            f"No faculty matched department {dept} for this term",
            details={"term_id": term_id, "department_code": dept},
        )
    content = export_workload_excel(scoped, department_code=dept)
    stem = f"workload_{workload.term_name}"
    fallback = f"workload_{workload.term_id}"
    if dept:
        stem = f"{stem}_{dept}"
        fallback = f"{fallback}_{dept}"
    filename = safe_download_filename(stem, fallback=fallback, extension=".xlsx")
    record_audit(
        db,
        action="workload.exported",
        message=f"Exported {filename}",
        entity_type="term",
        entity_id=workload.term_id,
        details={
            "format": "excel",
            "filename": filename,
            "department_code": dept,
        },
        commit=True,
    )
    return StreamingResponse(
        iter([content]),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


def _filter_unassigned(
    rows: list[WorkloadUnassignedOffering],
    *,
    kind: str | None,
    offering_group: str | None,
) -> list[WorkloadUnassignedOffering]:
    filtered = list(rows)
    kind_norm = (kind or "all").strip().lower()
    if kind_norm in {"labs", "lab"}:
        filtered = [row for row in filtered if is_lab_course_code(row.course_code)]
    elif kind_norm in {"courses", "course", "theory"}:
        filtered = [row for row in filtered if not is_lab_course_code(row.course_code)]

    group_norm = (offering_group or "all").strip().lower()
    if group_norm and group_norm not in {"", "all", "*"}:
        if group_norm == "ms_cs":
            filtered = [
                row
                for row in filtered
                if row.offering_group in {"ms_cs", "graduate"}
            ]
        else:
            filtered = [row for row in filtered if row.offering_group == group_norm]
    return filtered


@router.get("/export/unassigned/excel")
def export_unassigned_excel_file(
    term_id: int = Query(..., gt=0),
    max_slots: int = Query(DEFAULT_WORKLOAD_SLOTS, ge=1, le=MAX_WORKLOAD_SLOTS),
    kind: str | None = Query(
        None,
        pattern="^(all|labs|courses)$",
        description="all | labs | courses",
    ),
    offering_group: str | None = Query(
        None,
        description="all | regular | repeat | ms_cs | ms_ds",
    ),
    db: Session = Depends(get_db),
) -> Response:
    """Download Excel of offerings missing Pref 1 (same filters as Unassigned page)."""
    workload = WorkloadGenerationService(db).generate(term_id, max_slots=max_slots)
    rows = _filter_unassigned(
        list(workload.unassigned_offerings),
        kind=kind,
        offering_group=offering_group,
    )
    content = export_unassigned_excel(rows, term_name=workload.term_name)
    bits = [f"unassigned_{workload.term_name}"]
    fallback_bits = [f"unassigned_{workload.term_id}"]
    if kind and kind != "all":
        bits.append(kind)
        fallback_bits.append(kind)
    if offering_group and offering_group not in {"", "all"}:
        bits.append(offering_group)
        fallback_bits.append(offering_group)
    filename = safe_download_filename(
        "_".join(bits),
        fallback="_".join(fallback_bits),
        extension=".xlsx",
    )
    return xlsx_attachment_response(content=content, filename=filename)


@router.get("/export/pdf")
def export_pdf(
    term_id: int = Query(..., gt=0),
    max_slots: int = Query(DEFAULT_WORKLOAD_SLOTS, ge=1, le=MAX_WORKLOAD_SLOTS),
    db: Session = Depends(get_db),
) -> StreamingResponse:
    """Download PDF with Final then Overall pages (landscape)."""
    workload = WorkloadGenerationService(db).generate(term_id, max_slots=max_slots)
    content = export_workload_pdf(workload)
    filename = safe_download_filename(
        f"workload_{workload.term_name}",
        fallback=f"workload_{workload.term_id}",
        extension=".pdf",
    )
    record_audit(
        db,
        action="workload.exported",
        message=f"Exported {filename}",
        entity_type="term",
        entity_id=workload.term_id,
        details={"format": "pdf", "filename": filename},
        commit=True,
    )
    return StreamingResponse(
        iter([content]),
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.post("/finalize", response_model=WorkloadFinalizeResponse)
def finalize_workload(
    term_id: int = Query(..., gt=0),
    service: WorkloadService = Depends(get_workload_service),
) -> WorkloadFinalizeResponse:
    """
    Lightweight finalize signal for a term: marks a draft term active.

    Does not rewrite teaching assignments — Excel/PDF exports remain the
    source of truth for the finalized workload, generated on demand from
    primary (rank 1) preferences.
    """
    return service.finalize(term_id)


@router.get("", response_model=WorkloadAssignmentListResponse)
def list_workload_assignments(
    pagination: Annotated[tuple[int, int], Depends(pagination_params)],
    term_id: int | None = Query(None, gt=0),
    offering_id: int | None = Query(None, gt=0),
    assignee_id: int | None = Query(None, gt=0),
    faculty_id: int | None = Query(None, gt=0),
    preference_rank: int | None = Query(None, ge=1, le=2),
    service: WorkloadService = Depends(get_workload_service),
) -> WorkloadAssignmentListResponse:
    skip, limit = pagination
    return service.list_assignments(
        skip=skip,
        limit=limit,
        term_id=term_id,
        offering_id=offering_id,
        assignee_id=assignee_id,
        faculty_id=faculty_id,
        preference_rank=preference_rank,
    )


@router.get("/{assignment_id}", response_model=WorkloadAssignmentRead)
def get_workload_assignment(
    assignment_id: int,
    service: WorkloadService = Depends(get_workload_service),
) -> WorkloadAssignmentRead:
    return service.get_assignment(assignment_id)


@router.post(
    "",
    response_model=WorkloadAssignmentRead,
    status_code=status.HTTP_201_CREATED,
)
def create_workload_assignment(
    payload: WorkloadAssignmentCreate,
    service: WorkloadService = Depends(get_workload_service),
) -> WorkloadAssignmentRead:
    return service.create_assignment(payload)


@router.put("/{assignment_id}", response_model=WorkloadAssignmentRead)
def update_workload_assignment(
    assignment_id: int,
    payload: WorkloadAssignmentUpdate,
    service: WorkloadService = Depends(get_workload_service),
) -> WorkloadAssignmentRead:
    return service.update_assignment(assignment_id, payload)


@router.delete("/{assignment_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_workload_assignment(
    assignment_id: int,
    service: WorkloadService = Depends(get_workload_service),
) -> Response:
    service.delete_assignment(assignment_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
