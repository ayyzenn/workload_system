"""Add offering_year to elective_offerings_history.

Revision ID: 20260728_0004
Revises: 20260725_0004
Create Date: 2026-07-28

Linearized after the 0004 fork: batch_advisors (20260725_0004) and this
revision both originally depended on 0003. This file now follows
20260725_0004 so Alembic has a single head. Not used at runtime; see
backend/alembic/README.md.
"""

from __future__ import annotations

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "20260728_0004"
down_revision: Union[str, Sequence[str], None] = "20260725_0004"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "elective_offerings_history",
        sa.Column("offering_year", sa.Integer(), nullable=True),
    )
    op.execute(
        sa.text(
            "UPDATE elective_offerings_history SET offering_year = year "
            "WHERE offering_year IS NULL"
        )
    )
    op.alter_column(
        "elective_offerings_history",
        "offering_year",
        existing_type=sa.Integer(),
        nullable=False,
    )
    op.drop_constraint(
        "uq_elective_offerings_history_key",
        "elective_offerings_history",
        type_="unique",
    )
    op.create_unique_constraint(
        "uq_elective_offerings_history_key",
        "elective_offerings_history",
        ["year", "offering_year", "season", "program_code", "course_code", "section"],
    )
    op.create_check_constraint(
        "ck_elective_offerings_history_offering_year",
        "elective_offerings_history",
        "offering_year BETWEEN 2000 AND 2100",
    )
    op.create_index(
        "ix_elective_offerings_history_offering_year",
        "elective_offerings_history",
        ["offering_year"],
    )


def downgrade() -> None:
    op.drop_index(
        "ix_elective_offerings_history_offering_year",
        table_name="elective_offerings_history",
    )
    op.drop_constraint(
        "ck_elective_offerings_history_offering_year",
        "elective_offerings_history",
        type_="check",
    )
    op.drop_constraint(
        "uq_elective_offerings_history_key",
        "elective_offerings_history",
        type_="unique",
    )
    op.create_unique_constraint(
        "uq_elective_offerings_history_key",
        "elective_offerings_history",
        ["year", "season", "program_code", "course_code", "section"],
    )
    op.drop_column("elective_offerings_history", "offering_year")
