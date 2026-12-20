"""FastAPI dependency injection helpers."""

from app.api.deps.pagination import pagination_params
from app.api.deps.services import (
    get_batch_advisor_service,
    get_batch_service,
    get_course_service,
    get_course_type_tag_service,
    get_department_service,
    get_elective_history_service,
    get_faculty_constraint_service,
    get_preference_service,
    get_program_service,
    get_rank_service,
    get_section_service,
    get_teacher_service,
    get_term_service,
    get_workload_rule_service,
    get_workload_service,
)
from app.core.security import require_admin
from app.db.session import get_db

__all__ = [
    "get_db",
    "pagination_params",
    "require_admin",
    "get_department_service",
    "get_course_service",
    "get_course_type_tag_service",
    "get_teacher_service",
    "get_preference_service",
    "get_workload_service",
    "get_rank_service",
    "get_term_service",
    "get_section_service",
    "get_program_service",
    "get_batch_service",
    "get_batch_advisor_service",
    "get_workload_rule_service",
    "get_faculty_constraint_service",
    "get_elective_history_service",
]
