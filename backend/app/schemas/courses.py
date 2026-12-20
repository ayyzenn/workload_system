"""Pydantic schemas for Courses API."""

from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.schemas.common import PaginatedResponse, strip_nonempty


class CourseBase(BaseModel):
    code: str = Field(..., min_length=1, max_length=32)
    name: str = Field(..., min_length=1, max_length=200)
    credit_hours: Decimal = Field(..., gt=0, le=12, max_digits=3, decimal_places=1)
    department_id: int | None = None
    semester: str | None = Field(None, max_length=32)
    is_active: bool = True

    @field_validator("code", "name")
    @classmethod
    def _strip(cls, value: str) -> str:
        return strip_nonempty(value)

    @field_validator("semester")
    @classmethod
    def _strip_semester(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return strip_nonempty(value)


class CourseCreate(CourseBase):
    pass


class CourseUpdate(CourseBase):
    """Full replace (PUT). is_active is required (no create default)."""

    is_active: bool


class CourseRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    code: str
    name: str
    credit_hours: Decimal
    department_id: int | None = None
    semester: str | None = None
    department_code: str | None = None
    department_name: str | None = None
    prerequisite_codes: list[str] = Field(default_factory=list)
    is_active: bool
    created_at: datetime
    updated_at: datetime


class CourseListResponse(PaginatedResponse[CourseRead]):
    pass


class CourseBulkDeleteResult(BaseModel):
    deleted_courses: int
    deleted_offerings: int
    deleted_prerequisites: int
    deleted_planned_core_strengths: int
