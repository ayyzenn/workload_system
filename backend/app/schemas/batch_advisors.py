"""Pydantic schemas for Batch Advisors API."""

from datetime import datetime
from typing import Self

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.schemas.common import PaginatedResponse


class BatchAdvisorCreate(BaseModel):
    """Create a primary advisor assignment for a batch."""

    faculty_id: int = Field(..., gt=0)
    batch_id: int | None = Field(None, gt=0)
    entry_year: int | None = Field(None, ge=2000, le=2100)
    program_code: str | None = Field(None, max_length=32)
    notes: str | None = Field(None, max_length=2000)

    @field_validator("program_code")
    @classmethod
    def _strip_program(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip().upper()
        return cleaned or None

    @field_validator("notes")
    @classmethod
    def _strip_notes(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        return cleaned or None

    @model_validator(mode="after")
    def _require_batch_or_year_program(self) -> Self:
        if self.batch_id is not None:
            return self
        if self.entry_year is None or not self.program_code:
            raise ValueError(
                "Provide batch_id, or both entry_year and program_code"
            )
        return self


class BatchAdvisorUpdate(BaseModel):
    """Replace an advisor assignment (change faculty and/or batch)."""

    faculty_id: int = Field(..., gt=0)
    batch_id: int | None = Field(None, gt=0)
    entry_year: int | None = Field(None, ge=2000, le=2100)
    program_code: str | None = Field(None, max_length=32)
    notes: str | None = Field(None, max_length=2000)

    @field_validator("program_code")
    @classmethod
    def _strip_program(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip().upper()
        return cleaned or None

    @field_validator("notes")
    @classmethod
    def _strip_notes(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        return cleaned or None

    @model_validator(mode="after")
    def _require_batch_or_year_program(self) -> Self:
        if self.batch_id is not None:
            return self
        if self.entry_year is None or not self.program_code:
            raise ValueError(
                "Provide batch_id, or both entry_year and program_code"
            )
        return self


class BatchAdvisorRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    faculty_id: int
    faculty_name: str
    faculty_full_name: str
    designation: str | None = None
    department_id: int | None = None
    department_code: str | None = None
    department_name: str | None = None
    batch_id: int | None = None
    batch_label: str
    entry_year: int
    program_code: str
    notes: str | None = None
    created_at: datetime
    updated_at: datetime


class BatchAdvisorListResponse(PaginatedResponse[BatchAdvisorRead]):
    pass
