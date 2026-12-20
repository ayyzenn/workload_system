"""Workload use-cases (teaching assignments + faculty summary)."""

from app.core.exceptions import ConflictError, NotFoundError, ValidationAppError
from app.models.enums import TermStatus
from app.models.offerings import TeachingAssignment
from app.repositories.teaching_assignment import TeachingAssignmentRepository
from app.schemas.workload import (
    WorkloadAssignmentCreate,
    WorkloadAssignmentListResponse,
    WorkloadAssignmentRead,
    WorkloadAssignmentUpdate,
    WorkloadFinalizeResponse,
    WorkloadSummaryItem,
    WorkloadSummaryResponse,
)
from app.services.audit import record_audit


def _to_read(assignment: TeachingAssignment) -> WorkloadAssignmentRead:
    offering = assignment.offering
    assignee = assignment.assignee
    faculty = assignee.faculty if assignee else None
    return WorkloadAssignmentRead(
        id=assignment.id,
        offering_id=assignment.offering_id,
        assignee_id=assignment.assignee_id,
        preference_rank=assignment.preference_rank,
        term_id=offering.term_id if offering else None,
        term_name=offering.term.name if offering and offering.term else None,
        course_id=offering.course_id if offering else None,
        course_code=offering.course.code if offering and offering.course else None,
        course_name=offering.course.name if offering and offering.course else None,
        credit_hours=(
            float(offering.course.credit_hours)
            if offering and offering.course
            else None
        ),
        section_code=offering.section.code if offering and offering.section else None,
        faculty_id=faculty.id if faculty else None,
        faculty_name=faculty.display_name if faculty else None,
        assignee_kind=assignee.kind.value if assignee else None,
        created_at=assignment.created_at,
        updated_at=assignment.updated_at,
    )


