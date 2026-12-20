"""Add elective_offerings_history for multi-year elective records.

Revision ID: 20260725_0003
Revises: 20260724_0002
Create Date: 2026-07-25
"""

from __future__ import annotations

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "20260725_0003"
down_revision: Union[str, Sequence[str], None] = "20260724_0002"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    term_season = postgresql.ENUM(
        "spring",
        "fall",
        "summer",
        name="term_season",
        create_type=False,
    )
    op.create_table(
        "elective_offerings_history",
        sa.Column("id", sa.BigInteger(), sa.Identity(), primary_key=True),
        sa.Column("year", sa.Integer(), nullable=False),
        sa.Column("season", term_season, nullable=False),
        sa.Column("program_code", sa.String(length=32), nullable=False),
        sa.Column("course_code", sa.String(length=32), nullable=False),
        sa.Column("course_title", sa.String(length=200), nullable=False),
        sa.Column("credits", sa.Numeric(3, 1), nullable=True),
        sa.Column(
            "section",
            sa.String(length=64),
            nullable=False,
            server_default=sa.text("''"),
        ),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("department", sa.String(length=64), nullable=True),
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
        sa.UniqueConstraint(
            "year",
            "season",
            "program_code",
            "course_code",
            "section",
            name="uq_elective_offerings_history_key",
        ),
        sa.CheckConstraint(
            "year BETWEEN 2000 AND 2100",
            name="ck_elective_offerings_history_year",
        ),
        sa.CheckConstraint(
            "btrim(program_code) <> ''",
            name="ck_elective_offerings_history_program_nonempty",
        ),
        sa.CheckConstraint(
            "btrim(course_code) <> ''",
            name="ck_elective_offerings_history_course_code_nonempty",
        ),
        sa.CheckConstraint(
            "btrim(course_title) <> ''",
            name="ck_elective_offerings_history_course_title_nonempty",
        ),
        sa.CheckConstraint(
            "credits IS NULL OR (credits > 0 AND credits <= 12)",
            name="ck_elective_offerings_history_credits",
        ),
    )
    op.create_index(
        "ix_elective_offerings_history_year",
        "elective_offerings_history",
        ["year"],
    )
    op.create_index(
        "ix_elective_offerings_history_season",
        "elective_offerings_history",
        ["season"],
    )
    op.create_index(
        "ix_elective_offerings_history_program",
        "elective_offerings_history",
        ["program_code"],
    )
    op.create_index(
        "ix_elective_offerings_history_year_season_program",
        "elective_offerings_history",
        ["year", "season", "program_code"],
    )


def downgrade() -> None:
    op.drop_index(
        "ix_elective_offerings_history_year_season_program",
        table_name="elective_offerings_history",
    )
    op.drop_index(
        "ix_elective_offerings_history_program",
        table_name="elective_offerings_history",
    )
    op.drop_index(
        "ix_elective_offerings_history_season",
        table_name="elective_offerings_history",
    )
    op.drop_index(
        "ix_elective_offerings_history_year",
        table_name="elective_offerings_history",
    )
    op.drop_table("elective_offerings_history")
