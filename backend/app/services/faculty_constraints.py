"""Faculty Constraints Engine — effective resolution + override CRUD."""

from __future__ import annotations

from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from app.core.exceptions import NotFoundError, ValidationAppError
from app.models.people import Faculty
from app.models.workload_rules import FacultyConstraintOverride, WorkloadRuleDefinition
from app.schemas.faculty_constraints import (
    EffectiveFacultyConstraint,
    EffectiveFacultyConstraintResponse,
    FacultyConstraintOverrideBulkUpsert,
    FacultyConstraintOverrideListResponse,
    FacultyConstraintOverrideRead,
    FacultyConstraintOverrideUpsert,
)
from app.services.audit import record_audit
from app.services.rule_resolution import resolve_rule_value
from app.services.rule_values import (
    FACULTY_CONSTRAINT_CODES,
    apply_typed_columns,
    coerce_and_validate_value,
    read_typed_value,
    serialize_value,
    typed_columns_for_value,
)


def _override_read(row: FacultyConstraintOverride) -> FacultyConstraintOverrideRead:
    return FacultyConstraintOverrideRead(
        id=row.id,
        faculty_id=row.faculty_id,
        rule_definition_id=row.rule_definition_id,
        code=row.definition.code,
        name=row.definition.name,
        value_type=row.definition.value_type,
        value=serialize_value(read_typed_value(row)),
        created_at=row.created_at,
        updated_at=row.updated_at,
    )


