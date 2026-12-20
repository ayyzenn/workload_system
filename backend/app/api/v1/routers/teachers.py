"""Teachers CRUD API (Faculty table)."""

from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response, status

from app.api.deps import get_teacher_service, pagination_params
from app.schemas.teachers import (
    TeacherCreate,
    TeacherListResponse,
    TeacherRead,
    TeacherUpdate,
)
from app.services.teachers import TeacherService
from app.utils.http import (
    download_filename_stamp,
    safe_download_filename,
    xlsx_attachment_response,
)

router = APIRouter(prefix="/teachers", tags=["teachers"])


@router.get("", response_model=TeacherListResponse)
def list_teachers(
    pagination: Annotated[tuple[int, int], Depends(pagination_params)],
    department_id: int | None = Query(None, gt=0),
    is_active: bool | None = Query(None),
    q: str | None = Query(None, max_length=160),
    service: TeacherService = Depends(get_teacher_service),
) -> TeacherListResponse:
    skip, limit = pagination
    return service.list_teachers(
        skip=skip,
        limit=limit,
        department_id=department_id,
        is_active=is_active,
        q=q,
    )


@router.get("/export/excel")
def export_teachers_excel(
    department_id: int | None = Query(None, gt=0),
    is_active: bool | None = Query(None),
    q: str | None = Query(None, max_length=160),
    service: TeacherService = Depends(get_teacher_service),
) -> Response:
    """Download Faculty Excel using the same filters as the list page."""
    content, _count = service.export_excel(
        department_id=department_id,
        is_active=is_active,
        q=q,
    )
    stamp = download_filename_stamp()
    bits = ["faculty"]
    if department_id is not None:
        bits.append(f"dept_{department_id}")
    bits.append(stamp)
    filename = safe_download_filename(
        "_".join(bits),
        fallback=f"faculty_{stamp}",
        extension=".xlsx",
    )
    return xlsx_attachment_response(content=content, filename=filename)


@router.get("/{teacher_id}", response_model=TeacherRead)
def get_teacher(
    teacher_id: int,
    service: TeacherService = Depends(get_teacher_service),
) -> TeacherRead:
    return service.get_teacher(teacher_id)


@router.post("", response_model=TeacherRead, status_code=status.HTTP_201_CREATED)
def create_teacher(
    payload: TeacherCreate,
    service: TeacherService = Depends(get_teacher_service),
) -> TeacherRead:
    return service.create_teacher(payload)


@router.put("/{teacher_id}", response_model=TeacherRead)
def update_teacher(
    teacher_id: int,
    payload: TeacherUpdate,
    service: TeacherService = Depends(get_teacher_service),
) -> TeacherRead:
    return service.update_teacher(teacher_id, payload)


@router.delete("/{teacher_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_teacher(
    teacher_id: int,
    service: TeacherService = Depends(get_teacher_service),
) -> Response:
    service.delete_teacher(teacher_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
