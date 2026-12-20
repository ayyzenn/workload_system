"""Add workload rules engine and faculty constraint overrides.

Revision ID: 20260724_0001
Revises:
Create Date: 2026-07-24
"""

from __future__ import annotations

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = "20260724_0001"
down_revision: Union[str, Sequence[str], None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "workload_rule_definitions",
        sa.Column("id", sa.BigInteger(), sa.Identity(), primary_key=True),
        sa.Column("code", sa.String(length=64), nullable=False),
        sa.Column("name", sa.String(length=160), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("category", sa.String(length=32), nullable=False),
        sa.Column("value_type", sa.String(length=16), nullable=False),
        sa.Column("unit", sa.String(length=32), nullable=True),
        sa.Column(
            "default_value",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'null'::jsonb"),
        ),
        sa.Column(
            "validation",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'{}'::jsonb"),
        ),
        sa.Column(
            "allowed_scopes",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'[\"global\"]'::jsonb"),
        ),
        sa.Column(
            "allow_faculty_override",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("false"),
        ),
        sa.Column(
            "is_system",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("false"),
        ),
        sa.Column(
            "is_active",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("true"),
        ),
        sa.Column(
            "sort_order",
            sa.Integer(),
            nullable=False,
            server_default=sa.text("0"),
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("NOW()"),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("NOW()"),
        ),
        sa.UniqueConstraint("code", name="uq_workload_rule_definitions_code"),
        sa.CheckConstraint("btrim(code) <> ''", name="ck_workload_rule_definitions_code_nonempty"),
        sa.CheckConstraint("btrim(name) <> ''", name="ck_workload_rule_definitions_name_nonempty"),
        sa.CheckConstraint(
            "category IN ('capacity', 'priority', 'assignment', 'eligibility', 'expertise', 'faculty')",
            name="ck_workload_rule_definitions_category",
        ),
        sa.CheckConstraint(
            "value_type IN ('integer', 'boolean', 'decimal', 'text', 'json')",
            name="ck_workload_rule_definitions_value_type",
        ),
    )

    op.create_table(
        "workload_rule_values",
        sa.Column("id", sa.BigInteger(), sa.Identity(), primary_key=True),
        sa.Column("rule_definition_id", sa.BigInteger(), nullable=False),
        sa.Column("scope_type", sa.String(length=32), nullable=False),
        sa.Column("scope_id", sa.BigInteger(), nullable=True),
        sa.Column("value_integer", sa.Integer(), nullable=True),
        sa.Column("value_boolean", sa.Boolean(), nullable=True),
        sa.Column("value_decimal", sa.Numeric(12, 4), nullable=True),
        sa.Column("value_text", sa.Text(), nullable=True),
        sa.Column("value_json", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("NOW()"),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("NOW()"),
        ),
        sa.ForeignKeyConstraint(
            ["rule_definition_id"],
            ["workload_rule_definitions.id"],
            onupdate="CASCADE",
            ondelete="CASCADE",
        ),
        sa.CheckConstraint(
            "(scope_type = 'global' AND scope_id IS NULL) OR "
            "(scope_type IN ('department', 'rank', 'term', 'program') AND scope_id IS NOT NULL)",
            name="ck_workload_rule_values_scope",
        ),
        sa.CheckConstraint(
            "("
            "(CASE WHEN value_integer IS NOT NULL THEN 1 ELSE 0 END) + "
            "(CASE WHEN value_boolean IS NOT NULL THEN 1 ELSE 0 END) + "
            "(CASE WHEN value_decimal IS NOT NULL THEN 1 ELSE 0 END) + "
            "(CASE WHEN value_text IS NOT NULL THEN 1 ELSE 0 END) + "
            "(CASE WHEN value_json IS NOT NULL THEN 1 ELSE 0 END)"
            ") = 1",
            name="ck_workload_rule_values_one_typed_value",
        ),
    )
    op.create_index(
        "uq_workload_rule_values_scope",
        "workload_rule_values",
        ["rule_definition_id", "scope_type", sa.text("COALESCE(scope_id, 0)")],
        unique=True,
    )
    op.create_index(
        "ix_workload_rule_values_definition",
        "workload_rule_values",
        ["rule_definition_id"],
    )

    op.create_table(
        "faculty_constraint_overrides",
        sa.Column("id", sa.BigInteger(), sa.Identity(), primary_key=True),
        sa.Column("faculty_id", sa.BigInteger(), nullable=False),
        sa.Column("rule_definition_id", sa.BigInteger(), nullable=False),
        sa.Column("value_integer", sa.Integer(), nullable=True),
        sa.Column("value_boolean", sa.Boolean(), nullable=True),
        sa.Column("value_decimal", sa.Numeric(12, 4), nullable=True),
        sa.Column("value_text", sa.Text(), nullable=True),
        sa.Column("value_json", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("NOW()"),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("NOW()"),
        ),
        sa.ForeignKeyConstraint(
            ["faculty_id"],
            ["faculty.id"],
            onupdate="CASCADE",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["rule_definition_id"],
            ["workload_rule_definitions.id"],
            onupdate="CASCADE",
            ondelete="CASCADE",
        ),
        sa.UniqueConstraint(
            "faculty_id",
            "rule_definition_id",
            name="uq_faculty_constraint_overrides_faculty_rule",
        ),
        sa.CheckConstraint(
            "("
            "(CASE WHEN value_integer IS NOT NULL THEN 1 ELSE 0 END) + "
            "(CASE WHEN value_boolean IS NOT NULL THEN 1 ELSE 0 END) + "
            "(CASE WHEN value_decimal IS NOT NULL THEN 1 ELSE 0 END) + "
            "(CASE WHEN value_text IS NOT NULL THEN 1 ELSE 0 END) + "
            "(CASE WHEN value_json IS NOT NULL THEN 1 ELSE 0 END)"
            ") = 1",
            name="ck_faculty_constraint_overrides_one_typed_value",
        ),
    )
    op.create_index(
        "ix_faculty_constraint_overrides_faculty",
        "faculty_constraint_overrides",
        ["faculty_id"],
    )
    op.create_index(
        "ix_faculty_constraint_overrides_rule",
        "faculty_constraint_overrides",
        ["rule_definition_id"],
    )


def downgrade() -> None:
    op.drop_index(
        "ix_faculty_constraint_overrides_rule",
        table_name="faculty_constraint_overrides",
    )
    op.drop_index(
        "ix_faculty_constraint_overrides_faculty",
        table_name="faculty_constraint_overrides",
    )
    op.drop_table("faculty_constraint_overrides")
    op.drop_index("ix_workload_rule_values_definition", table_name="workload_rule_values")
    op.drop_index("uq_workload_rule_values_scope", table_name="workload_rule_values")
    op.drop_table("workload_rule_values")
    op.drop_table("workload_rule_definitions")