class FacultyConstraintService:
    def __init__(self, db: Session) -> None:
        self.db = db

    def _get_faculty(self, faculty_id: int) -> Faculty:
        faculty = self.db.get(Faculty, faculty_id)
        if faculty is None:
            raise NotFoundError("Faculty not found", details={"id": faculty_id})
        return faculty

    def _get_definition_by_code(self, code: str) -> WorkloadRuleDefinition:
        row = self.db.scalars(
            select(WorkloadRuleDefinition).where(WorkloadRuleDefinition.code == code)
        ).first()
        if row is None:
            raise NotFoundError(
                "Workload rule definition not found",
                details={"code": code},
            )
        return row

    def _get_override(
        self,
        faculty_id: int,
        code: str,
    ) -> FacultyConstraintOverride:
        definition = self._get_definition_by_code(code)
        row = self.db.scalars(
            select(FacultyConstraintOverride)
            .where(
                FacultyConstraintOverride.faculty_id == faculty_id,
                FacultyConstraintOverride.rule_definition_id == definition.id,
            )
            .options(joinedload(FacultyConstraintOverride.definition))
        ).first()
        if row is None:
            raise NotFoundError(
                "Faculty constraint override not found",
                details={"faculty_id": faculty_id, "code": code},
            )
        return row

    def _sync_legacy_faculty_columns(
        self,
        faculty: Faculty,
        *,
        code: str,
        value: Any,
    ) -> None:
        if code == "max_courses":
            faculty.max_courses = int(value)
        elif code == "faculty_active":
            faculty.is_active = bool(value)
        elif code == "teaching_status":
            status = str(value)
            if status == "inactive":
                faculty.is_active = False
                faculty.on_leave = False
            elif status == "on_leave":
                faculty.is_active = False
                faculty.on_leave = True
            else:
                # active / visiting → treat as active roster presence
                faculty.is_active = True
                faculty.on_leave = False

    def validate_override(
        self,
        definition: WorkloadRuleDefinition,
        value: Any,
    ) -> Any:
        """Validate override eligibility + typed value against definition metadata."""
        if definition.code not in FACULTY_CONSTRAINT_CODES:
            raise ValidationAppError(
                "Code is not a faculty constraint rule",
                details={"code": definition.code},
            )
        if not definition.is_active:
            raise ValidationAppError(
                "Cannot override an inactive rule",
                details={"code": definition.code},
            )
        if not definition.allow_faculty_override:
            raise ValidationAppError(
                "Faculty overrides are not allowed for this rule",
                details={"code": definition.code},
            )
        return coerce_and_validate_value(
            value_type=definition.value_type,
            value=value,
            validation=definition.validation or {},
        )

    def _upsert_one(
        self,
        faculty: Faculty,
        payload: FacultyConstraintOverrideUpsert,
        *,
        commit: bool,
    ) -> FacultyConstraintOverride:
        definition = self._get_definition_by_code(payload.code)
        coerced = self.validate_override(definition, payload.value)
        typed = typed_columns_for_value(
            value_type=definition.value_type,
            value=coerced,
        )
        row = self.db.scalars(
            select(FacultyConstraintOverride).where(
                FacultyConstraintOverride.faculty_id == faculty.id,
                FacultyConstraintOverride.rule_definition_id == definition.id,
            )
        ).first()
        created = row is None
        if row is None:
            row = FacultyConstraintOverride(
                faculty_id=faculty.id,
                rule_definition_id=definition.id,
                **typed,
            )
            self.db.add(row)
        else:
            apply_typed_columns(
                row,
                value_type=definition.value_type,
                value=coerced,
            )
        self._sync_legacy_faculty_columns(faculty, code=definition.code, value=coerced)
        self.db.flush()
        record_audit(
            self.db,
            action=(
                "faculty_constraint.override.created"
                if created
                else "faculty_constraint.override.updated"
            ),
            message=(
                f"{'Created' if created else 'Updated'} constraint override "
                f"{definition.code} for faculty #{faculty.id}"
            ),
            entity_type="faculty_constraint_override",
            entity_id=row.id,
            details={
                "faculty_id": faculty.id,
                "code": definition.code,
                "value": serialize_value(coerced),
            },
        )
        if commit:
            self.db.commit()
            return self._get_override(faculty.id, definition.code)
        return row

    def list_overrides(
        self,
        faculty_id: int,
        *,
        skip: int = 0,
        limit: int = 100,
    ) -> FacultyConstraintOverrideListResponse:
        self._get_faculty(faculty_id)
        stmt = (
            select(FacultyConstraintOverride)
            .where(FacultyConstraintOverride.faculty_id == faculty_id)
            .options(joinedload(FacultyConstraintOverride.definition))
        )
        count_stmt = (
            select(func.count())
            .select_from(FacultyConstraintOverride)
            .where(FacultyConstraintOverride.faculty_id == faculty_id)
        )
        total = int(self.db.scalar(count_stmt) or 0)
        items = list(
            self.db.scalars(
                stmt.order_by(FacultyConstraintOverride.id).offset(skip).limit(limit)
            )
            .unique()
            .all()
        )
        return FacultyConstraintOverrideListResponse(
            items=[_override_read(item) for item in items],
            total=total,
            skip=skip,
            limit=limit,
        )

    def upsert_override(
        self,
        faculty_id: int,
        payload: FacultyConstraintOverrideUpsert,
    ) -> FacultyConstraintOverrideRead:
        faculty = self._get_faculty(faculty_id)
        row = self._upsert_one(faculty, payload, commit=True)
        return _override_read(row)

    def upsert_overrides_bulk(
        self,
        faculty_id: int,
        payload: FacultyConstraintOverrideBulkUpsert,
    ) -> list[FacultyConstraintOverrideRead]:
        faculty = self._get_faculty(faculty_id)
        rows: list[FacultyConstraintOverride] = []
        for item in payload.items:
            rows.append(self._upsert_one(faculty, item, commit=False))
        self.db.commit()
        return [
            _override_read(self._get_override(faculty_id, item.code))
            for item in payload.items
        ]

    def delete_override(self, faculty_id: int, code: str) -> None:
        faculty = self._get_faculty(faculty_id)
        row = self._get_override(faculty_id, code)
        self.db.delete(row)
        record_audit(
            self.db,
            action="faculty_constraint.override.deleted",
            message=f"Cleared constraint override {code} for faculty #{faculty_id}",
            entity_type="faculty_constraint_override",
            entity_id=row.id,
            details={"faculty_id": faculty_id, "code": code},
        )
        # Re-sync legacy columns from effective policy after clearing override.
        self.db.flush()
        if code in {"max_courses", "faculty_active", "teaching_status"}:
            resolved = resolve_rule_value(
                self.db,
                code,
                department_id=faculty.department_id,
                rank_id=faculty.rank_id,
            )
            self._sync_legacy_faculty_columns(
                faculty,
                code=code,
                value=resolved.value,
            )
        self.db.commit()

    def get_effective(
        self,
        faculty_id: int,
        *,
        term_id: int | None = None,
    ) -> EffectiveFacultyConstraintResponse:
        faculty = self._get_faculty(faculty_id)
        definitions = list(
            self.db.scalars(
                select(WorkloadRuleDefinition)
                .where(
                    WorkloadRuleDefinition.is_active.is_(True),
                    WorkloadRuleDefinition.code.in_(sorted(FACULTY_CONSTRAINT_CODES)),
                )
                .order_by(
                    WorkloadRuleDefinition.sort_order,
                    WorkloadRuleDefinition.code,
                )
            ).all()
        )
        overrides = {
            row.rule_definition_id: row
            for row in self.db.scalars(
                select(FacultyConstraintOverride).where(
                    FacultyConstraintOverride.faculty_id == faculty_id
                )
            ).all()
        }

        items: list[EffectiveFacultyConstraint] = []
        for definition in definitions:
            override = overrides.get(definition.id)
            if override is not None:
                items.append(
                    EffectiveFacultyConstraint(
                        code=definition.code,
                        name=definition.name,
                        category=definition.category,
                        value_type=definition.value_type,
                        unit=definition.unit,
                        value=serialize_value(read_typed_value(override)),
                        source="faculty_override",
                        allow_faculty_override=definition.allow_faculty_override,
                        is_overridden=True,
                    )
                )
                continue

            resolved = resolve_rule_value(
                self.db,
                definition.code,
                department_id=faculty.department_id,
                rank_id=faculty.rank_id,
                term_id=term_id,
            )
            items.append(
                EffectiveFacultyConstraint(
                    code=resolved.code,
                    name=resolved.name,
                    category=resolved.category,
                    value_type=resolved.value_type,
                    unit=resolved.unit,
                    value=resolved.value,
                    source=resolved.source,
                    allow_faculty_override=resolved.allow_faculty_override,
                    is_overridden=False,
                )
            )

        return EffectiveFacultyConstraintResponse(
            faculty_id=faculty_id,
            term_id=term_id,
            items=items,
        )
