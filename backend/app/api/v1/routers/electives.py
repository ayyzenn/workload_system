"""Historical electives list API."""

from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response

from app.api.deps import get_elective_history_service, pagination_params
from app.core.exceptions import ValidationAppError
from app.models.enums import TermSeason
from app.schemas.electives import ElectiveOfferingHistoryListResponse
from app.services.electives import ElectiveHistoryService
from app.utils.http import (
    download_filename_stamp,
    safe_download_filename,
    xlsx_attachment_response,
)

router = APIRouter(prefix="/electives", tags=["electives"])

_ALL_SENTINELS = frozenset({"", "all", "*"})


def _optional_year(year: str | None = Query(None)) -> int | None:
    """Accept omitted / blank / 'all' as no year filter."""
    if year is None:
        return None
    raw = year.strip()
    if raw.lower() in _ALL_SENTINELS:
        return None
    try:
        value = int(raw)
    except ValueError as exc:
        raise ValidationAppError("Year must be an integer between 2000 and 2100") from exc
    if value < 2000 or value > 2100:
        raise ValidationAppError("Year must be an integer between 2000 and 2100")
    return value


def _optional_season(season: str | None = Query(None)) -> TermSeason | None:
    """Accept omitted / blank / 'all' as no season filter."""
    if season is None:
        return None
    raw = season.strip().lower()
    if raw in _ALL_SENTINELS:
        return None
    try:
        return TermSeason(raw)
    except ValueError as exc:
        raise ValidationAppError(
            "Season must be fall, spring, summer, or all"
        ) from exc


def _optional_program_code(
    program_code: str | None = Query(None, max_length=32),
) -> str | None:
    """Accept omitted / blank / 'all' as no program filter."""
    if program_code is None:
        return None
    raw = program_code.strip()
    if raw.lower() in _ALL_SENTINELS:
        return None
    return raw


@router.get("/history", response_model=ElectiveOfferingHistoryListResponse)
def list_elective_history(
    pagination: Annotated[tuple[int, int], Depends(pagination_params)],
    year: Annotated[int | None, Depends(_optional_year)],
    season: Annotated[TermSeason | None, Depends(_optional_season)],
    program_code: Annotated[str | None, Depends(_optional_program_code)],
    service: ElectiveHistoryService = Depends(get_elective_history_service),
) -> ElectiveOfferingHistoryListResponse:
    """List historical elective offerings. Empty until records are seeded."""
    skip, limit = pagination
    return service.list_offerings(
        skip=skip,
        limit=limit,
        year=year,
        season=season,
        program_code=program_code,
    )


@router.get("/export/excel")
def export_electives_excel(
    year: Annotated[int | None, Depends(_optional_year)],
    season: Annotated[TermSeason | None, Depends(_optional_season)],
    program_code: Annotated[str | None, Depends(_optional_program_code)],
    service: ElectiveHistoryService = Depends(get_elective_history_service),
) -> Response:
    """Download Electives Excel using the same filters as the history page."""
    content, _count = service.export_excel(
        year=year,
        season=season,
        program_code=program_code,
    )
    stamp = download_filename_stamp()
    bits = ["electives"]
    if program_code:
        bits.append(program_code)
    if year is not None:
        bits.append(str(year))
    bits.append(stamp)
    filename = safe_download_filename(
        "_".join(bits),
        fallback=f"electives_{stamp}",
        extension=".xlsx",
    )
    return xlsx_attachment_response(content=content, filename=filename)
