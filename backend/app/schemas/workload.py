"""Pydantic schemas for Workload API (teaching assignments)."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.models.enums import TermStatus
from app.schemas.common import PaginatedResponse


class WorkloadAssignmentBase(BaseModel):
    offering_id: int = Field(..., gt=0)
    assignee_id: int = Field(..., gt=0)
    preference_rank: int = Field(1, ge=1, le=2)


class WorkloadAssignmentCreate(WorkloadAssignmentBase):
    pass


class WorkloadAssignmentUpdate(WorkloadAssignmentBase):
    """Full replace (PUT). preference_rank is required (no create default)."""

    preference_rank: int = Field(..., ge=1, le=2)


class WorkloadAssignmentRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    offering_id: int
    assignee_id: int
    preference_rank: int
    term_id: int | None = None
    term_name: str | None = None
    course_id: int | None = None
    course_code: str | None = None
    course_name: str | None = None
    credit_hours: float | None = None
    section_code: str | None = None
    faculty_id: int | None = None
    faculty_name: str | None = None
    assignee_kind: str | None = None
    created_at: datetime
    updated_at: datetime


class WorkloadAssignmentListResponse(PaginatedResponse[WorkloadAssignmentRead]):
    pass


class WorkloadSummaryItem(BaseModel):
    faculty_id: int
    faculty_name: str
    department_code: str | None = None
    rank_code: str | None = None
    offering_count: int
    total_credit_hours: float


class WorkloadSummaryResponse(BaseModel):
    term_id: int
    items: list[WorkloadSummaryItem]


class WorkloadFinalizeResponse(BaseModel):
    """Lightweight finalize signal — marks a draft term active, no assignment rewrite."""

    term_id: int
    status: TermStatus
    activated: bool
