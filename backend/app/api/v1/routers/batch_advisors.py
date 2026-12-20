"""Batch Advisors CRUD API."""

from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response, status

from app.api.deps import get_batch_advisor_service, pagination_params
from app.core.exceptions import ValidationAppError
from app.schemas.batch_advisors import (
    BatchAdvisorCreate,
    BatchAdvisorListResponse,
    BatchAdvisorRead,
    BatchAdvisorUpdate,
)
from app.services.batch_advisors import BatchAdvisorService
from app.utils.http import (
    download_filename_stamp,
    safe_download_filename,
    xlsx_attachment_response,
)

router = APIRouter(prefix="/batch-advisors", tags=["batch-advisors"])

_ALL_SENTINELS = frozenset({"", "all", "*"})


def _optional_year(entry_year: str | None = Query(None)) -> int | None:
    if entry_year is None:
        return None
    raw = entry_year.strip()
    if raw.lower() in _ALL_SENTINELS:
        return None
    try:
        value = int(raw)
    except ValueError as exc:
        raise ValidationAppError(
            "Year must be an integer between 2000 and 2100"
        ) from exc
    if value < 2000 or value > 2100:
        raise ValidationAppError("Year must be an integer between 2000 and 2100")
    return value


def _optional_program_code(
    program_code: str | None = Query(None, max_length=32),
) -> str | None:
    if program_code is None:
        return None
    raw = program_code.strip()
    if raw.lower() in _ALL_SENTINELS:
        return None
    return raw


@router.get("", response_model=BatchAdvisorListResponse)
def list_batch_advisors(
    pagination: Annotated[tuple[int, int], Depends(pagination_params)],
    program_code: Annotated[str | None, Depends(_optional_program_code)],
    entry_year: Annotated[int | None, Depends(_optional_year)],
    q: str | None = Query(None, max_length=160),
    service: BatchAdvisorService = Depends(get_batch_advisor_service),
) -> BatchAdvisorListResponse:
    skip, limit = pagination
    return service.list_advisors(
        skip=skip,
        limit=limit,
        program_code=program_code,
        entry_year=entry_year,
        q=q,
    )


@router.get("/export/excel")
def export_batch_advisors_excel(
    program_code: Annotated[str | None, Depends(_optional_program_code)],
    entry_year: Annotated[int | None, Depends(_optional_year)],
    q: str | None = Query(None, max_length=160),
    service: BatchAdvisorService = Depends(get_batch_advisor_service),
) -> Response:
    """Download Batch Advisors Excel using the same filters as the list page."""
    content, _count = service.export_excel(
        program_code=program_code,
        entry_year=entry_year,
        q=q,
    )
    stamp = download_filename_stamp()
    bits = ["batch_advisors"]
    if program_code:
        bits.append(program_code)
    if entry_year is not None:
        bits.append(str(entry_year))
    bits.append(stamp)
    filename = safe_download_filename(
        "_".join(bits),
        fallback=f"batch_advisors_{stamp}",
        extension=".xlsx",
    )
    return xlsx_attachment_response(content=content, filename=filename)


@router.get("/{advisor_id}", response_model=BatchAdvisorRead)
def get_batch_advisor(
    advisor_id: int,
    service: BatchAdvisorService = Depends(get_batch_advisor_service),
) -> BatchAdvisorRead:
    return service.get_advisor(advisor_id)


@router.post("", response_model=BatchAdvisorRead, status_code=status.HTTP_201_CREATED)
def create_batch_advisor(
    payload: BatchAdvisorCreate,
    service: BatchAdvisorService = Depends(get_batch_advisor_service),
) -> BatchAdvisorRead:
    return service.create_advisor(payload)


@router.put("/{advisor_id}", response_model=BatchAdvisorRead)
def update_batch_advisor(
    advisor_id: int,
    payload: BatchAdvisorUpdate,
    service: BatchAdvisorService = Depends(get_batch_advisor_service),
) -> BatchAdvisorRead:
    return service.update_advisor(advisor_id, payload)


@router.delete("/{advisor_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_batch_advisor(
    advisor_id: int,
    service: BatchAdvisorService = Depends(get_batch_advisor_service),
) -> Response:
    service.delete_advisor(advisor_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
