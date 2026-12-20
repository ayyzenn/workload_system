"""Shared Pref-1 teaching-load counting (badges + load suggestions).

Walks term offerings in the same stable board order used by Preferences.
HOD/Director count Pref 1–2; everyone else counts Pref 1 only.
Capacity is ``faculty.max_courses`` (lab instructors included — no special default).

The workload-rules API is not consulted here. Rank defaults and faculty
constraint overrides write ``faculty.max_courses``; this module only reads it.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from app.models.enums import OfferingGroup
from app.schemas.preferences import PreferenceLoadStatus
from app.utils.catalog_order import catalog_code_sort_key

_LOAD_LEVEL_RANK = {"ok": 0, "visiting": 1, "error": 2}

_OFFERING_GROUP_LOAD_ORDER = {
    OfferingGroup.regular: 0,
    OfferingGroup.repeat: 1,
    OfferingGroup.ms_cs: 2,
    OfferingGroup.graduate: 2,  # legacy combined MS → with MS (CS)
    OfferingGroup.ms_ds: 3,
}


def assignee_rank_code(assignee: Any) -> str | None:
    if assignee is None or getattr(assignee, "faculty", None) is None:
        return None
    rank = getattr(assignee.faculty, "rank", None)
    code = getattr(rank, "code", None) if rank is not None else None
    return str(code) if code else None


def assignee_max_courses(assignee: Any) -> int | None:
    """Per-teacher cap from Teachers; None for department / placeholder buckets."""
    if assignee is None or getattr(assignee, "faculty", None) is None:
        return None
    value = int(getattr(assignee.faculty, "max_courses", 0) or 0)
    return value if value > 0 else None


def assignee_faculty_id(assignee: Any) -> int | None:
    """Faculty PK for a faculty-kind assignee; None for dept/placeholder."""
    if assignee is None:
        return None
    faculty = getattr(assignee, "faculty", None)
    if faculty is not None:
        fid = getattr(faculty, "id", None)
        if fid is not None:
            return int(fid)
    fid = getattr(assignee, "faculty_id", None)
    return int(fid) if fid is not None else None


def assignment_at(offering: Any, rank: int) -> Any | None:
    for assignment in getattr(offering, "teaching_assignments", None) or []:
        if getattr(assignment, "preference_rank", None) == rank:
            return assignment
    return None


def counts_toward_load(rank_code: str | None, preference_rank: int) -> bool:
    """HOD/Director count Pref 1–2; everyone else only Pref 1."""
    if rank_code in {"hod", "director"}:
        return preference_rank in {1, 2}
    return preference_rank == 1


def load_status_for(
    rank_code: str | None,
    ordinal: int,
    max_courses: int | None,
    assignee_id: int | None = None,
) -> PreferenceLoadStatus:
    """
    Teaching-load rules for this term (per teacher max_courses):

    - 1..max_courses → ok
    - max_courses + 1 → visiting (one visiting slot)
    - max_courses + 2+ → error
    - Department / placeholder (no max_courses): no limit
    """
    if max_courses is None:
        return PreferenceLoadStatus(
            level="ok",
            count=ordinal,
            rank_code=rank_code,
            assignee_id=assignee_id,
            max_courses=None,
        )

    visiting_label = "Visiting lab" if rank_code == "lab_instructor" else "Visiting course"
    over_label = (
        "Lab instructor cannot take more than one visiting lab"
        if rank_code == "lab_instructor"
        else "Cannot take more than one visiting course"
    )

    if ordinal <= max_courses:
        return PreferenceLoadStatus(
            level="ok",
            count=ordinal,
            rank_code=rank_code,
            assignee_id=assignee_id,
            max_courses=max_courses,
        )
    if ordinal == max_courses + 1:
        return PreferenceLoadStatus(
            level="visiting",
            message=visiting_label,
            count=ordinal,
            rank_code=rank_code,
            assignee_id=assignee_id,
            max_courses=max_courses,
        )
    return PreferenceLoadStatus(
        level="error",
        message=over_label,
        count=ordinal,
        rank_code=rank_code,
        assignee_id=assignee_id,
        max_courses=max_courses,
    )


def worse_load_status(
    current: PreferenceLoadStatus | None,
    candidate: PreferenceLoadStatus | None,
) -> PreferenceLoadStatus | None:
    if candidate is None:
        return current
    if current is None:
        return candidate
    if _LOAD_LEVEL_RANK.get(candidate.level, 0) > _LOAD_LEVEL_RANK.get(current.level, 0):
        return candidate
    return current


def load_offering_sort_key(offering: Any) -> tuple:
    """
    Stable global order for Pref-1 load ranking across a term.

    Mirrors board display: regular batches (entry year → program → label) →
    repeats → MS (CS) → MS (DS); within a section: sort_order → course code → id.
    """
    group = getattr(offering, "offering_group", None) or OfferingGroup.regular
    group_rank = _OFFERING_GROUP_LOAD_ORDER.get(group, 9)
    batch = getattr(offering, "batch", None)
    entry_year = getattr(batch, "entry_year", None) if batch is not None else None
    program = getattr(batch, "program", None) if batch is not None else None
    program_code = getattr(program, "code", None) if program is not None else None
    batch_label = getattr(batch, "label", None) if batch is not None else None
    course = getattr(offering, "course", None)
    course_code = getattr(course, "code", None) if course is not None else None
    return (
        group_rank,
        entry_year if entry_year is not None else 9999,
        *catalog_code_sort_key(program_code),
        batch_label or "",
        int(getattr(offering, "sort_order", 0) or 0),
        course_code or "",
        int(offering.id),
    )


@dataclass
class AssigneeLoadState:
    """Full Pref load for one faculty assignee (same ordinals as board badges)."""

    assignee_id: int
    faculty_id: int | None
    rank_code: str | None
    max_courses: int | None
    department_code: str | None
    label: str
    # Offering ids in board load order that count toward this assignee's load.
    offering_ids: list[int] = field(default_factory=list)

    @property
    def count(self) -> int:
        return len(self.offering_ids)

    @property
    def under_slots(self) -> int:
        if self.max_courses is None:
            return 0
        return max(0, int(self.max_courses) - self.count)

    @property
    def visiting_offering_ids(self) -> list[int]:
        if self.max_courses is None or self.count <= self.max_courses:
            return []
        return list(self.offering_ids[int(self.max_courses) :])


def compute_load_by_offering(offerings: list[Any]) -> dict[int, PreferenceLoadStatus]:
    """
    Teaching-load badges for offerings in a term (non-ok only).

    Pref-1 assignments (Pref 1–2 for HOD/Director) count globally across all
    departments, batches, MS, and repeats. Walk offerings in stable board
    order; only slots with ordinal > max_courses are visiting/error. The first
    max_courses slots stay unmarked even when the faculty is over cap overall.
    """
    ordinals: dict[int, int] = {}
    load_by_offering: dict[int, PreferenceLoadStatus] = {}

    for offering in sorted(offerings, key=load_offering_sort_key):
        status: PreferenceLoadStatus | None = None
        for rank in (1, 2):
            assignment = assignment_at(offering, rank)
            if assignment is None:
                continue
            rank_code = assignee_rank_code(assignment.assignee)
            if not counts_toward_load(rank_code, rank):
                continue
            assignee_id = assignment.assignee_id
            ordinal = ordinals.get(assignee_id, 0) + 1
            ordinals[assignee_id] = ordinal
            candidate = load_status_for(
                rank_code,
                ordinal,
                assignee_max_courses(assignment.assignee),
                assignee_id=assignee_id,
            )
            status = worse_load_status(status, candidate)
        if status is not None and status.level != "ok":
            load_by_offering[offering.id] = status
    return load_by_offering


def compute_assignee_load_states(
    offerings: list[Any],
    *,
    extra_assignees: list[Any] | None = None,
) -> dict[int, AssigneeLoadState]:
    """
    Build per-assignee Pref load using the same walk as ``compute_load_by_offering``.

    ``extra_assignees`` adds zero-load faculty (fill targets with no Pref-1 yet).
    Department / placeholder assignees are omitted (no personal max_courses).
    """
    states: dict[int, AssigneeLoadState] = {}

    def _ensure(assignee: Any) -> AssigneeLoadState | None:
        if assignee is None:
            return None
        max_c = assignee_max_courses(assignee)
        if max_c is None:
            return None
        aid = int(assignee.id)
        if aid in states:
            return states[aid]
        faculty = getattr(assignee, "faculty", None)
        dept = getattr(faculty, "department", None) if faculty is not None else None
        dept_code = getattr(dept, "code", None) if dept is not None else None
        label = (
            getattr(faculty, "display_name", None)
            or getattr(faculty, "full_name", None)
            or f"Assignee {aid}"
        )
        state = AssigneeLoadState(
            assignee_id=aid,
            faculty_id=assignee_faculty_id(assignee),
            rank_code=assignee_rank_code(assignee),
            max_courses=max_c,
            department_code=str(dept_code) if dept_code else None,
            label=str(label),
        )
        states[aid] = state
        return state

    for offering in sorted(offerings, key=load_offering_sort_key):
        for rank in (1, 2):
            assignment = assignment_at(offering, rank)
            if assignment is None:
                continue
            rank_code = assignee_rank_code(assignment.assignee)
            if not counts_toward_load(rank_code, rank):
                continue
            state = _ensure(assignment.assignee)
            if state is None:
                continue
            state.offering_ids.append(int(offering.id))

    for assignee in extra_assignees or []:
        _ensure(assignee)

    return states
