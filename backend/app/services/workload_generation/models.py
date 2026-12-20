"""In-memory workload structures matching Excel Overall / Final sheets."""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal


@dataclass
class WorkloadCourseSlot:
    course_no: int
    course_code: str | None = None
    course_title: str | None = None
    section_code: str | None = None
    course_type: str | None = None
    credit_hours: Decimal | None = None
    students: int | None = None
    offering_id: int | None = None
    is_visiting: bool = False
    load_level: str | None = None  # ok | visiting | error (None for empty slots)
    load_message: str | None = None


@dataclass
class WorkloadPersonBlock:
    """One faculty / assignee block (Excel Final faculty group + Overall row)."""

    serial_no: int
    assignee_id: int
    faculty_id: int | None
    name: str
    designation: str
    pref1_count: int
    pref2_count: int = 0
    total_credit_hours: Decimal = Decimal("0")
    department_code: str | None = None
    max_courses: int | None = None
    slots: list[WorkloadCourseSlot] = field(default_factory=list)


@dataclass
class WorkloadUnassignedOffering:
    """Term offering still missing Preference 1."""

    offering_id: int
    course_code: str | None = None
    course_title: str | None = None
    section_code: str | None = None
    course_type: str | None = None
    credit_hours: Decimal | None = None
    students: int | None = None
    offering_group: str | None = None
    batch_label: str | None = None


@dataclass
class GeneratedWorkload:
    term_id: int
    term_name: str
    max_slots: int
    people: list[WorkloadPersonBlock] = field(default_factory=list)
    unassigned_offering_count: int = 0
    unassigned_offerings: list[WorkloadUnassignedOffering] = field(default_factory=list)
