"""Teacher use-cases (Faculty aggregate)."""

from __future__ import annotations

from typing import Any

from app.core.exceptions import ConflictError, NotFoundError, ValidationAppError
from app.models.people import Faculty
from app.repositories.faculty import FacultyRepository
from app.schemas.teachers import (
    TeacherCreate,
    TeacherListResponse,
    TeacherRead,
    TeacherUpdate,
)
from app.services.faculty_sort import allocate_sort_order, relocate_faculty_in_order
from app.services.audit import record_audit
from app.services.teachers_excel import export_teachers_excel
from app.services.teaching_load import default_max_courses_for_rank


def _status_label(*, is_active: bool, on_leave: bool) -> str:
    if on_leave:
        return "On leave"
    if is_active:
        return "Active"
    return "Inactive"


def _department_label(department) -> str | None:
    if department is None:
        return None
    code = getattr(department, "code", None)
    name = getattr(department, "name", None)
    if code and name:
        return f"{code} — {name}"
    return code or name


def _faculty_field_snapshot(
    *,
    display_name: str,
    full_name: str,
    department_label: str | None,
    department_id: int,
    designation: str | None,
    rank_code: str | None,
    rank_id: int,
    max_courses: int,
    is_active: bool,
    on_leave: bool,
) -> dict[str, Any]:
    return {
        "display_name": display_name,
        "full_name": full_name,
        "department": department_label or str(department_id),
        "department_id": department_id,
        "designation": designation,
        "rank": designation or rank_code,
        "rank_code": rank_code,
        "rank_id": rank_id,
        "max_courses": max_courses,
        "status": _status_label(is_active=is_active, on_leave=on_leave),
        "is_active": is_active,
        "on_leave": on_leave,
    }


def _snapshot_from_faculty(faculty: Faculty) -> dict[str, Any]:
    return _faculty_field_snapshot(
        display_name=faculty.display_name,
        full_name=faculty.full_name,
        department_label=_department_label(faculty.department),
        department_id=faculty.department_id,
        designation=faculty.rank.name if faculty.rank else None,
        rank_code=faculty.rank.code if faculty.rank else None,
        rank_id=faculty.rank_id,
        max_courses=int(getattr(faculty, "max_courses", 3) or 3),
        is_active=bool(faculty.is_active),
        on_leave=bool(faculty.on_leave),
    )


_CHANGE_FIELDS: tuple[tuple[str, str], ...] = (
    ("status", "STATUS"),
    ("display_name", "DISPLAY NAME"),
    ("full_name", "FULL NAME"),
    ("designation", "DESIGNATION"),
    ("rank", "RANK"),
    ("department", "DEPARTMENT"),
    ("max_courses", "MAX COURSES"),
)


def _diff_faculty_fields(
    before: dict[str, Any],
    after: dict[str, Any],
) -> list[dict[str, Any]]:
    changes: list[dict[str, Any]] = []
    seen_labels: set[str] = set()
    for key, label in _CHANGE_FIELDS:
        old = before.get(key)
        new = after.get(key)
        if old == new:
            continue
        # Avoid duplicate DESIGNATION / RANK lines when both map to the same name.
        if key == "rank" and "DESIGNATION" in seen_labels and old == before.get("designation"):
            continue
        changes.append(
            {
                "field": key,
                "label": label,
                "old": old,
                "new": new,
            }
        )
        seen_labels.add(label)
    return changes


def _to_read(faculty: Faculty) -> TeacherRead:
    return TeacherRead(
        id=faculty.id,
        department_id=faculty.department_id,
        rank_id=faculty.rank_id,
        full_name=faculty.full_name,
        display_name=faculty.display_name,
        sort_order=faculty.sort_order,
        max_courses=int(getattr(faculty, "max_courses", 3) or 3),
        is_active=faculty.is_active,
        on_leave=faculty.on_leave,
        department_code=faculty.department.code if faculty.department else None,
        department_name=faculty.department.name if faculty.department else None,
        rank_code=faculty.rank.code if faculty.rank else None,
        rank_name=faculty.rank.name if faculty.rank else None,
        assignee_id=faculty.assignee.id if faculty.assignee else None,
        created_at=faculty.created_at,
        updated_at=faculty.updated_at,
    )


