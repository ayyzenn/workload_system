"""Pydantic schemas for Terms API."""

from datetime import date

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.models.enums import TermSeason, TermStatus
from app.schemas.common import strip_nonempty


class TermBase(BaseModel):
    name: str = Field(..., min_length=1, max_length=64)
    season: TermSeason
    year: int = Field(..., ge=2000, le=2100)
    status: TermStatus = TermStatus.draft
    starts_on: date | None = None
    ends_on: date | None = None

    @field_validator("name")
    @classmethod
    def _strip_name(cls, value: str) -> str:
        return strip_nonempty(value)


class TermCreate(TermBase):
    pass


class TermUpdate(TermBase):
    pass


class TermRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    season: TermSeason
    year: int
    status: TermStatus
    starts_on: date | None = None
    ends_on: date | None = None


class TermListResponse(BaseModel):
    items: list[TermRead]
