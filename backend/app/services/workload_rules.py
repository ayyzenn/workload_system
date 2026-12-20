"""Workload Rules Engine CRUD use-cases."""

from __future__ import annotations

from typing import Any

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, joinedload

from app.core.exceptions import ConflictError, NotFoundError, ValidationAppError
from app.models.workload_rules import WorkloadRuleDefinition, WorkloadRuleValue
from app.schemas.workload_rules import (
    WorkloadRuleDefinitionCreate,
    WorkloadRuleDefinitionListResponse,
    WorkloadRuleDefinitionRead,
    WorkloadRuleDefinitionUpdate,
    WorkloadRuleValueCreate,
    WorkloadRuleValueListResponse,
    WorkloadRuleValueRead,
    WorkloadRuleValueUpdate,
)
from app.services.audit import record_audit
from app.services.rule_values import (
    SCOPE_TYPES,
    apply_typed_columns,
    coerce_and_validate_value,
    read_typed_value,
    serialize_value,
    typed_columns_for_value,
)


def _definition_read(row: WorkloadRuleDefinition) -> WorkloadRuleDefinitionRead:
    return WorkloadRuleDefinitionRead.model_validate(row)


def _value_read(row: WorkloadRuleValue) -> WorkloadRuleValueRead:
    return WorkloadRuleValueRead(
        id=row.id,
        rule_definition_id=row.rule_definition_id,
        rule_code=row.definition.code,
        scope_type=row.scope_type,
        scope_id=row.scope_id,
        value=serialize_value(read_typed_value(row)),
        value_type=row.definition.value_type,
        created_at=row.created_at,
        updated_at=row.updated_at,
    )


