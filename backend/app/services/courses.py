"""Course use-cases."""

from app.core.exceptions import ConflictError, NotFoundError
from app.models.catalog import Course
from app.repositories.course import CourseRepository
from app.repositories.department import DepartmentRepository
from app.schemas.courses import (
    CourseBulkDeleteResult,
    CourseCreate,
    CourseListResponse,
    CourseRead,
    CourseUpdate,
)
from app.services.audit import record_audit
from app.services.courses_excel import export_courses_excel


class CourseService:
    def __init__(self, repo: CourseRepository, department_repo: DepartmentRepository | None = None) -> None:
        self.repo = repo
        self.department_repo = department_repo

    def _ensure_unique_code(self, code: str, *, exclude_id: int | None = None) -> None:
        existing = self.repo.find_by_code(code, exclude_id=exclude_id)
        if existing is not None:
            raise ConflictError(
                f"This course is already entered: {existing.code} — {existing.name}",
                details={"code": existing.code, "id": existing.id, "name": existing.name},
            )

    def _ensure_department_exists(self, department_id: int | None) -> None:
        if department_id is None or self.department_repo is None:
            return
        if self.department_repo.get_by_id(department_id) is None:
            raise NotFoundError(
                "Department not found",
                details={"department_id": department_id},
            )

    @staticmethod
    def _to_read(course: Course) -> CourseRead:
        data = CourseRead.model_validate(course)
        department = getattr(course, "department", None)
        if department is not None:
            data.department_code = department.code
            data.department_name = department.name
        codes: list[str] = []
        for edge in getattr(course, "prerequisites", None) or []:
            prereq = getattr(edge, "prerequisite_course", None)
            code = getattr(prereq, "code", None)
            if code:
                codes.append(code)
        data.prerequisite_codes = sorted(set(codes), key=str.upper)
        return data

    def list_courses(
        self,
        *,
        skip: int,
        limit: int,
        is_active: bool | None = None,
        q: str | None = None,
        department_id: int | None = None,
        kind: str | None = None,
    ) -> CourseListResponse:
        items, total = self.repo.list(
            skip=skip,
            limit=limit,
            is_active=is_active,
            q=q,
            department_id=department_id,
            kind=kind,
        )
        return CourseListResponse(
            items=[self._to_read(item) for item in items],
            total=total,
            skip=skip,
            limit=limit,
        )

    def export_excel(
        self,
        *,
        is_active: bool | None = None,
        q: str | None = None,
        department_id: int | None = None,
        kind: str | None = None,
    ) -> tuple[bytes, int]:
        result = self.list_courses(
            skip=0,
            limit=10_000,
            is_active=is_active,
            q=q,
            department_id=department_id,
            kind=kind,
        )
        content = export_courses_excel(list(result.items))
        return content, len(result.items)

    def get_course(self, course_id: int) -> CourseRead:
        course = self.repo.get_by_id(course_id)
        if course is None:
            raise NotFoundError("Course not found", details={"id": course_id})
        return self._to_read(course)

    def create_course(self, payload: CourseCreate) -> CourseRead:
        self._ensure_unique_code(payload.code)
        self._ensure_department_exists(payload.department_id)
        course = Course(
            code=payload.code,
            name=payload.name,
            credit_hours=payload.credit_hours,
            department_id=payload.department_id,
            semester=payload.semester,
            is_active=payload.is_active,
        )
        self.repo.create(course)
        record_audit(
            self.repo.db,
            action="course.created",
            message=f"Created course {payload.code} — {payload.name}",
            entity_type="course",
            entity_id=course.id,
            details={"code": payload.code, "name": payload.name},
        )
        self.repo.commit()
        return self._to_read(self.repo.refresh(course))

    def update_course(self, course_id: int, payload: CourseUpdate) -> CourseRead:
        course = self.repo.get_by_id(course_id)
        if course is None:
            raise NotFoundError("Course not found", details={"id": course_id})
        self._ensure_unique_code(payload.code, exclude_id=course_id)
        self._ensure_department_exists(payload.department_id)
        course.code = payload.code
        course.name = payload.name
        course.credit_hours = payload.credit_hours
        course.department_id = payload.department_id
        course.semester = payload.semester
        course.is_active = payload.is_active
        record_audit(
            self.repo.db,
            action="course.updated",
            message=f"Updated course {payload.code} — {payload.name}",
            entity_type="course",
            entity_id=course_id,
            details={"code": payload.code, "name": payload.name},
        )
        self.repo.commit()
        return self._to_read(self.repo.refresh(course))

    def delete_course(self, course_id: int) -> None:
        course = self.repo.get_by_id(course_id)
        if course is None:
            raise NotFoundError("Course not found", details={"id": course_id})

        offering_count = self.repo.offering_count(course_id)
        prerequisite_count = self.repo.prerequisite_count(course_id)
        if offering_count or prerequisite_count:
            raise ConflictError(
                "Cannot delete course while offerings or prerequisites reference it",
                details={
                    "id": course_id,
                    "offering_count": offering_count,
                    "prerequisite_count": prerequisite_count,
                },
            )

        code, name = course.code, course.name
        self.repo.delete(course)
        record_audit(
            self.repo.db,
            action="course.deleted",
            message=f"Deleted course {code} — {name}",
            entity_type="course",
            entity_id=course_id,
            details={"code": code, "name": name},
        )
        self.repo.commit()

    def delete_all_courses(self) -> CourseBulkDeleteResult:
        counts = self.repo.delete_all_with_dependents()
        result = CourseBulkDeleteResult(**counts)
        record_audit(
            self.repo.db,
            action="course.deleted_all",
            message=(
                f"Deleted all courses ({result.deleted_courses}), including "
                f"{result.deleted_offerings} offerings"
            ),
            entity_type="course",
            details=counts,
        )
        self.repo.commit()
        return result
