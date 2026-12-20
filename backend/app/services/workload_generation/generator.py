"""
Generate Workload-Overall / Workload-Final structures from DB.

Matches Excel logic: Preferences (primary assignments) are the source of truth;
workload is a derived pivot ordered by assignment sequence per assignee.
"""

from __future__ import annotations

from collections import defaultdict
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload, selectinload

from app.core.exceptions import NotFoundError
from app.models.enums import AssigneeKind
from app.models.offerings import CourseOffering, TeachingAssignment
from app.models.people import Assignee, Faculty
from app.models.reference import FacultyRank, Term
from app.services.preference_load import (
    assignee_max_courses,
    assignee_rank_code,
    load_status_for,
)
from app.services.preferences import _note_and_pref_v1
from app.services.workload_generation.models import (
    GeneratedWorkload,
    WorkloadCourseSlot,
    WorkloadPersonBlock,
    WorkloadUnassignedOffering,
)


class WorkloadGenerationService:
    def __init__(self, db: Session) -> None:
        self.db = db

    def generate(self, term_id: int, *, max_slots: int = 5) -> GeneratedWorkload:
        if max_slots < 1 or max_slots > 12:
            max_slots = 5

        term = self.db.get(Term, term_id)
        if term is None:
            raise NotFoundError("Term not found", details={"term_id": term_id})

        offerings = list(
            self.db.scalars(
                select(CourseOffering)
                .where(CourseOffering.term_id == term_id)
                .options(
                    joinedload(CourseOffering.course),
                    joinedload(CourseOffering.section),
                    joinedload(CourseOffering.curriculum_slot),
                    joinedload(CourseOffering.batch),
                    selectinload(CourseOffering.teaching_assignments)
                    .joinedload(TeachingAssignment.assignee)
                    .joinedload(Assignee.faculty)
                    .joinedload(Faculty.rank),
                    selectinload(CourseOffering.teaching_assignments)
                    .joinedload(TeachingAssignment.assignee)
                    .joinedload(Assignee.faculty)
                    .joinedload(Faculty.department),
                    selectinload(CourseOffering.teaching_assignments)
                    .joinedload(TeachingAssignment.assignee)
                    .joinedload(Assignee.department),
                )
                .order_by(CourseOffering.id)
            )
            .unique()
            .all()
        )

        by_assignee: dict[int, list[tuple[int, CourseOffering]]] = defaultdict(list)
        assignee_meta: dict[int, Assignee] = {}
        unassigned_offerings: list[WorkloadUnassignedOffering] = []

        for offering in offerings:
            primary = next(
                (
                    ta
                    for ta in offering.teaching_assignments
                    if ta.preference_rank == 1
                ),
                None,
            )
            if primary is None:
                course = offering.course
                note, _pref_v1 = _note_and_pref_v1(offering.notes)
                type_label = note
                if not type_label and offering.curriculum_slot is not None:
                    type_label = offering.curriculum_slot.label
                group = offering.offering_group
                group_value = group.value if group is not None else None
                unassigned_offerings.append(
                    WorkloadUnassignedOffering(
                        offering_id=offering.id,
                        course_code=course.code if course else None,
                        course_title=course.name if course else None,
                        section_code=(
                            offering.section.code if offering.section else None
                        ),
                        course_type=type_label,
                        credit_hours=course.credit_hours if course else None,
                        students=offering.expected_students,
                        offering_group=group_value,
                        batch_label=offering.batch.label if offering.batch else None,
                    )
                )
                continue
            # Workload Final is faculty-only — skip department / placeholder buckets
            # (e.g. S&H, EE & CE) used on Preferences for external courses.
            if primary.assignee is None or primary.assignee.kind != AssigneeKind.faculty:
                continue
            by_assignee[primary.assignee_id].append((primary.id, offering))
            assignee_meta[primary.assignee_id] = primary.assignee

        faculty_assignees = list(
            self.db.scalars(
                select(Assignee)
                .where(Assignee.kind == AssigneeKind.faculty)
                .options(
                    joinedload(Assignee.faculty).joinedload(Faculty.rank),
                    joinedload(Assignee.faculty).joinedload(Faculty.department),
                )
            )
            .unique()
            .all()
        )
        # Prefer active faculty in Teachers roster order; still keep inactive
        # assignees if they somehow hold Pref-1 rows for the term.
        active_faculty_assignees = [
            a
            for a in faculty_assignees
            if a.faculty is not None and a.faculty.is_active
        ]
        for assignee in active_faculty_assignees:
            assignee_meta.setdefault(assignee.id, assignee)
            by_assignee.setdefault(assignee.id, [])

        def faculty_sort_key(assignee: Assignee) -> tuple[int, int, int]:
            faculty = assignee.faculty
            if faculty is None:
                return (10**9, 10**9, assignee.id)
            return (faculty.sort_order, faculty.id, assignee.id)

        ordered_assignee_ids: list[int] = []
        seen: set[int] = set()
        for assignee in sorted(active_faculty_assignees, key=faculty_sort_key):
            ordered_assignee_ids.append(assignee.id)
            seen.add(assignee.id)
        # Include inactive faculty only if they still hold Pref-1 rows this term.
        for assignee_id, items in sorted(by_assignee.items()):
            if assignee_id in seen or not items:
                continue
            assignee = assignee_meta.get(assignee_id)
            if assignee is None or assignee.kind != AssigneeKind.faculty:
                continue
            ordered_assignee_ids.append(assignee_id)
            seen.add(assignee_id)

        people: list[WorkloadPersonBlock] = []
        serial = 0
        for assignee_id in ordered_assignee_ids:
            assignee = assignee_meta.get(assignee_id) or self.db.get(Assignee, assignee_id)
            if assignee is None:
                continue
            serial += 1
            name, designation = self._display_identity(assignee)
            sequenced = sorted(by_assignee.get(assignee_id, []), key=lambda t: t[0])
            slots: list[WorkloadCourseSlot] = []
            total = Decimal("0")
            max_courses = assignee_max_courses(assignee)
            rank_code = assignee_rank_code(assignee)

            for index, (_assignment_id, offering) in enumerate(sequenced, start=1):
                course = offering.course
                credits = course.credit_hours if course else None
                if credits is not None:
                    total += Decimal(credits)
                note, _pref_v1 = _note_and_pref_v1(offering.notes)
                type_label = note
                if not type_label and offering.curriculum_slot is not None:
                    type_label = offering.curriculum_slot.label
                status = load_status_for(
                    rank_code,
                    index,
                    max_courses,
                    assignee_id=assignee_id,
                )
                slots.append(
                    WorkloadCourseSlot(
                        course_no=index,
                        course_code=course.code if course else None,
                        course_title=course.name if course else None,
                        section_code=(
                            offering.section.code if offering.section else None
                        ),
                        course_type=type_label,
                        credit_hours=credits,
                        students=offering.expected_students,
                        offering_id=offering.id,
                        is_visiting=status.level == "visiting",
                        load_level=status.level,
                        load_message=status.message,
                    )
                )

            while len(slots) < max_slots:
                slots.append(WorkloadCourseSlot(course_no=len(slots) + 1))

            department_code = None
            if assignee.faculty is not None and assignee.faculty.department is not None:
                department_code = assignee.faculty.department.code

            people.append(
                WorkloadPersonBlock(
                    serial_no=serial,
                    assignee_id=assignee_id,
                    faculty_id=assignee.faculty_id,
                    name=name,
                    designation=designation,
                    pref1_count=len(sequenced),
                    total_credit_hours=total,
                    department_code=department_code,
                    max_courses=max_courses,
                    slots=slots,
                )
            )

        unassigned_offerings.sort(
            key=lambda item: (
                (item.course_code or "").casefold(),
                (item.section_code or "").casefold(),
                item.offering_id,
            )
        )

        return GeneratedWorkload(
            term_id=term.id,
            term_name=term.name,
            max_slots=max_slots,
            people=people,
            unassigned_offering_count=len(unassigned_offerings),
            unassigned_offerings=unassigned_offerings,
        )

    def _display_identity(self, assignee: Assignee) -> tuple[str, str]:
        if assignee.kind == AssigneeKind.faculty and assignee.faculty is not None:
            faculty = assignee.faculty
            rank: FacultyRank | None = faculty.rank
            designation = rank.name if rank else ""
            return faculty.display_name, designation
        if assignee.kind == AssigneeKind.department and assignee.department is not None:
            return assignee.department.name, "Department"
        if assignee.kind == AssigneeKind.placeholder:
            return assignee.label or "No Faculty Assigned", "Placeholder"
        return f"Assignee #{assignee.id}", ""
