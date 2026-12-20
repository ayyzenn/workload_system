"""Course type tag CRUD — Preferences note dropdown vocabulary."""

from __future__ import annotations

from sqlalchemy import delete, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.exceptions import ConflictError, NotFoundError
from app.models.catalog import CourseTypeAssignment, CourseTypeTag
from app.models.enums import CourseTypeCategory
from app.schemas.course_type_tags import (
    CourseTypeTagCreate,
    CourseTypeTagListResponse,
    CourseTypeTagRead,
    CourseTypeTagUpdate,
)
from app.services.audit import record_audit
from app.services.excel_import.normalize import categorize_course_type, re_code


def _to_read(tag: CourseTypeTag) -> CourseTypeTagRead:
    category = tag.category.value if hasattr(tag.category, "value") else str(tag.category)
    return CourseTypeTagRead(
        id=tag.id,
        code=tag.code,
        label=tag.label,
        category=category,
        program_id=tag.program_id,
    )


def _category_for_label(label: str) -> CourseTypeCategory:
    raw = categorize_course_type(label)
    try:
        return CourseTypeCategory(raw)
    except ValueError:
        return CourseTypeCategory.other


class CourseTypeTagService:
    def __init__(self, db: Session) -> None:
        self.db = db

    def _get(self, tag_id: int) -> CourseTypeTag:
        tag = self.db.get(CourseTypeTag, tag_id)
        if tag is None:
            raise NotFoundError("Course type tag not found", details={"id": tag_id})
        return tag

    def _ensure_unique_label(self, label: str, *, exclude_id: int | None = None) -> None:
        stmt = select(CourseTypeTag).where(
            func.lower(CourseTypeTag.label) == label.casefold()
        )
        if exclude_id is not None:
            stmt = stmt.where(CourseTypeTag.id != exclude_id)
        if self.db.scalars(stmt).first():
            raise ConflictError(
                "Note label already exists",
                details={"label": label},
            )

    def _unique_code(self, label: str, *, exclude_id: int | None = None) -> str:
        base = re_code(label)
        candidate = base
        suffix = 2
        while True:
            stmt = select(CourseTypeTag).where(CourseTypeTag.code == candidate)
            if exclude_id is not None:
                stmt = stmt.where(CourseTypeTag.id != exclude_id)
            if self.db.scalars(stmt).first() is None:
                return candidate
            # Keep within VARCHAR(64).
            tail = f"_{suffix}"
            candidate = f"{base[: 64 - len(tail)]}{tail}"
            suffix += 1

    def list_tags(self) -> CourseTypeTagListResponse:
        items = list(
            self.db.scalars(
                select(CourseTypeTag).order_by(func.lower(CourseTypeTag.label), CourseTypeTag.id)
            ).all()
        )
        return CourseTypeTagListResponse(items=[_to_read(item) for item in items])

    def create_tag(self, payload: CourseTypeTagCreate) -> CourseTypeTagRead:
        self._ensure_unique_label(payload.label)
        tag = CourseTypeTag(
            code=self._unique_code(payload.label),
            label=payload.label,
            category=_category_for_label(payload.label),
        )
        self.db.add(tag)
        self.db.flush()
        record_audit(
            self.db,
            action="course_type_tag.created",
            message=f"Created note tag {payload.label}",
            entity_type="course_type_tag",
            entity_id=tag.id,
            details={"label": payload.label, "code": tag.code},
        )
        self.db.commit()
        return _to_read(self._get(tag.id))

    def update_tag(self, tag_id: int, payload: CourseTypeTagUpdate) -> CourseTypeTagRead:
        tag = self._get(tag_id)
        self._ensure_unique_label(payload.label, exclude_id=tag_id)
        tag.label = payload.label
        tag.code = self._unique_code(payload.label, exclude_id=tag_id)
        tag.category = _category_for_label(payload.label)
        record_audit(
            self.db,
            action="course_type_tag.updated",
            message=f"Updated note tag {payload.label}",
            entity_type="course_type_tag",
            entity_id=tag.id,
            details={"label": payload.label, "code": tag.code},
        )
        self.db.commit()
        return _to_read(self._get(tag_id))

    def delete_tag(self, tag_id: int) -> None:
        tag = self._get(tag_id)
        label = tag.label
        # Drop course_type_assignments first (RESTRICT). Offering.notes text is unrelated.
        self.db.execute(
            delete(CourseTypeAssignment).where(
                CourseTypeAssignment.course_type_tag_id == tag_id
            )
        )
        try:
            self.db.delete(tag)
            record_audit(
                self.db,
                action="course_type_tag.deleted",
                message=f"Deleted note tag {label}",
                entity_type="course_type_tag",
                entity_id=tag_id,
                details={"label": label},
            )
            self.db.commit()
        except IntegrityError as exc:
            self.db.rollback()
            raise ConflictError(
                "Note tag is in use and cannot be deleted",
                details={"id": tag_id},
            ) from exc
