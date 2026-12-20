"""Service factory dependencies for API routers."""

from fastapi import Depends
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.repositories.course import CourseRepository
from app.repositories.department import DepartmentRepository
from app.repositories.faculty import FacultyRepository
from app.repositories.offering import OfferingRepository
from app.repositories.section import SectionRepository
from app.repositories.teaching_assignment import TeachingAssignmentRepository
from app.services.batch_advisors import BatchAdvisorService
from app.services.batches import BatchService
from app.services.course_type_tags import CourseTypeTagService
from app.services.courses import CourseService
from app.services.departments import DepartmentService
from app.services.electives import ElectiveHistoryService
from app.services.faculty_constraints import FacultyConstraintService
from app.services.preferences import PreferenceService
from app.services.programs import ProgramService
from app.services.ranks import RankService
from app.services.sections import SectionService
from app.services.teachers import TeacherService
from app.services.terms import TermService
from app.services.workload import WorkloadService
from app.services.workload_rules import WorkloadRuleService


def get_department_service(db: Session = Depends(get_db)) -> DepartmentService:
    return DepartmentService(DepartmentRepository(db))


def get_course_service(db: Session = Depends(get_db)) -> CourseService:
    return CourseService(CourseRepository(db), DepartmentRepository(db))


def get_teacher_service(db: Session = Depends(get_db)) -> TeacherService:
    return TeacherService(FacultyRepository(db))


def get_preference_service(db: Session = Depends(get_db)) -> PreferenceService:
    return PreferenceService(OfferingRepository(db))


def get_workload_service(db: Session = Depends(get_db)) -> WorkloadService:
    return WorkloadService(TeachingAssignmentRepository(db))


def get_rank_service(db: Session = Depends(get_db)) -> RankService:
    return RankService(db)


def get_term_service(db: Session = Depends(get_db)) -> TermService:
    return TermService(db)


def get_section_service(db: Session = Depends(get_db)) -> SectionService:
    return SectionService(SectionRepository(db))


def get_program_service(db: Session = Depends(get_db)) -> ProgramService:
    return ProgramService(db)


def get_batch_service(db: Session = Depends(get_db)) -> BatchService:
    return BatchService(db)


def get_batch_advisor_service(db: Session = Depends(get_db)) -> BatchAdvisorService:
    return BatchAdvisorService(db)


def get_workload_rule_service(db: Session = Depends(get_db)) -> WorkloadRuleService:
    return WorkloadRuleService(db)


def get_faculty_constraint_service(
    db: Session = Depends(get_db),
) -> FacultyConstraintService:
    return FacultyConstraintService(db)


def get_elective_history_service(
    db: Session = Depends(get_db),
) -> ElectiveHistoryService:
    return ElectiveHistoryService(db)


def get_course_type_tag_service(db: Session = Depends(get_db)) -> CourseTypeTagService:
    return CourseTypeTagService(db)