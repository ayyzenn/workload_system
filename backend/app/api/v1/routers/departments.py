"""Departments CRUD API."""

from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response, status

from app.api.deps import get_department_service, pagination_params
from app.schemas.departments import (
    DepartmentCreate,
    DepartmentListResponse,
    DepartmentRead,
    DepartmentUpdate,
)
from app.services.departments import DepartmentService

router = APIRouter(prefix="/departments", tags=["departments"])


@router.get("", response_model=DepartmentListResponse)
def list_departments(
    pagination: Annotated[tuple[int, int], Depends(pagination_params)],
    q: str | None = Query(None, max_length=120),
    service: DepartmentService = Depends(get_department_service),
) -> DepartmentListResponse:
    skip, limit = pagination
    return service.list_departments(skip=skip, limit=limit, q=q)


@router.get("/{department_id}", response_model=DepartmentRead)
def get_department(
    department_id: int,
    service: DepartmentService = Depends(get_department_service),
) -> DepartmentRead:
    return service.get_department(department_id)


@router.post("", response_model=DepartmentRead, status_code=status.HTTP_201_CREATED)
def create_department(
    payload: DepartmentCreate,
    service: DepartmentService = Depends(get_department_service),
) -> DepartmentRead:
    return service.create_department(payload)


@router.put("/{department_id}", response_model=DepartmentRead)
def update_department(
    department_id: int,
    payload: DepartmentUpdate,
    service: DepartmentService = Depends(get_department_service),
) -> DepartmentRead:
    return service.update_department(department_id, payload)


@router.delete("/{department_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_department(
    department_id: int,
    service: DepartmentService = Depends(get_department_service),
) -> Response:
    service.delete_department(department_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
