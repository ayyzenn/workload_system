"""Resolve workload rule values by scope (no hardcoded policy defaults)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Literal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.exceptions import NotFoundError
from app.models.workload_rules import WorkloadRuleDefinition, WorkloadRuleValue
from app.services.rule_values import read_typed_value, serialize_value

RuleSource = Literal[
    "faculty_override",
    "term",
    "department",
    "rank",
    "program",
    "global",
    "definition_default",
]


@dataclass(frozen=True)
class ResolvedRule:
    code: str
    value: Any
    source: RuleSource
    definition_id: int
    value_type: str
    allow_faculty_override: bool
    category: str
    name: str
    unit: str | None


def get_definition_by_code(db: Session, code: str) -> WorkloadRuleDefinition:
    definition = db.scalars(
        select(WorkloadRuleDefinition).where(WorkloadRuleDefinition.code == code)
    ).first()
    if definition is None:
        raise NotFoundError(
            "Workload rule definition not found",
            details={"code": code},
        )
    return definition


def _find_scoped_value(
    db: Session,
    *,
    definition_id: int,
    scope_type: str,
    scope_id: int | None,
) -> WorkloadRuleValue | None:
    stmt = select(WorkloadRuleValue).where(
        WorkloadRuleValue.rule_definition_id == definition_id,
        WorkloadRuleValue.scope_type == scope_type,
    )
    if scope_id is None:
        stmt = stmt.where(WorkloadRuleValue.scope_id.is_(None))
    else:
        stmt = stmt.where(WorkloadRuleValue.scope_id == scope_id)
    return db.scalars(stmt).first()


def resolve_rule_value(
    db: Session,
    code: str,
    *,
    department_id: int | None = None,
    rank_id: int | None = None,
    term_id: int | None = None,
    program_id: int | None = None,
) -> ResolvedRule:
    """Resolve a single rule: term → department → rank → program → global → default."""
    definition = get_definition_by_code(db, code)
    if not definition.is_active:
        raise NotFoundError(
            "Workload rule definition is inactive",
            details={"code": code},
        )

    for scope_type, scope_id, source in (
        ("term", term_id, "term"),
        ("department", department_id, "department"),
        ("rank", rank_id, "rank"),
        ("program", program_id, "program"),
    ):
        if scope_id is None:
            continue
        row = _find_scoped_value(
            db,
            definition_id=definition.id,
            scope_type=scope_type,
            scope_id=scope_id,
        )
        if row is not None:
            return ResolvedRule(
                code=definition.code,
                value=serialize_value(read_typed_value(row)),
                source=source,  # type: ignore[arg-type]
                definition_id=definition.id,
                value_type=definition.value_type,
                allow_faculty_override=definition.allow_faculty_override,
                category=definition.category,
                name=definition.name,
                unit=definition.unit,
            )

    global_row = _find_scoped_value(
        db,
        definition_id=definition.id,
        scope_type="global",
        scope_id=None,
    )
    if global_row is not None:
        return ResolvedRule(
            code=definition.code,
            value=serialize_value(read_typed_value(global_row)),
            source="global",
            definition_id=definition.id,
            value_type=definition.value_type,
            allow_faculty_override=definition.allow_faculty_override,
            category=definition.category,
            name=definition.name,
            unit=definition.unit,
        )

    return ResolvedRule(
        code=definition.code,
        value=serialize_value(definition.default_value),
        source="definition_default",
        definition_id=definition.id,
        value_type=definition.value_type,
        allow_faculty_override=definition.allow_faculty_override,
        category=definition.category,
        name=definition.name,
        unit=definition.unit,
    )
