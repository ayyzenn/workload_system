"""Course type tags (Preferences note options) CRUD API."""

from fastapi import APIRouter, Depends, Response, status

from app.api.deps import get_course_type_tag_service
from app.schemas.course_type_tags import (
    CourseTypeTagCreate,
    CourseTypeTagListResponse,
    CourseTypeTagRead,
    CourseTypeTagUpdate,
)
from app.services.course_type_tags import CourseTypeTagService

router = APIRouter(prefix="/course-type-tags", tags=["course-type-tags"])


@router.get("", response_model=CourseTypeTagListResponse)
def list_course_type_tags(
    service: CourseTypeTagService = Depends(get_course_type_tag_service),
) -> CourseTypeTagListResponse:
    return service.list_tags()


@router.post("", response_model=CourseTypeTagRead, status_code=status.HTTP_201_CREATED)
def create_course_type_tag(
    payload: CourseTypeTagCreate,
    service: CourseTypeTagService = Depends(get_course_type_tag_service),
) -> CourseTypeTagRead:
    return service.create_tag(payload)


@router.put("/{tag_id}", response_model=CourseTypeTagRead)
def update_course_type_tag(
    tag_id: int,
    payload: CourseTypeTagUpdate,
    service: CourseTypeTagService = Depends(get_course_type_tag_service),
) -> CourseTypeTagRead:
    return service.update_tag(tag_id, payload)


@router.delete("/{tag_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_course_type_tag(
    tag_id: int,
    service: CourseTypeTagService = Depends(get_course_type_tag_service),
) -> Response:
    service.delete_tag(tag_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