class TeacherService:
    def __init__(self, repo: FacultyRepository) -> None:
        self.repo = repo

    def _ensure_refs(self, *, department_id: int, rank_id: int) -> None:
        if self.repo.get_department(department_id) is None:
            raise ValidationAppError(
                "Department not found",
                details={"department_id": department_id},
            )
        if self.repo.get_rank(rank_id) is None:
            raise ValidationAppError(
                "Faculty rank not found",
                details={"rank_id": rank_id},
            )

    def _ensure_unique_name(
        self,
        *,
        department_id: int,
        full_name: str,
        exclude_id: int | None = None,
    ) -> None:
        existing = self.repo.find_duplicate_name(
            department_id=department_id,
            full_name=full_name,
            exclude_id=exclude_id,
        )
        if existing is not None:
            raise ConflictError(
                "A faculty member with this full_name already exists in the department",
                details={
                    "department_id": department_id,
                    "full_name": full_name,
                    "existing_id": existing.id,
                },
            )

    def list_teachers(
        self,
        *,
        skip: int,
        limit: int,
        department_id: int | None = None,
        is_active: bool | None = None,
        q: str | None = None,
    ) -> TeacherListResponse:
        items, total = self.repo.list(
            skip=skip,
            limit=limit,
            department_id=department_id,
            is_active=is_active,
            q=q,
        )
        return TeacherListResponse(
            items=[_to_read(item) for item in items],
            total=total,
            skip=skip,
            limit=limit,
        )

    def export_excel(
        self,
        *,
        department_id: int | None = None,
        is_active: bool | None = None,
        q: str | None = None,
    ) -> tuple[bytes, int]:
        result = self.list_teachers(
            skip=0,
            limit=10_000,
            department_id=department_id,
            is_active=is_active,
            q=q,
        )
        content = export_teachers_excel(list(result.items))
        return content, len(result.items)

    def get_teacher(self, teacher_id: int) -> TeacherRead:
        faculty = self.repo.get_by_id(teacher_id)
        if faculty is None:
            raise NotFoundError("Faculty not found", details={"id": teacher_id})
        return _to_read(faculty)

    def create_teacher(self, payload: TeacherCreate) -> TeacherRead:
        self._ensure_refs(
            department_id=payload.department_id,
            rank_id=payload.rank_id,
        )
        self._ensure_unique_name(
            department_id=payload.department_id,
            full_name=payload.full_name,
        )

        sort_order = allocate_sort_order(
            self.repo.db,
            department_id=payload.department_id,
            rank_id=payload.rank_id,
        )
        rank = self.repo.get_rank(payload.rank_id)
        max_courses = (
            payload.max_courses
            if payload.max_courses is not None
            else default_max_courses_for_rank(
                self.repo.db,
                rank_id=payload.rank_id if rank else None,
            )
        )
        faculty = Faculty(
            department_id=payload.department_id,
            rank_id=payload.rank_id,
            full_name=payload.full_name,
            display_name=payload.display_name,
            sort_order=sort_order,
            max_courses=max_courses,
            is_active=payload.is_active,
            on_leave=payload.on_leave,
        )
        self.repo.create(faculty)
        self.repo.create_assignee_for_faculty(faculty.id)
        record_audit(
            self.repo.db,
            action="teacher.created",
            message=f"Created faculty {payload.display_name}",
            entity_type="teacher",
            entity_id=faculty.id,
            details={
                "display_name": payload.display_name,
                "full_name": payload.full_name,
                "sort_order": sort_order,
                "max_courses": max_courses,
                "status": _status_label(
                    is_active=payload.is_active,
                    on_leave=payload.on_leave,
                ),
            },
        )
        self.repo.commit()
        refreshed = self.repo.refresh(faculty)
        return _to_read(refreshed)

    def update_teacher(self, teacher_id: int, payload: TeacherUpdate) -> TeacherRead:
        faculty = self.repo.get_by_id(teacher_id)
        if faculty is None:
            raise NotFoundError("Faculty not found", details={"id": teacher_id})

        self._ensure_refs(
            department_id=payload.department_id,
            rank_id=payload.rank_id,
        )
        self._ensure_unique_name(
            department_id=payload.department_id,
            full_name=payload.full_name,
            exclude_id=teacher_id,
        )

        before = _snapshot_from_faculty(faculty)
        new_department = self.repo.get_department(payload.department_id)
        new_rank = self.repo.get_rank(payload.rank_id)
        after = _faculty_field_snapshot(
            display_name=payload.display_name,
            full_name=payload.full_name,
            department_label=_department_label(new_department),
            department_id=payload.department_id,
            designation=new_rank.name if new_rank else None,
            rank_code=new_rank.code if new_rank else None,
            rank_id=payload.rank_id,
            max_courses=payload.max_courses,
            is_active=payload.is_active,
            on_leave=payload.on_leave,
        )
        changes = _diff_faculty_fields(before, after)

        rank_or_dept_changed = (
            faculty.department_id != payload.department_id
            or faculty.rank_id != payload.rank_id
        )
        if rank_or_dept_changed:
            relocate_faculty_in_order(
                self.repo.db,
                faculty,
                new_department_id=payload.department_id,
                new_rank_id=payload.rank_id,
            )
        else:
            faculty.department_id = payload.department_id
            faculty.rank_id = payload.rank_id

        faculty.full_name = payload.full_name
        faculty.display_name = payload.display_name
        faculty.max_courses = payload.max_courses
        faculty.is_active = payload.is_active
        faculty.on_leave = payload.on_leave

        details: dict[str, Any] = {"changes": changes}
        if changes:
            # Flat old→new lines for simple clients / search readability.
            details["diff"] = {
                item["label"]: f"{item['old']} → {item['new']}" for item in changes
            }

        record_audit(
            self.repo.db,
            action="teacher.updated",
            message=(
                f"Updated faculty {payload.display_name}"
                if changes
                else f"Saved faculty {payload.display_name} (no field changes)"
            ),
            entity_type="teacher",
            entity_id=teacher_id,
            details=details,
        )
        self.repo.commit()
        refreshed = self.repo.refresh(faculty)
        return _to_read(refreshed)

    def delete_teacher(self, teacher_id: int) -> None:
        faculty = self.repo.get_by_id(teacher_id)
        if faculty is None:
            raise NotFoundError("Faculty not found", details={"id": teacher_id})

        assignment_count = self.repo.assignment_count_for_faculty(teacher_id)
        if assignment_count > 0:
            raise ConflictError(
                "Cannot delete faculty with active teaching assignments",
                details={"id": teacher_id, "assignment_count": assignment_count},
            )

        name = faculty.display_name
        self.repo.delete(faculty)
        record_audit(
            self.repo.db,
            action="teacher.deleted",
            message=f"Deleted faculty {name}",
            entity_type="teacher",
            entity_id=teacher_id,
            details={"display_name": name},
        )
        self.repo.commit()
