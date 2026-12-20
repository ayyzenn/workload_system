"""Workload Rules Engine + Faculty Constraints ORM models (FWMS v2.2)."""

from __future__ import annotations

from decimal import Decimal
from typing import Any, Optional, TYPE_CHECKING

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    ForeignKey,
    Identity,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.models.mixins import TimestampMixin

if TYPE_CHECKING:
    from app.models.people import Faculty


_TYPED_VALUE_CHECK = """
(
    (CASE WHEN value_integer IS NOT NULL THEN 1 ELSE 0 END)
    + (CASE WHEN value_boolean IS NOT NULL THEN 1 ELSE 0 END)
    + (CASE WHEN value_decimal IS NOT NULL THEN 1 ELSE 0 END)
    + (CASE WHEN value_text IS NOT NULL THEN 1 ELSE 0 END)
    + (CASE WHEN value_json IS NOT NULL THEN 1 ELSE 0 END)
) = 1
"""


class WorkloadRuleDefinition(TimestampMixin, Base):
    """Catalog entry for an institutional / faculty constraint rule."""

    __tablename__ = "workload_rule_definitions"
    __table_args__ = (
        UniqueConstraint("code", name="uq_workload_rule_definitions_code"),
        CheckConstraint(
            "btrim(code) <> ''",
            name="ck_workload_rule_definitions_code_nonempty",
        ),
        CheckConstraint(
            "btrim(name) <> ''",
            name="ck_workload_rule_definitions_name_nonempty",
        ),
        CheckConstraint(
            "category IN ('capacity', 'priority', 'assignment', "
            "'eligibility', 'expertise', 'faculty')",
            name="ck_workload_rule_definitions_category",
        ),
        CheckConstraint(
            "value_type IN ('integer', 'boolean', 'decimal', 'text', 'json')",
            name="ck_workload_rule_definitions_value_type",
        ),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    code: Mapped[str] = mapped_column(String(64), nullable=False)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    category: Mapped[str] = mapped_column(String(32), nullable=False)
    value_type: Mapped[str] = mapped_column(String(16), nullable=False)
    unit: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    default_value: Mapped[Any] = mapped_column(
        JSONB,
        nullable=False,
        server_default=text("'null'::jsonb"),
    )
    validation: Mapped[dict[str, Any]] = mapped_column(
        JSONB,
        nullable=False,
        server_default=text("'{}'::jsonb"),
    )
    allowed_scopes: Mapped[list[Any]] = mapped_column(
        JSONB,
        nullable=False,
        server_default=text("'[\"global\"]'::jsonb"),
    )
    allow_faculty_override: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        server_default=text("false"),
    )
    is_system: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        server_default=text("false"),
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        server_default=text("true"),
    )
    sort_order: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        server_default=text("0"),
    )

    values: Mapped[list[WorkloadRuleValue]] = relationship(
        back_populates="definition",
        cascade="all, delete-orphan",
    )
    faculty_overrides: Mapped[list[FacultyConstraintOverride]] = relationship(
        back_populates="definition",
        cascade="all, delete-orphan",
    )


class WorkloadRuleValue(TimestampMixin, Base):
    """Scoped policy value for a rule definition."""

    __tablename__ = "workload_rule_values"
    __table_args__ = (
        CheckConstraint(
            "(scope_type = 'global' AND scope_id IS NULL) OR "
            "(scope_type IN ('department', 'rank', 'term', 'program') "
            "AND scope_id IS NOT NULL)",
            name="ck_workload_rule_values_scope",
        ),
        CheckConstraint(
            _TYPED_VALUE_CHECK,
            name="ck_workload_rule_values_one_typed_value",
        ),
        Index(
            "uq_workload_rule_values_scope",
            "rule_definition_id",
            "scope_type",
            text("COALESCE(scope_id, 0)"),
            unique=True,
        ),
        Index("ix_workload_rule_values_definition", "rule_definition_id"),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    rule_definition_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey(
            "workload_rule_definitions.id",
            onupdate="CASCADE",
            ondelete="CASCADE",
        ),
        nullable=False,
    )
    scope_type: Mapped[str] = mapped_column(String(32), nullable=False)
    scope_id: Mapped[Optional[int]] = mapped_column(BigInteger, nullable=True)
    value_integer: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    value_boolean: Mapped[Optional[bool]] = mapped_column(Boolean, nullable=True)
    value_decimal: Mapped[Optional[Decimal]] = mapped_column(
        Numeric(12, 4),
        nullable=True,
    )
    value_text: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    value_json: Mapped[Optional[Any]] = mapped_column(JSONB, nullable=True)

    definition: Mapped[WorkloadRuleDefinition] = relationship(back_populates="values")


class FacultyConstraintOverride(TimestampMixin, Base):
    """Per-faculty override of a rule that allows faculty overrides."""

    __tablename__ = "faculty_constraint_overrides"
    __table_args__ = (
        UniqueConstraint(
            "faculty_id",
            "rule_definition_id",
            name="uq_faculty_constraint_overrides_faculty_rule",
        ),
        CheckConstraint(
            _TYPED_VALUE_CHECK,
            name="ck_faculty_constraint_overrides_one_typed_value",
        ),
        Index("ix_faculty_constraint_overrides_faculty", "faculty_id"),
        Index("ix_faculty_constraint_overrides_rule", "rule_definition_id"),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    faculty_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("faculty.id", onupdate="CASCADE", ondelete="CASCADE"),
        nullable=False,
    )
    rule_definition_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey(
            "workload_rule_definitions.id",
            onupdate="CASCADE",
            ondelete="CASCADE",
        ),
        nullable=False,
    )
    value_integer: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    value_boolean: Mapped[Optional[bool]] = mapped_column(Boolean, nullable=True)
    value_decimal: Mapped[Optional[Decimal]] = mapped_column(
        Numeric(12, 4),
        nullable=True,
    )
    value_text: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    value_json: Mapped[Optional[Any]] = mapped_column(JSONB, nullable=True)

    definition: Mapped[WorkloadRuleDefinition] = relationship(
        back_populates="faculty_overrides",
    )
    faculty: Mapped[Faculty] = relationship()
