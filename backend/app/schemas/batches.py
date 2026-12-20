"""Pydantic schemas for Batches API."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.schemas.common import PaginatedResponse, strip_nonempty


class BatchBase(BaseModel):
    entry_year: int = Field(..., ge=2000, le=2100)
    program_id: int = Field(..., gt=0)
    label: str = Field(..., min_length=1, max_length=80)

    @field_validator("label")
    @classmethod
    def _strip_label(cls, value: str) -> str:
        return strip_nonempty(value)


class BatchCreate(BatchBase):
    pass


class BatchUpdate(BatchBase):
    pass


class BatchRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    entry_year: int
    program_id: int
    label: str
    program_code: str | None = None
    program_name: str | None = None
    created_at: datetime
    updated_at: datetime


class BatchListResponse(PaginatedResponse[BatchRead]):
    pass
