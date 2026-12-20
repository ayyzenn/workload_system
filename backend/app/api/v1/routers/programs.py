"""Programs CRUD API."""

from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response, status

from app.api.deps import get_program_service, pagination_params
from app.schemas.programs import (
    ProgramCreate,
    ProgramListResponse,
    ProgramRead,
    ProgramUpdate,
)
from app.services.programs import ProgramService

router = APIRouter(prefix="/programs", tags=["programs"])


@router.get("", response_model=ProgramListResponse)
def list_programs(
    pagination: Annotated[tuple[int, int], Depends(pagination_params)],
    q: str | None = Query(None, max_length=120),
    service: ProgramService = Depends(get_program_service),
) -> ProgramListResponse:
    skip, limit = pagination
    return service.list_programs(skip=skip, limit=limit, q=q)


@router.post("", response_model=ProgramRead, status_code=status.HTTP_201_CREATED)
def create_program(
    payload: ProgramCreate,
    service: ProgramService = Depends(get_program_service),
) -> ProgramRead:
    return service.create_program(payload)


@router.put("/{program_id}", response_model=ProgramRead)
def update_program(
    program_id: int,
    payload: ProgramUpdate,
    service: ProgramService = Depends(get_program_service),
) -> ProgramRead:
    return service.update_program(program_id, payload)


@router.delete("/{program_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_program(
    program_id: int,
    service: ProgramService = Depends(get_program_service),
) -> Response:
    service.delete_program(program_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
