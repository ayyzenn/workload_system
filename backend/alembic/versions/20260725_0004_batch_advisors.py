"""Add batch_advisors for primary batch advisor assignments.

Revision ID: 20260725_0004
Revises: 20260725_0003
Create Date: 2026-07-25
"""

from __future__ import annotations

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "20260725_0004"
down_revision: Union[str, Sequence[str], None] = "20260725_0003"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "batch_advisors",
        sa.Column("id", sa.BigInteger(), sa.Identity(), primary_key=True),
        sa.Column("faculty_id", sa.BigInteger(), nullable=False),
        sa.Column("batch_id", sa.BigInteger(), nullable=True),
        sa.Column("entry_year", sa.SmallInteger(), nullable=False),
        sa.Column("program_code", sa.String(length=32), nullable=False),
        sa.Column("notes", sa.Text(), nullable=True),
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
            ["batch_id"],
            ["batches.id"],
            onupdate="CASCADE",
            ondelete="SET NULL",
        ),
        sa.UniqueConstraint(
            "entry_year",
            "program_code",
            name="uq_batch_advisors_year_program",
        ),
        sa.CheckConstraint(
            "entry_year BETWEEN 2000 AND 2100",
            name="ck_batch_advisors_entry_year",
        ),
        sa.CheckConstraint(
            "btrim(program_code) <> ''",
            name="ck_batch_advisors_program_nonempty",
        ),
    )
    op.create_index(
        "ix_batch_advisors_faculty_id",
        "batch_advisors",
        ["faculty_id"],
    )
    op.create_index(
        "ix_batch_advisors_batch_id",
        "batch_advisors",
        ["batch_id"],
    )
    op.create_index(
        "ix_batch_advisors_entry_year",
        "batch_advisors",
        ["entry_year"],
    )
    op.create_index(
        "ix_batch_advisors_program_code",
        "batch_advisors",
        ["program_code"],
    )
    op.execute(
        """
        CREATE UNIQUE INDEX uq_batch_advisors_batch_id
        ON batch_advisors (batch_id)
        WHERE batch_id IS NOT NULL
        """
    )


def downgrade() -> None:
    op.execute("DROP INDEX IF EXISTS uq_batch_advisors_batch_id")
    op.drop_index("ix_batch_advisors_program_code", table_name="batch_advisors")
    op.drop_index("ix_batch_advisors_entry_year", table_name="batch_advisors")
    op.drop_index("ix_batch_advisors_batch_id", table_name="batch_advisors")
    op.drop_index("ix_batch_advisors_faculty_id", table_name="batch_advisors")
    op.drop_table("batch_advisors")
