"""Persistence for courses."""

from sqlalchemy import delete, func, or_, select
from sqlalchemy.orm import joinedload, selectinload

from app.models.catalog import Course
from app.models.offerings import CourseOffering
from app.models.planning import CoursePrerequisite, PlannedCoreStrength
from app.repositories.base import BaseRepository
from app.utils.course_kind import LAB_CODE_PREFIXES

_COURSE_LOAD_OPTIONS = (
    joinedload(Course.department),
    selectinload(Course.prerequisites).joinedload(CoursePrerequisite.prerequisite_course),
)


class CourseRepository(BaseRepository):
    def get_by_id(self, course_id: int) -> Course | None:
        stmt = (
            select(Course)
            .options(*_COURSE_LOAD_OPTIONS)
            .where(Course.id == course_id)
        )
        return self.db.scalars(stmt).unique().first()

    def list(
        self,
        *,
        skip: int,
        limit: int,
        is_active: bool | None = None,
        q: str | None = None,
        department_id: int | None = None,
        kind: str | None = None,
    ) -> tuple[list[Course], int]:
        filters = []
        if is_active is not None:
            filters.append(Course.is_active.is_(is_active))
        if department_id is not None:
            filters.append(Course.department_id == department_id)
        if q:
            pattern = f"%{q.strip()}%"
            filters.append((Course.code.ilike(pattern)) | (Course.name.ilike(pattern)))
        if kind in {"labs", "lab"}:
            filters.append(
                or_(
                    *[
                        Course.code.ilike(f"{prefix}%")
                        for prefix in LAB_CODE_PREFIXES
                    ]
                )
            )
        elif kind in {"courses", "theory", "no_labs"}:
            filters.append(
                ~or_(
                    *[
                        Course.code.ilike(f"{prefix}%")
                        for prefix in LAB_CODE_PREFIXES
                    ]
                )
            )

        count_stmt = select(func.count()).select_from(Course)
        list_stmt = (
            select(Course)
            .options(*_COURSE_LOAD_OPTIONS)
            .order_by(Course.id)
            .offset(skip)
            .limit(limit)
        )
        if filters:
            count_stmt = count_stmt.where(*filters)
            list_stmt = list_stmt.where(*filters)

        total = int(self.db.scalar(count_stmt) or 0)
        items = list(self.db.scalars(list_stmt).unique().all())
        return items, total

    def find_by_code(self, code: str, *, exclude_id: int | None = None) -> Course | None:
        stmt = select(Course).where(func.lower(Course.code) == code.strip().lower())
        if exclude_id is not None:
            stmt = stmt.where(Course.id != exclude_id)
        return self.db.scalars(stmt).first()

    def offering_count(self, course_id: int) -> int:
        stmt = select(func.count()).select_from(CourseOffering).where(
            CourseOffering.course_id == course_id
        )
        return int(self.db.scalar(stmt) or 0)

    def prerequisite_count(self, course_id: int) -> int:
        stmt = select(func.count()).select_from(CoursePrerequisite).where(
            (CoursePrerequisite.course_id == course_id)
            | (CoursePrerequisite.prerequisite_course_id == course_id)
        )
        return int(self.db.scalar(stmt) or 0)

    def count_all(self) -> int:
        return int(self.db.scalar(select(func.count()).select_from(Course)) or 0)

    def delete_all_with_dependents(self) -> dict[str, int]:
        """Remove every course after clearing RESTRICT dependents.

        Teaching assignments cascade from offerings. Course type assignments and
        prerequisite-program rows cascade from their parents.
        """
        course_count = self.count_all()
        offering_count = int(
            self.db.scalar(select(func.count()).select_from(CourseOffering)) or 0
        )
        prerequisite_count = int(
            self.db.scalar(select(func.count()).select_from(CoursePrerequisite)) or 0
        )
        planned_count = int(
            self.db.scalar(select(func.count()).select_from(PlannedCoreStrength)) or 0
        )

        self.db.execute(delete(CourseOffering))
        self.db.execute(delete(CoursePrerequisite))
        self.db.execute(delete(PlannedCoreStrength))
        self.db.execute(delete(Course))
        self.db.flush()

        return {
            "deleted_courses": course_count,
            "deleted_offerings": offering_count,
            "deleted_prerequisites": prerequisite_count,
            "deleted_planned_core_strengths": planned_count,
        }