class WorkloadService:
    def __init__(self, repo: TeachingAssignmentRepository) -> None:
        self.repo = repo

    def _ensure_refs(self, *, offering_id: int, assignee_id: int) -> None:
        if self.repo.get_offering(offering_id) is None:
            raise ValidationAppError(
                "Offering/preference not found",
                details={"offering_id": offering_id},
            )
        if self.repo.get_assignee(assignee_id) is None:
            raise ValidationAppError(
                "Assignee not found",
                details={"assignee_id": assignee_id},
            )

    def _ensure_unique_rank(
        self,
        *,
        offering_id: int,
        preference_rank: int,
        exclude_id: int | None = None,
    ) -> None:
        existing = self.repo.find_duplicate_rank(
            offering_id=offering_id,
            preference_rank=preference_rank,
            exclude_id=exclude_id,
        )
        if existing is not None:
            raise ConflictError(
                "Assignment already exists for this offering and preference_rank",
                details={
                    "offering_id": offering_id,
                    "preference_rank": preference_rank,
                    "existing_id": existing.id,
                },
            )

    def list_assignments(
        self,
        *,
        skip: int,
        limit: int,
        term_id: int | None = None,
        offering_id: int | None = None,
        assignee_id: int | None = None,
        faculty_id: int | None = None,
        preference_rank: int | None = None,
    ) -> WorkloadAssignmentListResponse:
        items, total = self.repo.list(
            skip=skip,
            limit=limit,
            term_id=term_id,
            offering_id=offering_id,
            assignee_id=assignee_id,
            faculty_id=faculty_id,
            preference_rank=preference_rank,
        )
        return WorkloadAssignmentListResponse(
            items=[_to_read(item) for item in items],
            total=total,
            skip=skip,
            limit=limit,
        )

    def get_assignment(self, assignment_id: int) -> WorkloadAssignmentRead:
        assignment = self.repo.get_by_id(assignment_id)
        if assignment is None:
            raise NotFoundError(
                "Workload assignment not found",
                details={"id": assignment_id},
            )
        return _to_read(assignment)

    def create_assignment(
        self,
        payload: WorkloadAssignmentCreate,
    ) -> WorkloadAssignmentRead:
        self._ensure_refs(
            offering_id=payload.offering_id,
            assignee_id=payload.assignee_id,
        )
        self._ensure_unique_rank(
            offering_id=payload.offering_id,
            preference_rank=payload.preference_rank,
        )
        assignment = TeachingAssignment(
            offering_id=payload.offering_id,
            assignee_id=payload.assignee_id,
            preference_rank=payload.preference_rank,
        )
        self.repo.create(assignment)
        loaded = self.repo.get_by_id(assignment.id)
        read = _to_read(loaded if loaded is not None else assignment)
        course_label = read.course_code or f"offering #{payload.offering_id}"
        teacher_label = read.faculty_name or f"assignee #{payload.assignee_id}"
        record_audit(
            self.repo.db,
            action="assignment.created",
            message=f"Assigned {course_label} to {teacher_label}",
            entity_type="assignment",
            entity_id=read.id,
            details={
                "offering_id": payload.offering_id,
                "assignee_id": payload.assignee_id,
                "preference_rank": payload.preference_rank,
                "course_code": read.course_code,
                "faculty_name": read.faculty_name,
            },
        )
        self.repo.commit()
        return read

    def update_assignment(
        self,
        assignment_id: int,
        payload: WorkloadAssignmentUpdate,
    ) -> WorkloadAssignmentRead:
        assignment = self.repo.get_by_id(assignment_id)
        if assignment is None:
            raise NotFoundError(
                "Workload assignment not found",
                details={"id": assignment_id},
            )
        self._ensure_refs(
            offering_id=payload.offering_id,
            assignee_id=payload.assignee_id,
        )
        self._ensure_unique_rank(
            offering_id=payload.offering_id,
            preference_rank=payload.preference_rank,
            exclude_id=assignment_id,
        )
        assignment.offering_id = payload.offering_id
        assignment.assignee_id = payload.assignee_id
        assignment.preference_rank = payload.preference_rank
        self.repo.db.flush()
        loaded = self.repo.get_by_id(assignment_id)
        read = _to_read(loaded if loaded is not None else assignment)
        course_label = read.course_code or f"offering #{payload.offering_id}"
        teacher_label = read.faculty_name or f"assignee #{payload.assignee_id}"
        record_audit(
            self.repo.db,
            action="assignment.updated",
            message=f"Updated assignment: {course_label} → {teacher_label}",
            entity_type="assignment",
            entity_id=assignment_id,
            details={
                "preference_rank": payload.preference_rank,
                "course_code": read.course_code,
                "faculty_name": read.faculty_name,
            },
        )
        self.repo.commit()
        return read

    def delete_assignment(self, assignment_id: int) -> None:
        assignment = self.repo.get_by_id(assignment_id)
        if assignment is None:
            raise NotFoundError(
                "Workload assignment not found",
                details={"id": assignment_id},
            )
        read = _to_read(assignment)
        course_label = read.course_code or f"offering #{assignment.offering_id}"
        teacher_label = read.faculty_name or f"assignee #{assignment.assignee_id}"
        self.repo.delete(assignment)
        record_audit(
            self.repo.db,
            action="assignment.deleted",
            message=f"Removed assignment of {course_label} from {teacher_label}",
            entity_type="assignment",
            entity_id=assignment_id,
            details={
                "course_code": read.course_code,
                "faculty_name": read.faculty_name,
            },
        )
        self.repo.commit()

    def summary(self, term_id: int) -> WorkloadSummaryResponse:
        if self.repo.get_term(term_id) is None:
            raise ValidationAppError("Term not found", details={"term_id": term_id})
        rows = self.repo.faculty_workload_summary(term_id)
        return WorkloadSummaryResponse(
            term_id=term_id,
            items=[WorkloadSummaryItem(**row) for row in rows],
        )

    def finalize(self, term_id: int) -> WorkloadFinalizeResponse:
        """Mark a draft term active as a lightweight finalize signal.

        Does not rewrite or persist generated assignments — Workload generation
        remains derived from primary (rank 1) preferences on demand.
        """
        term = self.repo.get_term(term_id)
        if term is None:
            raise ValidationAppError("Term not found", details={"term_id": term_id})

        activated = False
        if term.status == TermStatus.draft:
            term.status = TermStatus.active
            activated = True
            record_audit(
                self.repo.db,
                action="workload.finalized",
                message=f"Finalized workload for {term.name}",
                entity_type="term",
                entity_id=term.id,
                details={"status": "active", "activated": True},
            )
            self.repo.commit()
        else:
            record_audit(
                self.repo.db,
                action="workload.finalized",
                message=f"Finalize confirmed for {term.name} (already {term.status.value})",
                entity_type="term",
                entity_id=term.id,
                details={"status": term.status.value, "activated": False},
                commit=True,
            )

        return WorkloadFinalizeResponse(
            term_id=term.id,
            status=term.status,
            activated=activated,
        )
