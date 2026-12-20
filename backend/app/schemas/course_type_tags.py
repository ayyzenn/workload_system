"""Pydantic schemas for Course type tags (Preferences note options) API."""

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.schemas.common import strip_nonempty


class CourseTypeTagCreate(BaseModel):
    label: str = Field(..., min_length=1, max_length=120)

    @field_validator("label")
    @classmethod
    def _strip(cls, value: str) -> str:
        return strip_nonempty(value)


class CourseTypeTagUpdate(BaseModel):
    label: str = Field(..., min_length=1, max_length=120)

    @field_validator("label")
    @classmethod
    def _strip(cls, value: str) -> str:
        return strip_nonempty(value)


class CourseTypeTagRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    code: str
    label: str
    category: str
    program_id: int | None = None


class CourseTypeTagListResponse(BaseModel):
    items: list[CourseTypeTagRead]
