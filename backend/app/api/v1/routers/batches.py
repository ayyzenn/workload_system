"""Batches CRUD API."""

from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response, status

from app.api.deps import get_batch_service, pagination_params
from app.schemas.batches import (
    BatchCreate,
    BatchListResponse,
    BatchRead,
    BatchUpdate,
)
from app.services.batches import BatchService

router = APIRouter(prefix="/batches", tags=["batches"])


@router.get("", response_model=BatchListResponse)
def list_batches(
    pagination: Annotated[tuple[int, int], Depends(pagination_params)],
    q: str | None = Query(None, max_length=120),
    program_id: int | None = Query(None, gt=0),
    entry_year: int | None = Query(None, ge=2000, le=2100),
    service: BatchService = Depends(get_batch_service),
) -> BatchListResponse:
    skip, limit = pagination
    return service.list_batches(
        skip=skip,
        limit=limit,
        q=q,
        program_id=program_id,
        entry_year=entry_year,
    )


@router.post("", response_model=BatchRead, status_code=status.HTTP_201_CREATED)
def create_batch(
    payload: BatchCreate,
    service: BatchService = Depends(get_batch_service),
) -> BatchRead:
    return service.create_batch(payload)


@router.put("/{batch_id}", response_model=BatchRead)
def update_batch(
    batch_id: int,
    payload: BatchUpdate,
    service: BatchService = Depends(get_batch_service),
) -> BatchRead:
    return service.update_batch(batch_id, payload)


@router.delete("/{batch_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_batch(
    batch_id: int,
    service: BatchService = Depends(get_batch_service),
) -> Response:
    service.delete_batch(batch_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
