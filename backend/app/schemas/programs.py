"""Pydantic schemas for Programs API."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.schemas.common import PaginatedResponse, strip_nonempty


class ProgramBase(BaseModel):
    code: str = Field(..., min_length=1, max_length=32)
    name: str = Field(..., min_length=1, max_length=120)
    department_id: int | None = Field(None, gt=0)

    @field_validator("code", "name")
    @classmethod
    def _strip(cls, value: str) -> str:
        return strip_nonempty(value)


class ProgramCreate(ProgramBase):
    pass


class ProgramUpdate(ProgramBase):
    pass


class ProgramRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    code: str
    name: str
    department_id: int | None = None
    department_code: str | None = None
    department_name: str | None = None
    created_at: datetime
    updated_at: datetime


class ProgramListResponse(PaginatedResponse[ProgramRead]):
    pass
