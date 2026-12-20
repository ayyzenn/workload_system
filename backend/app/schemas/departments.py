"""Pydantic schemas for Departments API."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.schemas.common import PaginatedResponse, strip_nonempty


class DepartmentBase(BaseModel):
    code: str = Field(..., min_length=1, max_length=32)
    name: str = Field(..., min_length=1, max_length=120)

    @field_validator("code", "name")
    @classmethod
    def _strip(cls, value: str) -> str:
        return strip_nonempty(value)


class DepartmentCreate(DepartmentBase):
    pass


class DepartmentUpdate(DepartmentBase):
    pass


class DepartmentRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    code: str
    name: str
    created_at: datetime
    updated_at: datetime


class DepartmentListResponse(PaginatedResponse[DepartmentRead]):
    pass
