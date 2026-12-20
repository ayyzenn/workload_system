"""Pydantic schemas for Sections API."""

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.schemas.common import strip_nonempty


class SectionBase(BaseModel):
    code: str = Field(..., min_length=1, max_length=32)
    program_id: int = Field(..., gt=0)
    study_year: int = Field(..., ge=1, le=16)
    section_letter: str = Field(..., min_length=1, max_length=1)

    @field_validator("code")
    @classmethod
    def _strip_code(cls, value: str) -> str:
        return strip_nonempty(value).upper()

    @field_validator("section_letter")
    @classmethod
    def _letter(cls, value: str) -> str:
        cleaned = strip_nonempty(value).upper()
        if len(cleaned) != 1 or not cleaned.isalpha():
            raise ValueError("section_letter must be a single A–Z letter")
        return cleaned


class SectionCreate(SectionBase):
    pass


class SectionUpdate(SectionBase):
    pass


class SectionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    code: str
    program_id: int
    study_year: int
    section_letter: str
    program_code: str | None = None
    program_name: str | None = None


class SectionListResponse(BaseModel):
    items: list[SectionRead]
