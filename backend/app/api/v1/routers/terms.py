"""Terms CRUD API."""

from fastapi import APIRouter, Depends, Response, status

from app.api.deps import get_term_service
from app.schemas.terms import (
    TermCreate,
    TermListResponse,
    TermRead,
    TermUpdate,
)
from app.services.terms import TermService

router = APIRouter(prefix="/terms", tags=["terms"])


@router.get("", response_model=TermListResponse)
def list_terms(
    service: TermService = Depends(get_term_service),
) -> TermListResponse:
    return service.list_terms()


@router.post("", response_model=TermRead, status_code=status.HTTP_201_CREATED)
def create_term(
    payload: TermCreate,
    service: TermService = Depends(get_term_service),
) -> TermRead:
    return service.create_term(payload)


@router.put("/{term_id}", response_model=TermRead)
def update_term(
    term_id: int,
    payload: TermUpdate,
    service: TermService = Depends(get_term_service),
) -> TermRead:
    return service.update_term(term_id, payload)


@router.delete("/{term_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_term(
    term_id: int,
    service: TermService = Depends(get_term_service),
) -> Response:
    service.delete_term(term_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
