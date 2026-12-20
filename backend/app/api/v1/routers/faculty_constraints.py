"""Faculty Constraints Engine API."""

from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response, status

from app.api.deps import get_faculty_constraint_service, pagination_params
from app.schemas.faculty_constraints import (
    EffectiveFacultyConstraintResponse,
    FacultyConstraintOverrideBulkUpsert,
    FacultyConstraintOverrideListResponse,
    FacultyConstraintOverrideRead,
    FacultyConstraintOverrideUpsert,
    FacultyConstraintOverrideValueBody,
)
from app.services.faculty_constraints import FacultyConstraintService

router = APIRouter(prefix="/faculty", tags=["faculty-constraints"])


@router.get(
    "/{faculty_id}/constraints",
    response_model=EffectiveFacultyConstraintResponse,
)
def get_effective_constraints(
    faculty_id: int,
    term_id: int | None = Query(None, gt=0),
    service: FacultyConstraintService = Depends(get_faculty_constraint_service),
) -> EffectiveFacultyConstraintResponse:
    return service.get_effective(faculty_id, term_id=term_id)


@router.get(
    "/{faculty_id}/constraints/overrides",
    response_model=FacultyConstraintOverrideListResponse,
)
def list_constraint_overrides(
    faculty_id: int,
    pagination: Annotated[tuple[int, int], Depends(pagination_params)],
    service: FacultyConstraintService = Depends(get_faculty_constraint_service),
) -> FacultyConstraintOverrideListResponse:
    skip, limit = pagination
    return service.list_overrides(faculty_id, skip=skip, limit=limit)


@router.put(
    "/{faculty_id}/constraints/overrides",
    response_model=list[FacultyConstraintOverrideRead],
)
def upsert_constraint_overrides_bulk(
    faculty_id: int,
    payload: FacultyConstraintOverrideBulkUpsert,
    service: FacultyConstraintService = Depends(get_faculty_constraint_service),
) -> list[FacultyConstraintOverrideRead]:
    return service.upsert_overrides_bulk(faculty_id, payload)


@router.put(
    "/{faculty_id}/constraints/overrides/{code}",
    response_model=FacultyConstraintOverrideRead,
)
def upsert_constraint_override(
    faculty_id: int,
    code: str,
    payload: FacultyConstraintOverrideValueBody,
    service: FacultyConstraintService = Depends(get_faculty_constraint_service),
) -> FacultyConstraintOverrideRead:
    return service.upsert_override(
        faculty_id,
        FacultyConstraintOverrideUpsert(code=code, value=payload.value),
    )


@router.delete(
    "/{faculty_id}/constraints/overrides/{code}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_constraint_override(
    faculty_id: int,
    code: str,
    service: FacultyConstraintService = Depends(get_faculty_constraint_service),
) -> Response:
    service.delete_override(faculty_id, code)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
