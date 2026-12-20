"""Pydantic schemas for Faculty Constraints API."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.common import PaginatedResponse

ConstraintSource = Literal[
    "faculty_override",
    "term",
    "department",
    "rank",
    "program",
    "global",
    "definition_default",
]


class FacultyConstraintOverrideUpsert(BaseModel):
    code: str = Field(..., min_length=1, max_length=64)
    value: Any


class FacultyConstraintOverrideValueBody(BaseModel):
    """Body for path-scoped single override upsert (`…/overrides/{code}`)."""

    value: Any


class FacultyConstraintOverrideBulkUpsert(BaseModel):
    items: list[FacultyConstraintOverrideUpsert] = Field(..., min_length=1)


class FacultyConstraintOverrideRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    faculty_id: int
    rule_definition_id: int
    code: str
    name: str
    value_type: str
    value: Any
    created_at: datetime
    updated_at: datetime


class FacultyConstraintOverrideListResponse(PaginatedResponse[FacultyConstraintOverrideRead]):
    pass


class EffectiveFacultyConstraint(BaseModel):
    code: str
    name: str
    category: str
    value_type: str
    unit: str | None
    value: Any
    source: ConstraintSource
    allow_faculty_override: bool
    is_overridden: bool


class EffectiveFacultyConstraintResponse(BaseModel):
    faculty_id: int
    term_id: int | None = None
    items: list[EffectiveFacultyConstraint]
