"""ORM model package.

Import all models here so Alembic and metadata discovery see every table.
"""

from app.db.base import Base
from app.models.audit import AuditLog
from app.models.catalog import Course, CourseTypeAssignment, CourseTypeTag, Section
from app.models.electives import ElectiveOfferingHistory
from app.models.enums import (
    AssigneeKind,
    CourseTypeCategory,
    OfferingGroup,
    TermSeason,
    TermStatus,
)
from app.models.offerings import CourseOffering, TeachingAssignment
from app.models.people import Assignee, Batch, BatchAdvisor, Faculty, FacultyRole
from app.models.planning import (
    CoursePrerequisite,
    CoursePrerequisiteProgram,
    PlannedCoreStrength,
    PlannedCoreStrengthBreakdown,
)
from app.models.preference_drafts import PreferenceDraft
from app.models.reference import (
    CurriculumSlot,
    Department,
    FacultyRank,
    Program,
    RoleType,
    Term,
)
from app.models.workload_rules import (
    FacultyConstraintOverride,
    WorkloadRuleDefinition,
    WorkloadRuleValue,
)

__all__ = [
    "Base",
    "AuditLog",
    "AssigneeKind",
    "CourseTypeCategory",
    "OfferingGroup",
    "TermSeason",
    "TermStatus",
    "Department",
    "Program",
    "FacultyRank",
    "RoleType",
    "CurriculumSlot",
    "Term",
    "Faculty",
    "Assignee",
    "Batch",
    "BatchAdvisor",
    "FacultyRole",
    "Course",
    "CourseTypeTag",
    "CourseTypeAssignment",
    "Section",
    "CoursePrerequisite",
    "CoursePrerequisiteProgram",
    "PlannedCoreStrength",
    "PlannedCoreStrengthBreakdown",
    "CourseOffering",
    "TeachingAssignment",
    "PreferenceDraft",
    "ElectiveOfferingHistory",
    "WorkloadRuleDefinition",
    "WorkloadRuleValue",
    "FacultyConstraintOverride",
]
