"""Pydantic schemas for Teachers API (maps to Faculty)."""

from datetime import datetime
from typing import Self

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.schemas.common import PaginatedResponse, strip_nonempty


class TeacherBase(BaseModel):
    department_id: int = Field(..., gt=0)
    rank_id: int = Field(..., gt=0)
    full_name: str = Field(..., min_length=1, max_length=160)
    display_name: str = Field(..., min_length=1, max_length=160)
    max_courses: int | None = Field(
        default=None,
        ge=1,
        le=20,
        description="Normal course cap; one extra may be visiting. Omit on create to use rank default.",
    )
    is_active: bool = True
    on_leave: bool = False

    @field_validator("full_name", "display_name")
    @classmethod
    def _strip(cls, value: str) -> str:
        return strip_nonempty(value)

    @model_validator(mode="after")
    def _normalize_status(self) -> Self:
        """Keep Active / On leave mutually exclusive.

        - On leave ⇒ not active
        - Active ⇒ not on leave
        - Both false (legacy inactive) is left unchanged
        """
        if self.on_leave:
            self.is_active = False
        elif self.is_active:
            self.on_leave = False
        return self


class TeacherCreate(TeacherBase):
    """Payload to create a teacher."""


class TeacherUpdate(TeacherBase):
    """Payload to replace a teacher (PUT). Boolean fields required."""

    max_courses: int = Field(..., ge=1, le=20)
    is_active: bool
    on_leave: bool


class TeacherRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    department_id: int
    rank_id: int
    full_name: str
    display_name: str
    sort_order: int = 0
    max_courses: int = 3
    is_active: bool
    on_leave: bool
    department_code: str | None = None
    department_name: str | None = None
    rank_code: str | None = None
    rank_name: str | None = None
    assignee_id: int | None = None
    created_at: datetime
    updated_at: datetime


class TeacherListResponse(PaginatedResponse[TeacherRead]):
    pass
