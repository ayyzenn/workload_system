"""Persistence for teaching assignments (Workload)."""

from sqlalchemy import func, select
from sqlalchemy.orm import joinedload

from app.models.catalog import Course
from app.models.offerings import CourseOffering, TeachingAssignment
from app.models.people import Assignee, Faculty
from app.models.reference import Department, FacultyRank, Term
from app.repositories.base import BaseRepository


class TeachingAssignmentRepository(BaseRepository):
    def _load_options(self):
        return (
            joinedload(TeachingAssignment.offering).joinedload(CourseOffering.term),
            joinedload(TeachingAssignment.offering).joinedload(CourseOffering.course),
            joinedload(TeachingAssignment.offering).joinedload(CourseOffering.section),
            joinedload(TeachingAssignment.assignee).joinedload(Assignee.faculty).joinedload(
                Faculty.department
            ),
            joinedload(TeachingAssignment.assignee).joinedload(Assignee.faculty).joinedload(
                Faculty.rank
            ),
        )

    def get_by_id(self, assignment_id: int) -> TeachingAssignment | None:
        stmt = (
            select(TeachingAssignment)
            .where(TeachingAssignment.id == assignment_id)
            .options(*self._load_options())
        )
        return self.db.scalars(stmt).unique().first()

    def list(
        self,
        *,
        skip: int,
        limit: int,
        term_id: int | None = None,
        offering_id: int | None = None,
        assignee_id: int | None = None,
        faculty_id: int | None = None,
        preference_rank: int | None = None,
    ) -> tuple[list[TeachingAssignment], int]:
        filters = []
        if offering_id is not None:
            filters.append(TeachingAssignment.offering_id == offering_id)
        if assignee_id is not None:
            filters.append(TeachingAssignment.assignee_id == assignee_id)
        if preference_rank is not None:
            filters.append(TeachingAssignment.preference_rank == preference_rank)

        count_stmt = select(func.count()).select_from(TeachingAssignment)
        list_stmt = (
            select(TeachingAssignment)
            .options(*self._load_options())
            .order_by(TeachingAssignment.id)
            .offset(skip)
            .limit(limit)
        )

        needs_offering_join = term_id is not None
        needs_assignee_join = faculty_id is not None

        if needs_offering_join:
            count_stmt = count_stmt.join(CourseOffering)
            list_stmt = list_stmt.join(CourseOffering)
            filters.append(CourseOffering.term_id == term_id)

        if needs_assignee_join:
            count_stmt = count_stmt.join(Assignee)
            list_stmt = list_stmt.join(Assignee)
            filters.append(Assignee.faculty_id == faculty_id)

        if filters:
            count_stmt = count_stmt.where(*filters)
            list_stmt = list_stmt.where(*filters)

        total = int(self.db.scalar(count_stmt) or 0)
        items = list(self.db.scalars(list_stmt).unique().all())
        return items, total

    def find_duplicate_rank(
        self,
        *,
        offering_id: int,
        preference_rank: int,
        exclude_id: int | None = None,
    ) -> TeachingAssignment | None:
        stmt = select(TeachingAssignment).where(
            TeachingAssignment.offering_id == offering_id,
            TeachingAssignment.preference_rank == preference_rank,
        )
        if exclude_id is not None:
            stmt = stmt.where(TeachingAssignment.id != exclude_id)
        return self.db.scalars(stmt).first()

    def get_offering(self, offering_id: int) -> CourseOffering | None:
        return self.db.get(CourseOffering, offering_id)

    def get_assignee(self, assignee_id: int) -> Assignee | None:
        return self.db.get(Assignee, assignee_id)

    def get_term(self, term_id: int) -> Term | None:
        return self.db.get(Term, term_id)

    def faculty_workload_summary(self, term_id: int) -> list[dict]:
        stmt = (
            select(
                Faculty.id,
                Faculty.display_name,
                Department.code,
                FacultyRank.code,
                func.count(CourseOffering.id),
                func.coalesce(func.sum(Course.credit_hours), 0),
            )
            .select_from(TeachingAssignment)
            .join(CourseOffering, TeachingAssignment.offering_id == CourseOffering.id)
            .join(Course, CourseOffering.course_id == Course.id)
            .join(Assignee, TeachingAssignment.assignee_id == Assignee.id)
            .join(Faculty, Assignee.faculty_id == Faculty.id)
            .join(Department, Faculty.department_id == Department.id)
            .join(FacultyRank, Faculty.rank_id == FacultyRank.id)
            .where(
                CourseOffering.term_id == term_id,
                TeachingAssignment.preference_rank == 1,
            )
            .group_by(Faculty.id, Faculty.display_name, Department.code, FacultyRank.code)
            .order_by(Faculty.display_name)
        )
        rows = self.db.execute(stmt).all()
        return [
            {
                "faculty_id": row[0],
                "faculty_name": row[1],
                "department_code": row[2],
                "rank_code": row[3],
                "offering_count": int(row[4]),
                "total_credit_hours": float(row[5]),
            }
            for row in rows
        ]

    def refresh(self, assignment: TeachingAssignment) -> TeachingAssignment:
        self.db.refresh(assignment)
        return self.get_by_id(assignment.id) or assignment
