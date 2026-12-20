"""Persistence for course offerings (Preferences)."""

from sqlalchemy import func, select
from sqlalchemy.orm import joinedload, selectinload

from app.models.catalog import Course, Section
from app.models.enums import OfferingGroup
from app.models.offerings import CourseOffering, TeachingAssignment
from app.models.people import Assignee, Batch, Faculty
from app.models.reference import CurriculumSlot, Term
from app.repositories.base import BaseRepository


class OfferingRepository(BaseRepository):
    def _load_options(self):
        return (
            joinedload(CourseOffering.term),
            joinedload(CourseOffering.course).joinedload(Course.department),
            joinedload(CourseOffering.section),
            joinedload(CourseOffering.batch).joinedload(Batch.program),
            joinedload(CourseOffering.curriculum_slot),
            selectinload(CourseOffering.teaching_assignments)
            .joinedload(TeachingAssignment.assignee)
            .options(
                joinedload(Assignee.faculty).joinedload(Faculty.rank),
                joinedload(Assignee.faculty).joinedload(Faculty.department),
                joinedload(Assignee.department),
            ),
        )

    def _board_load_options(self):
        """Leaner eager-load for preference board (skips term + curriculum_slot)."""
        return (
            joinedload(CourseOffering.course).joinedload(Course.department),
            joinedload(CourseOffering.section),
            joinedload(CourseOffering.batch).joinedload(Batch.program),
            selectinload(CourseOffering.teaching_assignments)
            .joinedload(TeachingAssignment.assignee)
            .options(
                joinedload(Assignee.faculty).joinedload(Faculty.rank),
                joinedload(Assignee.faculty).joinedload(Faculty.department),
                joinedload(Assignee.department),
            ),
        )

    def get_by_id(self, offering_id: int) -> CourseOffering | None:
        stmt = (
            select(CourseOffering)
            .where(CourseOffering.id == offering_id)
            .options(*self._load_options())
        )
        return self.db.scalars(stmt).unique().first()

    def list(
        self,
        *,
        skip: int,
        limit: int,
        term_id: int | None = None,
        course_id: int | None = None,
        section_id: int | None = None,
        batch_id: int | None = None,
        assignee_id: int | None = None,
    ) -> tuple[list[CourseOffering], int]:
        filters = []
        if term_id is not None:
            filters.append(CourseOffering.term_id == term_id)
        if course_id is not None:
            filters.append(CourseOffering.course_id == course_id)
        if section_id is not None:
            filters.append(CourseOffering.section_id == section_id)
        if batch_id is not None:
            filters.append(CourseOffering.batch_id == batch_id)

        count_stmt = select(func.count()).select_from(CourseOffering)
        list_stmt = (
            select(CourseOffering)
            .options(*self._load_options())
            .order_by(CourseOffering.id)
            .offset(skip)
            .limit(limit)
        )

        if assignee_id is not None:
            count_stmt = (
                count_stmt.join(TeachingAssignment)
                .where(
                    TeachingAssignment.assignee_id == assignee_id,
                    TeachingAssignment.preference_rank == 1,
                )
            )
            list_stmt = list_stmt.join(TeachingAssignment).where(
                TeachingAssignment.assignee_id == assignee_id,
                TeachingAssignment.preference_rank == 1,
            )

        if filters:
            count_stmt = count_stmt.where(*filters)
            list_stmt = list_stmt.where(*filters)

        total = int(self.db.scalar(count_stmt) or 0)
        items = list(self.db.scalars(list_stmt).unique().all())
        return items, total

    def find_duplicate(
        self,
        *,
        term_id: int,
        course_id: int,
        section_id: int,
        offering_group: OfferingGroup,
        exclude_id: int | None = None,
    ) -> CourseOffering | None:
        stmt = select(CourseOffering).where(
            CourseOffering.term_id == term_id,
            CourseOffering.course_id == course_id,
            CourseOffering.section_id == section_id,
            CourseOffering.offering_group == offering_group,
        )
        if exclude_id is not None:
            stmt = stmt.where(CourseOffering.id != exclude_id)
        return self.db.scalars(stmt).first()

    def get_term(self, term_id: int) -> Term | None:
        return self.db.get(Term, term_id)

    def get_course(self, course_id: int) -> Course | None:
        return self.db.get(Course, course_id)

    def get_section(self, section_id: int) -> Section | None:
        return self.db.get(Section, section_id)

    def get_batch(self, batch_id: int) -> Batch | None:
        return self.db.get(Batch, batch_id)

    def get_curriculum_slot(self, slot_id: int) -> CurriculumSlot | None:
        return self.db.get(CurriculumSlot, slot_id)

    def get_assignee(self, assignee_id: int) -> Assignee | None:
        return self.db.get(Assignee, assignee_id)

    def get_primary_assignment(self, offering_id: int) -> TeachingAssignment | None:
        stmt = select(TeachingAssignment).where(
            TeachingAssignment.offering_id == offering_id,
            TeachingAssignment.preference_rank == 1,
        )
        return self.db.scalars(stmt).first()

    def upsert_primary_assignment(
        self,
        *,
        offering_id: int,
        assignee_id: int | None,
    ) -> None:
        existing = self.get_primary_assignment(offering_id)
        if assignee_id is None:
            if existing is not None:
                self.db.delete(existing)
                self.db.flush()
            return
        if existing is None:
            self.db.add(
                TeachingAssignment(
                    offering_id=offering_id,
                    assignee_id=assignee_id,
                    preference_rank=1,
                )
            )
        else:
            existing.assignee_id = assignee_id
        self.db.flush()

    def upsert_rank_assignment(
        self,
        *,
        offering_id: int,
        rank: int,
        assignee_id: int | None,
    ) -> None:
        existing = self.db.scalars(
            select(TeachingAssignment).where(
                TeachingAssignment.offering_id == offering_id,
                TeachingAssignment.preference_rank == rank,
            )
        ).first()
        if assignee_id is None:
            if existing is not None:
                self.db.delete(existing)
                self.db.flush()
            return
        if existing is None:
            self.db.add(
                TeachingAssignment(
                    offering_id=offering_id,
                    assignee_id=assignee_id,
                    preference_rank=rank,
                )
            )
        else:
            existing.assignee_id = assignee_id
        self.db.flush()

    def clear_rank_assignments(
        self,
        *,
        term_id: int,
        ranks: list[int],
        offering_ids: list[int] | None = None,
    ) -> dict[str, int]:
        """Delete teaching assignments for the given ranks; return cleared counts."""
        if not ranks:
            return {
                "offerings_touched": 0,
                "cleared_pref1": 0,
                "cleared_pref2": 0,
            }

        offering_filter = select(CourseOffering.id).where(CourseOffering.term_id == term_id)
        if offering_ids:
            offering_filter = offering_filter.where(CourseOffering.id.in_(offering_ids))

        target_ids = list(self.db.scalars(offering_filter).all())
        if not target_ids:
            return {
                "offerings_touched": 0,
                "cleared_pref1": 0,
                "cleared_pref2": 0,
            }

        existing = list(
            self.db.scalars(
                select(TeachingAssignment).where(
                    TeachingAssignment.offering_id.in_(target_ids),
                    TeachingAssignment.preference_rank.in_(ranks),
                )
            ).all()
        )
        cleared = {1: 0, 2: 0}
        touched: set[int] = set()
        for assignment in existing:
            rank = int(assignment.preference_rank)
            if rank in cleared:
                cleared[rank] += 1
            touched.add(assignment.offering_id)
            self.db.delete(assignment)
        self.db.flush()
        return {
            "offerings_touched": len(touched),
            "cleared_pref1": cleared[1],
            "cleared_pref2": cleared[2],
        }

    def list_for_term(
        self,
        term_id: int,
        *,
        board: bool = False,
    ) -> list[CourseOffering]:
        options = self._board_load_options() if board else self._load_options()
        stmt = (
            select(CourseOffering)
            .where(CourseOffering.term_id == term_id)
            .options(*options)
            .order_by(
                CourseOffering.batch_id.nulls_last(),
                CourseOffering.sort_order,
                CourseOffering.id,
            )
        )
        return list(self.db.scalars(stmt).unique().all())

    def next_sort_order(
        self,
        *,
        term_id: int,
        batch_id: int | None,
        offering_group: OfferingGroup | None = None,
    ) -> int:
        stmt = select(func.coalesce(func.max(CourseOffering.sort_order), 0)).where(
            CourseOffering.term_id == term_id
        )
        if offering_group == OfferingGroup.repeat:
            stmt = stmt.where(CourseOffering.offering_group == OfferingGroup.repeat)
        elif offering_group in (
            OfferingGroup.ms_cs,
            OfferingGroup.ms_ds,
            OfferingGroup.graduate,
        ):
            if offering_group == OfferingGroup.graduate:
                stmt = stmt.where(
                    CourseOffering.offering_group.in_(
                        (OfferingGroup.ms_cs, OfferingGroup.graduate)
                    )
                )
            else:
                stmt = stmt.where(CourseOffering.offering_group == offering_group)
        else:
            stmt = stmt.where(CourseOffering.offering_group == OfferingGroup.regular)
            if batch_id is None:
                stmt = stmt.where(CourseOffering.batch_id.is_(None))
            else:
                stmt = stmt.where(CourseOffering.batch_id == batch_id)
        current = self.db.scalar(stmt) or 0
        return int(current) + 1

    def reorder_batch(
        self,
        *,
        term_id: int,
        batch_id: int | None,
        ordered_ids: list[int],
        offering_group: OfferingGroup | None = None,
    ) -> None:
        stmt = select(CourseOffering).where(CourseOffering.term_id == term_id)
        if offering_group == OfferingGroup.repeat:
            stmt = stmt.where(CourseOffering.offering_group == OfferingGroup.repeat)
        elif offering_group in (
            OfferingGroup.ms_cs,
            OfferingGroup.ms_ds,
            OfferingGroup.graduate,
        ):
            if offering_group == OfferingGroup.graduate:
                stmt = stmt.where(
                    CourseOffering.offering_group.in_(
                        (OfferingGroup.ms_cs, OfferingGroup.graduate)
                    )
                )
            else:
                stmt = stmt.where(CourseOffering.offering_group == offering_group)
        else:
            stmt = stmt.where(CourseOffering.offering_group == OfferingGroup.regular)
            if batch_id is None:
                stmt = stmt.where(CourseOffering.batch_id.is_(None))
            else:
                stmt = stmt.where(CourseOffering.batch_id == batch_id)
        offerings = list(self.db.scalars(stmt).all())
        by_id = {o.id: o for o in offerings}
        if set(ordered_ids) != set(by_id.keys()):
            raise ValueError("ordered_ids must include every offering in the batch")
        for index, offering_id in enumerate(ordered_ids, start=1):
            by_id[offering_id].sort_order = index
        self.db.flush()

    def list_assignees(self) -> list[Assignee]:
        stmt = (
            select(Assignee)
            .options(
                joinedload(Assignee.faculty).joinedload(Faculty.rank),
                joinedload(Assignee.faculty).joinedload(Faculty.department),
                joinedload(Assignee.department),
            )
            .order_by(Assignee.id)
        )
        return list(self.db.scalars(stmt).unique().all())

    def refresh(self, offering: CourseOffering) -> CourseOffering:
        self.db.refresh(offering)
        return self.get_by_id(offering.id) or offering
