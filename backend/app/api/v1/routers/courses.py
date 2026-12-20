"""Courses CRUD API."""

from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response, status

from app.api.deps import get_course_service, pagination_params, require_admin
from app.schemas.courses import (
    CourseBulkDeleteResult,
    CourseCreate,
    CourseListResponse,
    CourseRead,
    CourseUpdate,
)
from app.services.courses import CourseService
from app.utils.http import (
    download_filename_stamp,
    safe_download_filename,
    xlsx_attachment_response,
)

router = APIRouter(prefix="/courses", tags=["courses"])


@router.get("", response_model=CourseListResponse)
def list_courses(
    pagination: Annotated[tuple[int, int], Depends(pagination_params)],
    is_active: bool | None = Query(None),
    q: str | None = Query(None, max_length=200),
    department_id: int | None = Query(None),
    kind: str | None = Query(
        None,
        pattern="^(all|labs|courses)$",
        description="all | labs | courses (exclude labs)",
    ),
    service: CourseService = Depends(get_course_service),
) -> CourseListResponse:
    skip, limit = pagination
    return service.list_courses(
        skip=skip,
        limit=limit,
        is_active=is_active,
        q=q,
        department_id=department_id,
        kind=None if kind in {None, "all"} else kind,
    )


@router.get("/export/excel")
def export_courses_excel(
    is_active: bool | None = Query(None),
    q: str | None = Query(None, max_length=200),
    department_id: int | None = Query(None),
    kind: str | None = Query(
        None,
        pattern="^(all|labs|courses)$",
        description="all | labs | courses (exclude labs)",
    ),
    service: CourseService = Depends(get_course_service),
) -> Response:
    """Download Courses Excel using the same filters as the list page."""
    content, _count = service.export_excel(
        is_active=is_active,
        q=q,
        department_id=department_id,
        kind=None if kind in {None, "all"} else kind,
    )
    stamp = download_filename_stamp()
    bits = ["courses"]
    if kind and kind != "all":
        bits.append(kind)
    bits.append(stamp)
    filename = safe_download_filename(
        "_".join(bits),
        fallback=f"courses_{stamp}",
        extension=".xlsx",
    )
    return xlsx_attachment_response(content=content, filename=filename)


@router.delete(
    "",
    response_model=CourseBulkDeleteResult,
    dependencies=[Depends(require_admin)],
)
def delete_all_courses(
    service: CourseService = Depends(get_course_service),
) -> CourseBulkDeleteResult:
    """Delete every catalog course and dependent preference offerings."""
    return service.delete_all_courses()


@router.get("/{course_id}", response_model=CourseRead)
def get_course(
    course_id: int,
    service: CourseService = Depends(get_course_service),
) -> CourseRead:
    return service.get_course(course_id)


@router.post("", response_model=CourseRead, status_code=status.HTTP_201_CREATED)
def create_course(
    payload: CourseCreate,
    service: CourseService = Depends(get_course_service),
) -> CourseRead:
    return service.create_course(payload)


@router.put("/{course_id}", response_model=CourseRead)
def update_course(
    course_id: int,
    payload: CourseUpdate,
    service: CourseService = Depends(get_course_service),
) -> CourseRead:
    return service.update_course(course_id, payload)


@router.delete("/{course_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_course(
    course_id: int,
    service: CourseService = Depends(get_course_service),
) -> Response:
    service.delete_course(course_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
