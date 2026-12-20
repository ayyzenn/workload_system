"""Pydantic schemas package."""

from app.schemas.courses import CourseCreate, CourseListResponse, CourseRead, CourseUpdate
from app.schemas.departments import (
    DepartmentCreate,
    DepartmentListResponse,
    DepartmentRead,
    DepartmentUpdate,
)
from app.schemas.preferences import (
    PreferenceCreate,
    PreferenceListResponse,
    PreferenceRead,
    PreferenceUpdate,
)
from app.schemas.ranks import RankListResponse, RankRead
from app.schemas.teachers import (
    TeacherCreate,
    TeacherListResponse,
    TeacherRead,
    TeacherUpdate,
)
from app.schemas.workload import (
    WorkloadAssignmentCreate,
    WorkloadAssignmentListResponse,
    WorkloadAssignmentRead,
    WorkloadAssignmentUpdate,
    WorkloadSummaryResponse,
)

__all__ = [
    "DepartmentCreate",
    "DepartmentListResponse",
    "DepartmentRead",
    "DepartmentUpdate",
    "TeacherCreate",
    "TeacherListResponse",
    "TeacherRead",
    "TeacherUpdate",
    "CourseCreate",
    "CourseListResponse",
    "CourseRead",
    "CourseUpdate",
    "PreferenceCreate",
    "PreferenceListResponse",
    "PreferenceRead",
    "PreferenceUpdate",
    "RankListResponse",
    "RankRead",
    "WorkloadAssignmentCreate",
    "WorkloadAssignmentListResponse",
    "WorkloadAssignmentRead",
    "WorkloadAssignmentUpdate",
    "WorkloadSummaryResponse",
]
