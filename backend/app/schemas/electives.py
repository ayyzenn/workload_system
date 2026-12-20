"""Pydantic schemas for historical Electives API."""

from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field

from app.models.enums import TermSeason
from app.schemas.common import PaginatedResponse


class ElectiveOfferingHistoryRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    year: int
    offering_year: int
    season: TermSeason
    program_code: str
    course_code: str
    course_title: str
    credits: Decimal | None = None
    section: str = ""
    notes: str | None = None
    department: str | None = None
    created_at: datetime
    updated_at: datetime


class ElectiveOfferingHistoryListResponse(PaginatedResponse[ElectiveOfferingHistoryRead]):
    pass


class ElectiveOfferingHistoryListParams(BaseModel):
    """Optional filters for the list endpoint (documented for clients)."""

    year: int | None = Field(None, ge=2000, le=2100)
    season: TermSeason | None = None
    program_code: str | None = Field(None, max_length=32)
