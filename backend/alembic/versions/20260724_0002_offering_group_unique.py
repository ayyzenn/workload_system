"""Include offering_group in course_offerings uniqueness.

Allows a regular offering and a repeat/lab offering of the same
term/course/section to coexist (Preferences “Repeated courses & labs”).

Revision ID: 20260724_0002
Revises: 20260724_0001
Create Date: 2026-07-24
"""

from __future__ import annotations

from typing import Sequence, Union

from alembic import op

revision: str = "20260724_0002"
down_revision: Union[str, Sequence[str], None] = "20260724_0001"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute(
        """
        DO $$
        BEGIN
            IF EXISTS (
                SELECT 1
                FROM pg_constraint
                WHERE conname = 'uq_course_offerings_term_course_section'
            ) THEN
                ALTER TABLE course_offerings
                DROP CONSTRAINT uq_course_offerings_term_course_section;
            END IF;
        END $$;
        """
    )
    # Collapse exact replicas so the unique constraint can be added safely.
    op.execute(
        """
        WITH ranked AS (
            SELECT
                o.id,
                ROW_NUMBER() OVER (
                    PARTITION BY
                        o.term_id,
                        o.course_id,
                        o.section_id,
                        o.offering_group
                    ORDER BY
                        (
                            SELECT COUNT(*)
                            FROM teaching_assignments ta
                            WHERE ta.offering_id = o.id
                        ) DESC,
                        CASE
                            WHEN NULLIF(BTRIM(COALESCE(o.notes, '')), '')
                                IS NOT NULL
                            THEN 1
                            ELSE 0
                        END DESC,
                        CASE
                            WHEN o.expected_students IS NOT NULL THEN 1
                            ELSE 0
                        END DESC,
                        o.updated_at DESC NULLS LAST,
                        o.id DESC
                ) AS rn
            FROM course_offerings o
        )
        DELETE FROM course_offerings AS o
        USING ranked AS r
        WHERE o.id = r.id
          AND r.rn > 1
        """
    )
    op.execute(
        """
        DO $$
        BEGIN
            IF NOT EXISTS (
                SELECT 1
                FROM pg_constraint
                WHERE conname = 'uq_course_offerings_term_course_section_group'
            ) THEN
                ALTER TABLE course_offerings
                ADD CONSTRAINT uq_course_offerings_term_course_section_group
                UNIQUE (term_id, course_id, section_id, offering_group);
            END IF;
        END $$;
        """
    )


def downgrade() -> None:
    op.execute(
        """
        ALTER TABLE course_offerings
        DROP CONSTRAINT IF EXISTS uq_course_offerings_term_course_section_group
        """
    )
    op.execute(
        """
        DO $$
        BEGIN
            IF NOT EXISTS (
                SELECT 1
                FROM pg_constraint
                WHERE conname = 'uq_course_offerings_term_course_section'
            ) THEN
                ALTER TABLE course_offerings
                ADD CONSTRAINT uq_course_offerings_term_course_section
                UNIQUE (term_id, course_id, section_id);
            END IF;
        END $$;
        """
    )
