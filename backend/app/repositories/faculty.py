"""Persistence access for Faculty (Teachers API)."""

from sqlalchemy import func, select
from sqlalchemy.orm import joinedload

from app.models.enums import AssigneeKind
from app.models.offerings import TeachingAssignment
from app.models.people import Assignee, Faculty
from app.models.reference import Department, FacultyRank
from app.repositories.base import BaseRepository


class FacultyRepository(BaseRepository):
    def get_by_id(self, faculty_id: int) -> Faculty | None:
        stmt = (
            select(Faculty)
            .where(Faculty.id == faculty_id)
            .options(
                joinedload(Faculty.department),
                joinedload(Faculty.rank),
                joinedload(Faculty.assignee),
            )
        )
        return self.db.scalars(stmt).first()

    def list(
        self,
        *,
        skip: int,
        limit: int,
        department_id: int | None = None,
        is_active: bool | None = None,
        q: str | None = None,
    ) -> tuple[list[Faculty], int]:
        filters = []
        if department_id is not None:
            filters.append(Faculty.department_id == department_id)
        if is_active is not None:
            filters.append(Faculty.is_active.is_(is_active))
        if q:
            pattern = f"%{q.strip()}%"
            filters.append(
                (Faculty.full_name.ilike(pattern)) | (Faculty.display_name.ilike(pattern))
            )

        count_stmt = select(func.count()).select_from(Faculty)
        list_stmt = (
            select(Faculty)
            .options(
                joinedload(Faculty.department),
                joinedload(Faculty.rank),
                joinedload(Faculty.assignee),
            )
            .order_by(
                Faculty.department_id,
                Faculty.sort_order,
                Faculty.id,
            )
            .offset(skip)
            .limit(limit)
        )
        if filters:
            count_stmt = count_stmt.where(*filters)
            list_stmt = list_stmt.where(*filters)

        total = int(self.db.scalar(count_stmt) or 0)
        items = list(self.db.scalars(list_stmt).unique().all())
        return items, total

    def get_department(self, department_id: int) -> Department | None:
        return self.db.get(Department, department_id)

    def get_rank(self, rank_id: int) -> FacultyRank | None:
        return self.db.get(FacultyRank, rank_id)

    def find_duplicate_name(
        self,
        *,
        department_id: int,
        full_name: str,
        exclude_id: int | None = None,
    ) -> Faculty | None:
        stmt = select(Faculty).where(
            Faculty.department_id == department_id,
            Faculty.full_name == full_name,
        )
        if exclude_id is not None:
            stmt = stmt.where(Faculty.id != exclude_id)
        return self.db.scalars(stmt).first()

    def create_assignee_for_faculty(self, faculty_id: int) -> Assignee:
        assignee = Assignee(kind=AssigneeKind.faculty, faculty_id=faculty_id)
        self.db.add(assignee)
        self.db.flush()
        return assignee

    def assignment_count_for_faculty(self, faculty_id: int) -> int:
        stmt = (
            select(func.count())
            .select_from(TeachingAssignment)
            .join(Assignee, TeachingAssignment.assignee_id == Assignee.id)
            .where(Assignee.faculty_id == faculty_id)
        )
        return int(self.db.scalar(stmt) or 0)

    def delete(self, faculty: Faculty) -> None:
        if faculty.assignee is not None:
            self.db.delete(faculty.assignee)
            self.db.flush()
        # Close the gap in the department ordering sequence.
        dept_id = faculty.department_id
        removed_sort = int(faculty.sort_order)
        self.db.delete(faculty)
        self.db.flush()
        peers = self.db.scalars(
            select(Faculty).where(
                Faculty.department_id == dept_id,
                Faculty.sort_order > removed_sort,
            )
        ).all()
        for peer in peers:
            peer.sort_order = int(peer.sort_order) - 1
        self.db.flush()

    def refresh(self, faculty: Faculty) -> Faculty:
        self.db.refresh(faculty)
        return self.get_by_id(faculty.id) or faculty