class WorkloadRuleService:
    def __init__(self, db: Session) -> None:
        self.db = db

    def _get_definition(self, definition_id: int) -> WorkloadRuleDefinition:
        row = self.db.get(WorkloadRuleDefinition, definition_id)
        if row is None:
            raise NotFoundError(
                "Workload rule definition not found",
                details={"id": definition_id},
            )
        return row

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

    def _get_value(self, value_id: int) -> WorkloadRuleValue:
        row = self.db.scalars(
            select(WorkloadRuleValue)
            .where(WorkloadRuleValue.id == value_id)
            .options(joinedload(WorkloadRuleValue.definition))
        ).first()
        if row is None:
            raise NotFoundError(
                "Workload rule value not found",
                details={"id": value_id},
            )
        return row

    def _ensure_unique_code(self, code: str, *, exclude_id: int | None = None) -> None:
        stmt = select(WorkloadRuleDefinition).where(
            func.lower(WorkloadRuleDefinition.code) == code.casefold()
        )
        if exclude_id is not None:
            stmt = stmt.where(WorkloadRuleDefinition.id != exclude_id)
        if self.db.scalars(stmt).first():
            raise ConflictError(
                "Rule code already exists",
                details={"code": code},
            )

    def _validate_scope_allowed(
        self,
        definition: WorkloadRuleDefinition,
        scope_type: str,
    ) -> None:
        allowed = definition.allowed_scopes or []
        if scope_type not in allowed:
            raise ValidationAppError(
                "Scope is not allowed for this rule",
                details={"scope_type": scope_type, "allowed_scopes": allowed},
            )
        if scope_type not in SCOPE_TYPES:
            raise ValidationAppError(
                "Invalid scope_type",
                details={"scope_type": scope_type},
            )

    def _prepare_typed_value(
        self,
        definition: WorkloadRuleDefinition,
        value: Any,
    ) -> dict[str, Any]:
        coerced = coerce_and_validate_value(
            value_type=definition.value_type,
            value=value,
            validation=definition.validation or {},
        )
        return typed_columns_for_value(
            value_type=definition.value_type,
            value=coerced,
        )

    def list_definitions(
        self,
        *,
        skip: int,
        limit: int,
        q: str | None = None,
        category: str | None = None,
        is_active: bool | None = None,
    ) -> WorkloadRuleDefinitionListResponse:
        stmt = select(WorkloadRuleDefinition)
        count_stmt = select(func.count()).select_from(WorkloadRuleDefinition)
        if q:
            pattern = f"%{q.strip()}%"
            filt = or_(
                WorkloadRuleDefinition.code.ilike(pattern),
                WorkloadRuleDefinition.name.ilike(pattern),
            )
            stmt = stmt.where(filt)
            count_stmt = count_stmt.where(filt)
        if category:
            stmt = stmt.where(WorkloadRuleDefinition.category == category)
            count_stmt = count_stmt.where(WorkloadRuleDefinition.category == category)
        if is_active is not None:
            stmt = stmt.where(WorkloadRuleDefinition.is_active.is_(is_active))
            count_stmt = count_stmt.where(WorkloadRuleDefinition.is_active.is_(is_active))
        total = int(self.db.scalar(count_stmt) or 0)
        items = list(
            self.db.scalars(
                stmt.order_by(
                    WorkloadRuleDefinition.sort_order,
                    WorkloadRuleDefinition.code,
                )
                .offset(skip)
                .limit(limit)
            ).all()
        )
        return WorkloadRuleDefinitionListResponse(
            items=[_definition_read(item) for item in items],
            total=total,
            skip=skip,
            limit=limit,
        )

    def get_definition(self, definition_id: int) -> WorkloadRuleDefinitionRead:
        return _definition_read(self._get_definition(definition_id))

    def create_definition(
        self,
        payload: WorkloadRuleDefinitionCreate,
    ) -> WorkloadRuleDefinitionRead:
        self._ensure_unique_code(payload.code)
        default_value = serialize_value(
            coerce_and_validate_value(
                value_type=payload.value_type,
                value=payload.default_value,
                validation=payload.validation,
            )
        )
        row = WorkloadRuleDefinition(
            code=payload.code,
            name=payload.name,
            description=payload.description,
            category=payload.category,
            value_type=payload.value_type,
            unit=payload.unit,
            default_value=default_value,
            validation=payload.validation,
            allowed_scopes=payload.allowed_scopes,
            allow_faculty_override=payload.allow_faculty_override,
            is_system=payload.is_system,
            is_active=payload.is_active,
            sort_order=payload.sort_order,
        )
        self.db.add(row)
        self.db.flush()
        record_audit(
            self.db,
            action="workload_rule.definition.created",
            message=f"Created workload rule {payload.code}",
            entity_type="workload_rule_definition",
            entity_id=row.id,
            details={"code": payload.code, "category": payload.category},
        )
        self.db.commit()
        return _definition_read(self._get_definition(row.id))

    def update_definition(
        self,
        definition_id: int,
        payload: WorkloadRuleDefinitionUpdate,
    ) -> WorkloadRuleDefinitionRead:
        row = self._get_definition(definition_id)
        self._ensure_unique_code(payload.code, exclude_id=definition_id)
        if row.is_system and payload.code != row.code:
            raise ValidationAppError("System rule codes cannot be renamed")
        if row.is_system and payload.value_type != row.value_type:
            raise ValidationAppError("System rule value_type cannot be changed")
        default_value = serialize_value(
            coerce_and_validate_value(
                value_type=payload.value_type,
                value=payload.default_value,
                validation=payload.validation,
            )
        )
        row.code = payload.code
        row.name = payload.name
        row.description = payload.description
        row.category = payload.category
        row.value_type = payload.value_type
        row.unit = payload.unit
        row.default_value = default_value
        row.validation = payload.validation
        row.allowed_scopes = payload.allowed_scopes
        row.allow_faculty_override = payload.allow_faculty_override
        row.is_active = payload.is_active
        row.sort_order = payload.sort_order
        record_audit(
            self.db,
            action="workload_rule.definition.updated",
            message=f"Updated workload rule {row.code}",
            entity_type="workload_rule_definition",
            entity_id=row.id,
            details={"code": row.code},
        )
        self.db.commit()
        return _definition_read(self._get_definition(definition_id))

    def delete_definition(self, definition_id: int) -> None:
        row = self._get_definition(definition_id)
        if row.is_system:
            raise ValidationAppError(
                "System rules cannot be deleted",
                details={"code": row.code},
            )
        code = row.code
        self.db.delete(row)
        record_audit(
            self.db,
            action="workload_rule.definition.deleted",
            message=f"Deleted workload rule {code}",
            entity_type="workload_rule_definition",
            entity_id=definition_id,
            details={"code": code},
        )
        self.db.commit()

    def list_values(
        self,
        *,
        skip: int,
        limit: int,
        rule_code: str | None = None,
        scope_type: str | None = None,
    ) -> WorkloadRuleValueListResponse:
        stmt = select(WorkloadRuleValue).options(
            joinedload(WorkloadRuleValue.definition)
        )
        count_stmt = select(func.count()).select_from(WorkloadRuleValue)
        if rule_code:
            definition = self._get_definition_by_code(rule_code)
            stmt = stmt.where(WorkloadRuleValue.rule_definition_id == definition.id)
            count_stmt = count_stmt.where(
                WorkloadRuleValue.rule_definition_id == definition.id
            )
        if scope_type:
            stmt = stmt.where(WorkloadRuleValue.scope_type == scope_type)
            count_stmt = count_stmt.where(WorkloadRuleValue.scope_type == scope_type)
        total = int(self.db.scalar(count_stmt) or 0)
        items = list(
            self.db.scalars(
                stmt.order_by(
                    WorkloadRuleValue.rule_definition_id,
                    WorkloadRuleValue.scope_type,
                    WorkloadRuleValue.id,
                )
                .offset(skip)
                .limit(limit)
            )
            .unique()
            .all()
        )
        return WorkloadRuleValueListResponse(
            items=[_value_read(item) for item in items],
            total=total,
            skip=skip,
            limit=limit,
        )

    def get_value(self, value_id: int) -> WorkloadRuleValueRead:
        return _value_read(self._get_value(value_id))

    def create_value(self, payload: WorkloadRuleValueCreate) -> WorkloadRuleValueRead:
        if payload.rule_definition_id is not None:
            definition = self._get_definition(payload.rule_definition_id)
        else:
            assert payload.rule_code is not None
            definition = self._get_definition_by_code(payload.rule_code)
        self._validate_scope_allowed(definition, payload.scope_type)
        typed = self._prepare_typed_value(definition, payload.value)
        existing = self.db.scalars(
            select(WorkloadRuleValue).where(
                WorkloadRuleValue.rule_definition_id == definition.id,
                WorkloadRuleValue.scope_type == payload.scope_type,
                WorkloadRuleValue.scope_id.is_(None)
                if payload.scope_id is None
                else WorkloadRuleValue.scope_id == payload.scope_id,
            )
        ).first()
        if existing:
            raise ConflictError(
                "Rule value already exists for this scope",
                details={
                    "rule_code": definition.code,
                    "scope_type": payload.scope_type,
                    "scope_id": payload.scope_id,
                },
            )
        row = WorkloadRuleValue(
            rule_definition_id=definition.id,
            scope_type=payload.scope_type,
            scope_id=payload.scope_id,
            **typed,
        )
        self.db.add(row)
        self.db.flush()
        record_audit(
            self.db,
            action="workload_rule.value.created",
            message=f"Created value for rule {definition.code}",
            entity_type="workload_rule_value",
            entity_id=row.id,
            details={
                "rule_code": definition.code,
                "scope_type": payload.scope_type,
                "scope_id": payload.scope_id,
                "value": serialize_value(payload.value),
            },
        )
        self.db.commit()
        return _value_read(self._get_value(row.id))

    def update_value(
        self,
        value_id: int,
        payload: WorkloadRuleValueUpdate,
    ) -> WorkloadRuleValueRead:
        row = self._get_value(value_id)
        definition = row.definition
        self._validate_scope_allowed(definition, payload.scope_type)
        coerced = coerce_and_validate_value(
            value_type=definition.value_type,
            value=payload.value,
            validation=definition.validation or {},
        )
        conflict = self.db.scalars(
            select(WorkloadRuleValue).where(
                WorkloadRuleValue.rule_definition_id == definition.id,
                WorkloadRuleValue.scope_type == payload.scope_type,
                WorkloadRuleValue.scope_id.is_(None)
                if payload.scope_id is None
                else WorkloadRuleValue.scope_id == payload.scope_id,
                WorkloadRuleValue.id != value_id,
            )
        ).first()
        if conflict:
            raise ConflictError(
                "Rule value already exists for this scope",
                details={
                    "rule_code": definition.code,
                    "scope_type": payload.scope_type,
                    "scope_id": payload.scope_id,
                },
            )
        row.scope_type = payload.scope_type
        row.scope_id = payload.scope_id
        apply_typed_columns(
            row,
            value_type=definition.value_type,
            value=coerced,
        )
        record_audit(
            self.db,
            action="workload_rule.value.updated",
            message=f"Updated value for rule {definition.code}",
            entity_type="workload_rule_value",
            entity_id=row.id,
            details={
                "rule_code": definition.code,
                "scope_type": payload.scope_type,
                "scope_id": payload.scope_id,
                "value": serialize_value(coerced),
            },
        )
        self.db.commit()
        return _value_read(self._get_value(value_id))

    def delete_value(self, value_id: int) -> None:
        row = self._get_value(value_id)
        code = row.definition.code
        self.db.delete(row)
        record_audit(
            self.db,
            action="workload_rule.value.deleted",
            message=f"Deleted value for rule {code}",
            entity_type="workload_rule_value",
            entity_id=value_id,
            details={"rule_code": code},
        )
        self.db.commit()
