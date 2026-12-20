"""Sections CRUD API."""

from fastapi import APIRouter, Depends, Query, Response, status

from app.api.deps import get_section_service
from app.schemas.sections import (
    SectionCreate,
    SectionListResponse,
    SectionRead,
    SectionUpdate,
)
from app.services.sections import SectionService

router = APIRouter(prefix="/sections", tags=["sections"])


@router.get("", response_model=SectionListResponse)
def list_sections(
    program_id: int | None = Query(None, gt=0),
    service: SectionService = Depends(get_section_service),
) -> SectionListResponse:
    return service.list_sections(program_id=program_id)


@router.post("", response_model=SectionRead, status_code=status.HTTP_201_CREATED)
def create_section(
    payload: SectionCreate,
    service: SectionService = Depends(get_section_service),
) -> SectionRead:
    return service.create_section(payload)


@router.put("/{section_id}", response_model=SectionRead)
def update_section(
    section_id: int,
    payload: SectionUpdate,
    service: SectionService = Depends(get_section_service),
) -> SectionRead:
    return service.update_section(section_id, payload)


@router.delete("/{section_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_section(
    section_id: int,
    service: SectionService = Depends(get_section_service),
) -> Response:
    service.delete_section(section_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
