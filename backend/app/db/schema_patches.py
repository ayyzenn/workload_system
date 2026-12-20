"""Lightweight schema patches for existing databases (no Alembic required).

Authoritative greenfield DDL is ``miscellaneous/database/schema.sql``. This module applies
additive upgrades on every API startup so older volumes keep working without
``alembic upgrade``. It must not silently delete application rows.
"""

from __future__ import annotations

from sqlalchemy import text
from sqlalchemy.orm import Session

OFFERING_GROUP_UNIQUE = "uq_course_offerings_term_course_section_group"
OFFERING_SECTION_UNIQUE_LEGACY = "uq_course_offerings_term_course_section"


class DuplicateCourseOfferingsError(RuntimeError):
    """Startup fail-closed when unique offering constraint cannot be added."""

    def __init__(self, duplicates: list[tuple[object, ...]]) -> None:
        self.duplicates = duplicates
        preview = ", ".join(
            f"(term={row[0]}, course={row[1]}, section={row[2]}, "
            f"group={row[3]}, count={row[4]})"
            for row in duplicates[:20]
        )
        extra = "" if len(duplicates) <= 20 else f" … +{len(duplicates) - 20} more"
        super().__init__(
            "Refusing to start: duplicate course_offerings rows would be "
            f"destroyed to add {OFFERING_GROUP_UNIQUE}. Resolve the duplicates "
            f"manually, then restart. Groups: {preview}{extra}"
        )


def plan_offering_group_unique(
    *,
    constraint_exists: bool,
    duplicate_count: int,
) -> str:
    """Decide how to handle offering uniqueness at startup.

    ``already_unique`` — constraint present; never delete.
    ``fail_closed`` — duplicates exist and constraint is missing; refuse to start.
    ``add_constraint`` — clean data; add the unique constraint.
    """
    if constraint_exists:
        return "already_unique"
    if duplicate_count > 0:
        return "fail_closed"
    return "add_constraint"


def _pg_constraint_exists(db: Session, name: str) -> bool:
    value = db.execute(
        text("SELECT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = :name)"),
        {"name": name},
    ).scalar()
    return bool(value)


def _table_exists(db: Session, table_name: str) -> bool:
    value = db.execute(
        text("SELECT to_regclass(:reg) IS NOT NULL"),
        {"reg": f"public.{table_name}"},
    ).scalar()
    return bool(value)


def list_duplicate_course_offering_groups(
    db: Session,
) -> list[tuple[object, ...]]:
    rows = db.execute(
        text(
            """
            SELECT
                term_id,
                course_id,
                section_id,
                offering_group::text,
                COUNT(*) AS n
            FROM course_offerings
            GROUP BY term_id, course_id, section_id, offering_group
            HAVING COUNT(*) > 1
            ORDER BY n DESC, term_id, course_id, section_id
            LIMIT 50
            """
        )
    ).fetchall()
    return [tuple(row) for row in rows]


def ensure_course_offering_group_unique(db: Session) -> str:
    """Drop the pre-repeat unique key, then add the group-aware unique constraint.

    Duplicate rows are never deleted at startup. If the new constraint is
    missing and duplicates exist, startup fails closed.
    """
    db.execute(
        text(
            f"""
            DO $$
            BEGIN
                IF EXISTS (
                    SELECT 1
                    FROM pg_constraint
                    WHERE conname = '{OFFERING_SECTION_UNIQUE_LEGACY}'
                ) THEN
                    ALTER TABLE course_offerings
                    DROP CONSTRAINT {OFFERING_SECTION_UNIQUE_LEGACY};
                END IF;
            END $$;
            """
        )
    )
    if not _table_exists(db, "course_offerings"):
        return "skipped_no_table"

    exists = _pg_constraint_exists(db, OFFERING_GROUP_UNIQUE)
    duplicates = (
        [] if exists else list_duplicate_course_offering_groups(db)
    )
    action = plan_offering_group_unique(
        constraint_exists=exists,
        duplicate_count=len(duplicates),
    )
    if action == "already_unique":
        return action
    if action == "fail_closed":
        raise DuplicateCourseOfferingsError(duplicates)

    db.execute(
        text(
            f"""
            DO $$
            BEGIN
                IF NOT EXISTS (
                    SELECT 1
                    FROM pg_constraint
                    WHERE conname = '{OFFERING_GROUP_UNIQUE}'
                ) THEN
                    ALTER TABLE course_offerings
                    ADD CONSTRAINT {OFFERING_GROUP_UNIQUE}
                    UNIQUE (term_id, course_id, section_id, offering_group);
                END IF;
            END $$;
            """
        )
    )
    return action


def ensure_schema_patches(db: Session) -> None:
    """Apply additive DDL that older DBs may be missing."""
    db.execute(
        text(
            """
            ALTER TABLE course_offerings
            ADD COLUMN IF NOT EXISTS sort_order INT NOT NULL DEFAULT 0
            """
        )
    )
    db.execute(
        text(
            """
            CREATE INDEX IF NOT EXISTS ix_course_offerings_batch_sort
            ON course_offerings (batch_id, sort_order)
            """
        )
    )
    db.execute(
        text(
            """
            CREATE INDEX IF NOT EXISTS ix_course_offerings_term_batch_sort
            ON course_offerings (term_id, batch_id, sort_order)
            """
        )
    )
    # Backfill once: dense 1..N per batch by current id order when everything is 0.
    db.execute(
        text(
            """
            WITH ranked AS (
                SELECT
                    id,
                    ROW_NUMBER() OVER (
                        PARTITION BY COALESCE(batch_id, 0)
                        ORDER BY id
                    ) AS rn,
                    COUNT(*) OVER (PARTITION BY COALESCE(batch_id, 0)) AS cnt,
                    SUM(sort_order) OVER (PARTITION BY COALESCE(batch_id, 0)) AS sort_sum
                FROM course_offerings
            )
            UPDATE course_offerings AS o
            SET sort_order = ranked.rn
            FROM ranked
            WHERE o.id = ranked.id
              AND ranked.sort_sum = 0
              AND ranked.cnt > 0
            """
        )
    )

    # Per-teacher teaching load cap (Preferences visiting / error flags).
    db.execute(
        text(
            """
            ALTER TABLE faculty
            ADD COLUMN IF NOT EXISTS max_courses INT
            """
        )
    )
    db.execute(
        text(
            """
            UPDATE faculty AS f
            SET max_courses = CASE
                WHEN fr.code IN ('hod', 'director') THEN 2
                WHEN fr.code = 'lab_instructor' THEN 4
                ELSE 3
            END
            FROM faculty_ranks AS fr
            WHERE fr.id = f.rank_id
              AND f.max_courses IS NULL
            """
        )
    )
    db.execute(
        text(
            """
            ALTER TABLE faculty
            ALTER COLUMN max_courses SET DEFAULT 3
            """
        )
    )
    db.execute(
        text(
            """
            UPDATE faculty
            SET max_courses = 3
            WHERE max_courses IS NULL
            """
        )
    )
    db.execute(
        text(
            """
            ALTER TABLE faculty
            ALTER COLUMN max_courses SET NOT NULL
            """
        )
    )
    db.execute(
        text(
            """
            DO $$
            BEGIN
                IF NOT EXISTS (
                    SELECT 1
                    FROM pg_constraint
                    WHERE conname = 'ck_faculty_max_courses_range'
                ) THEN
                    ALTER TABLE faculty
                    ADD CONSTRAINT ck_faculty_max_courses_range
                    CHECK (max_courses BETWEEN 1 AND 20);
                END IF;
            END $$;
            """
        )
    )

    # Preference board drafts (named snapshots).
    db.execute(
        text(
            """
            CREATE TABLE IF NOT EXISTS preference_drafts (
                id           BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
                term_id      BIGINT       NOT NULL REFERENCES terms (id)
                                 ON UPDATE CASCADE ON DELETE CASCADE,
                name         VARCHAR(120) NOT NULL,
                payload      JSONB        NOT NULL DEFAULT '{}'::jsonb,
                created_at   TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
                updated_at   TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
                CONSTRAINT uq_preference_drafts_term_name UNIQUE (term_id, name),
                CONSTRAINT ck_preference_drafts_name_nonempty CHECK (btrim(name) <> '')
            )
            """
        )
    )
    db.execute(
        text(
            """
            CREATE INDEX IF NOT EXISTS ix_preference_drafts_term_id
            ON preference_drafts (term_id)
            """
        )
    )

    # Workload Rules Engine + Faculty Constraints (FWMS v2.2).
    db.execute(
        text(
            """
            CREATE TABLE IF NOT EXISTS workload_rule_definitions (
                id                      BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
                code                    VARCHAR(64)  NOT NULL,
                name                    VARCHAR(160) NOT NULL,
                description             TEXT         NULL,
                category                VARCHAR(32)  NOT NULL,
                value_type              VARCHAR(16)  NOT NULL,
                unit                    VARCHAR(32)  NULL,
                default_value           JSONB        NOT NULL DEFAULT 'null'::jsonb,
                validation              JSONB        NOT NULL DEFAULT '{}'::jsonb,
                allowed_scopes          JSONB        NOT NULL DEFAULT '["global"]'::jsonb,
                allow_faculty_override  BOOLEAN      NOT NULL DEFAULT FALSE,
                is_system               BOOLEAN      NOT NULL DEFAULT FALSE,
                is_active               BOOLEAN      NOT NULL DEFAULT TRUE,
                sort_order              INT          NOT NULL DEFAULT 0,
                created_at              TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
                updated_at              TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
                CONSTRAINT uq_workload_rule_definitions_code UNIQUE (code),
                CONSTRAINT ck_workload_rule_definitions_code_nonempty
                    CHECK (btrim(code) <> ''),
                CONSTRAINT ck_workload_rule_definitions_name_nonempty
                    CHECK (btrim(name) <> ''),
                CONSTRAINT ck_workload_rule_definitions_category
                    CHECK (category IN (
                        'capacity', 'priority', 'assignment',
                        'eligibility', 'expertise', 'faculty'
                    )),
                CONSTRAINT ck_workload_rule_definitions_value_type
                    CHECK (value_type IN ('integer', 'boolean', 'decimal', 'text', 'json'))
            )
            """
        )
    )
    db.execute(
        text(
            """
            CREATE TABLE IF NOT EXISTS workload_rule_values (
                id                   BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
                rule_definition_id   BIGINT       NOT NULL
                    REFERENCES workload_rule_definitions (id)
                    ON UPDATE CASCADE ON DELETE CASCADE,
                scope_type           VARCHAR(32)  NOT NULL,
                scope_id             BIGINT       NULL,
                value_integer        INT          NULL,
                value_boolean        BOOLEAN      NULL,
                value_decimal        NUMERIC(12, 4) NULL,
                value_text           TEXT         NULL,
                value_json           JSONB        NULL,
                created_at           TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
                updated_at           TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
                CONSTRAINT ck_workload_rule_values_scope
                    CHECK (
                        (scope_type = 'global' AND scope_id IS NULL)
                        OR (
                            scope_type IN ('department', 'rank', 'term', 'program')
                            AND scope_id IS NOT NULL
                        )
                    ),
                CONSTRAINT ck_workload_rule_values_one_typed_value
                    CHECK (
                        (
                            (CASE WHEN value_integer IS NOT NULL THEN 1 ELSE 0 END)
                            + (CASE WHEN value_boolean IS NOT NULL THEN 1 ELSE 0 END)
                            + (CASE WHEN value_decimal IS NOT NULL THEN 1 ELSE 0 END)
                            + (CASE WHEN value_text IS NOT NULL THEN 1 ELSE 0 END)
                            + (CASE WHEN value_json IS NOT NULL THEN 1 ELSE 0 END)
                        ) = 1
                    )
            )
            """
        )
    )
    db.execute(
        text(
            """
            CREATE UNIQUE INDEX IF NOT EXISTS uq_workload_rule_values_scope
            ON workload_rule_values (rule_definition_id, scope_type, COALESCE(scope_id, 0))
            """
        )
    )
    db.execute(
        text(
            """
            CREATE INDEX IF NOT EXISTS ix_workload_rule_values_definition
            ON workload_rule_values (rule_definition_id)
            """
        )
    )
    db.execute(
        text(
            """
            CREATE TABLE IF NOT EXISTS faculty_constraint_overrides (
                id                   BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
                faculty_id           BIGINT       NOT NULL
                    REFERENCES faculty (id)
                    ON UPDATE CASCADE ON DELETE CASCADE,
                rule_definition_id   BIGINT       NOT NULL
                    REFERENCES workload_rule_definitions (id)
                    ON UPDATE CASCADE ON DELETE CASCADE,
                value_integer        INT          NULL,
                value_boolean        BOOLEAN      NULL,
                value_decimal        NUMERIC(12, 4) NULL,
                value_text           TEXT         NULL,
                value_json           JSONB        NULL,
                created_at           TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
                updated_at           TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
                CONSTRAINT uq_faculty_constraint_overrides_faculty_rule
                    UNIQUE (faculty_id, rule_definition_id),
                CONSTRAINT ck_faculty_constraint_overrides_one_typed_value
                    CHECK (
                        (
                            (CASE WHEN value_integer IS NOT NULL THEN 1 ELSE 0 END)
                            + (CASE WHEN value_boolean IS NOT NULL THEN 1 ELSE 0 END)
                            + (CASE WHEN value_decimal IS NOT NULL THEN 1 ELSE 0 END)
                            + (CASE WHEN value_text IS NOT NULL THEN 1 ELSE 0 END)
                            + (CASE WHEN value_json IS NOT NULL THEN 1 ELSE 0 END)
                        ) = 1
                    )
            )
            """
        )
    )
    db.execute(
        text(
            """
            CREATE INDEX IF NOT EXISTS ix_faculty_constraint_overrides_faculty
            ON faculty_constraint_overrides (faculty_id)
            """
        )
    )
    db.execute(
        text(
            """
            CREATE INDEX IF NOT EXISTS ix_faculty_constraint_overrides_rule
            ON faculty_constraint_overrides (rule_definition_id)
            """
        )
    )

    # Allow regular + repeat of the same term/course/section.
    # Do not DELETE duplicate offerings at startup — fail closed instead.
    ensure_course_offering_group_unique(db)

    # Historical electives (multi-year CS / SE / AI; seed when records arrive).
    db.execute(
        text(
            """
            CREATE TABLE IF NOT EXISTS elective_offerings_history (
                id              BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
                year            INT          NOT NULL,
                offering_year   INT          NOT NULL,
                season          term_season  NOT NULL,
                program_code    VARCHAR(32)  NOT NULL,
                course_code     VARCHAR(32)  NOT NULL,
                course_title    VARCHAR(200) NOT NULL,
                credits         NUMERIC(3, 1) NULL,
                section         VARCHAR(64)  NOT NULL DEFAULT '',
                notes           TEXT         NULL,
                department      VARCHAR(64)  NULL,
                created_at      TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
                updated_at      TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
                CONSTRAINT uq_elective_offerings_history_key
                    UNIQUE (year, offering_year, season, program_code, course_code, section),
                CONSTRAINT ck_elective_offerings_history_year
                    CHECK (year BETWEEN 2000 AND 2100),
                CONSTRAINT ck_elective_offerings_history_offering_year
                    CHECK (offering_year BETWEEN 2000 AND 2100),
                CONSTRAINT ck_elective_offerings_history_program_nonempty
                    CHECK (btrim(program_code) <> ''),
                CONSTRAINT ck_elective_offerings_history_course_code_nonempty
                    CHECK (btrim(course_code) <> ''),
                CONSTRAINT ck_elective_offerings_history_course_title_nonempty
                    CHECK (btrim(course_title) <> ''),
                CONSTRAINT ck_elective_offerings_history_credits
                    CHECK (credits IS NULL OR (credits > 0 AND credits <= 12))
            )
            """
        )
    )
    # Existing DBs: add offering_year and widen uniqueness to include it.
    db.execute(
        text(
            """
            DO $$
            BEGIN
                IF NOT EXISTS (
                    SELECT 1
                    FROM information_schema.columns
                    WHERE table_name = 'elective_offerings_history'
                      AND column_name = 'offering_year'
                ) THEN
                    ALTER TABLE elective_offerings_history
                    ADD COLUMN offering_year INT;
                    UPDATE elective_offerings_history
                    SET offering_year = year
                    WHERE offering_year IS NULL;
                    ALTER TABLE elective_offerings_history
                    ALTER COLUMN offering_year SET NOT NULL;
                END IF;

                IF EXISTS (
                    SELECT 1 FROM pg_constraint
                    WHERE conname = 'uq_elective_offerings_history_key'
                ) THEN
                    ALTER TABLE elective_offerings_history
                    DROP CONSTRAINT uq_elective_offerings_history_key;
                END IF;

                IF NOT EXISTS (
                    SELECT 1 FROM pg_constraint
                    WHERE conname = 'uq_elective_offerings_history_key'
                ) THEN
                    ALTER TABLE elective_offerings_history
                    ADD CONSTRAINT uq_elective_offerings_history_key
                    UNIQUE (year, offering_year, season, program_code, course_code, section);
                END IF;

                IF NOT EXISTS (
                    SELECT 1 FROM pg_constraint
                    WHERE conname = 'ck_elective_offerings_history_offering_year'
                ) THEN
                    ALTER TABLE elective_offerings_history
                    ADD CONSTRAINT ck_elective_offerings_history_offering_year
                    CHECK (offering_year BETWEEN 2000 AND 2100);
                END IF;
            END $$;
            """
        )
    )
    db.execute(
        text(
            """
            CREATE INDEX IF NOT EXISTS ix_elective_offerings_history_year
            ON elective_offerings_history (year)
            """
        )
    )
    db.execute(
        text(
            """
            CREATE INDEX IF NOT EXISTS ix_elective_offerings_history_offering_year
            ON elective_offerings_history (offering_year)
            """
        )
    )
    db.execute(
        text(
            """
            CREATE INDEX IF NOT EXISTS ix_elective_offerings_history_season
            ON elective_offerings_history (season)
            """
        )
    )
    db.execute(
        text(
            """
            CREATE INDEX IF NOT EXISTS ix_elective_offerings_history_program
            ON elective_offerings_history (program_code)
            """
        )
    )
    db.execute(
        text(
            """
            CREATE INDEX IF NOT EXISTS ix_elective_offerings_history_year_season_program
            ON elective_offerings_history (year, season, program_code)
            """
        )
    )
    # Empty section is intentional (unique key placeholder); drop mistaken check if present.
    db.execute(
        text(
            """
            DO $$
            BEGIN
                IF EXISTS (
                    SELECT 1
                    FROM pg_constraint
                    WHERE conname = 'ck_elective_offerings_history_section_nonempty'
                ) THEN
                    ALTER TABLE elective_offerings_history
                    DROP CONSTRAINT ck_elective_offerings_history_section_nonempty;
                END IF;
            END $$;
            """
        )
    )

    # Batch advisor assignments (Directory → Batch Advisors).
    db.execute(
        text(
            """
            CREATE TABLE IF NOT EXISTS batch_advisors (
                id              BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
                faculty_id      BIGINT       NOT NULL REFERENCES faculty (id)
                                     ON UPDATE CASCADE ON DELETE CASCADE,
                batch_id        BIGINT       NULL REFERENCES batches (id)
                                     ON UPDATE CASCADE ON DELETE SET NULL,
                entry_year      SMALLINT     NOT NULL,
                program_code    VARCHAR(32)  NOT NULL,
                notes           TEXT         NULL,
                created_at      TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
                updated_at      TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
                CONSTRAINT uq_batch_advisors_year_program
                    UNIQUE (entry_year, program_code),
                CONSTRAINT ck_batch_advisors_entry_year
                    CHECK (entry_year BETWEEN 2000 AND 2100),
                CONSTRAINT ck_batch_advisors_program_nonempty
                    CHECK (btrim(program_code) <> '')
            )
            """
        )
    )
    db.execute(
        text(
            """
            CREATE UNIQUE INDEX IF NOT EXISTS uq_batch_advisors_batch_id
            ON batch_advisors (batch_id)
            WHERE batch_id IS NOT NULL
            """
        )
    )
    db.execute(
        text(
            """
            CREATE INDEX IF NOT EXISTS ix_batch_advisors_faculty_id
            ON batch_advisors (faculty_id)
            """
        )
    )
    db.execute(
        text(
            """
            CREATE INDEX IF NOT EXISTS ix_batch_advisors_batch_id
            ON batch_advisors (batch_id)
            """
        )
    )
    db.execute(
        text(
            """
            CREATE INDEX IF NOT EXISTS ix_batch_advisors_entry_year
            ON batch_advisors (entry_year)
            """
        )
    )
    db.execute(
        text(
            """
            CREATE INDEX IF NOT EXISTS ix_batch_advisors_program_code
            ON batch_advisors (program_code)
            """
        )
    )

    # Audit trail: LAN client identity (IP + optional device label).
    db.execute(
        text(
            """
            ALTER TABLE audit_logs
            ADD COLUMN IF NOT EXISTS actor_ip VARCHAR(64)
            """
        )
    )
    db.execute(
        text(
            """
            ALTER TABLE audit_logs
            ADD COLUMN IF NOT EXISTS actor_label VARCHAR(120)
            """
        )
    )
    db.execute(
        text(
            """
            CREATE INDEX IF NOT EXISTS ix_audit_logs_actor_ip
            ON audit_logs (actor_ip)
            """
        )
    )

    # Hot list filters + board/workload join helpers.
    db.execute(
        text(
            """
            CREATE INDEX IF NOT EXISTS ix_faculty_is_active
            ON faculty (is_active)
            """
        )
    )
    db.execute(
        text(
            """
            CREATE INDEX IF NOT EXISTS ix_courses_is_active
            ON courses (is_active)
            """
        )
    )
    db.execute(
        text(
            """
            CREATE INDEX IF NOT EXISTS ix_teaching_assignments_assignee_rank
            ON teaching_assignments (assignee_id, preference_rank)
            """
        )
    )

    # Split combined graduate Preferences board into MS (CS) / MS (DS).
    db.execute(
        text(
            """
            DO $$
            BEGIN
                IF NOT EXISTS (
                    SELECT 1
                    FROM pg_enum e
                    JOIN pg_type t ON t.oid = e.enumtypid
                    WHERE t.typname = 'offering_group'
                      AND e.enumlabel = 'ms_cs'
                ) THEN
                    ALTER TYPE offering_group ADD VALUE 'ms_cs';
                END IF;
            END $$;
            """
        )
    )
    db.execute(
        text(
            """
            DO $$
            BEGIN
                IF NOT EXISTS (
                    SELECT 1
                    FROM pg_enum e
                    JOIN pg_type t ON t.oid = e.enumtypid
                    WHERE t.typname = 'offering_group'
                      AND e.enumlabel = 'ms_ds'
                ) THEN
                    ALTER TYPE offering_group ADD VALUE 'ms_ds';
                END IF;
            END $$;
            """
        )
    )
    # Commit enum additions before using the new labels (PG < 12 safety; harmless on newer).
    db.commit()

    db.execute(
        text(
            """
            UPDATE course_offerings
            SET offering_group = CASE
                WHEN notes ILIKE '%DS%' THEN 'ms_ds'::offering_group
                ELSE 'ms_cs'::offering_group
            END
            WHERE offering_group = 'graduate'::offering_group
            """
        )
    )

    # Ensure MS_CS / MS_DS programs (and sections) exist for Preferences add flows.
    db.execute(
        text(
            """
            INSERT INTO programs (code, name, department_id)
            SELECT 'MS_CS', 'Masters in Computer Science', p.department_id
            FROM programs p
            WHERE p.code = 'MS'
              AND NOT EXISTS (SELECT 1 FROM programs WHERE code = 'MS_CS')
            LIMIT 1
            """
        )
    )
    db.execute(
        text(
            """
            INSERT INTO programs (code, name, department_id)
            SELECT 'MS_DS', 'Masters in Data Science', p.department_id
            FROM programs p
            WHERE p.code = 'MS'
              AND NOT EXISTS (SELECT 1 FROM programs WHERE code = 'MS_DS')
            LIMIT 1
            """
        )
    )
    # Fallback: if no MS program, attach to CS department when present.
    db.execute(
        text(
            """
            INSERT INTO programs (code, name, department_id)
            SELECT 'MS_CS', 'Masters in Computer Science', d.id
            FROM departments d
            WHERE d.code = 'CS'
              AND NOT EXISTS (SELECT 1 FROM programs WHERE code = 'MS_CS')
            LIMIT 1
            """
        )
    )
    db.execute(
        text(
            """
            INSERT INTO programs (code, name, department_id)
            SELECT 'MS_DS', 'Masters in Data Science', d.id
            FROM departments d
            WHERE d.code = 'CS'
              AND NOT EXISTS (SELECT 1 FROM programs WHERE code = 'MS_DS')
            LIMIT 1
            """
        )
    )
    db.execute(
        text(
            """
            INSERT INTO sections (code, program_id, study_year, section_letter)
            SELECT 'MS (CS)', p.id, 1, 'A'
            FROM programs p
            WHERE p.code = 'MS_CS'
              AND NOT EXISTS (SELECT 1 FROM sections WHERE code = 'MS (CS)')
            LIMIT 1
            """
        )
    )
    db.execute(
        text(
            """
            INSERT INTO sections (code, program_id, study_year, section_letter)
            SELECT 'MS (DS)', p.id, 1, 'A'
            FROM programs p
            WHERE p.code = 'MS_DS'
              AND NOT EXISTS (SELECT 1 FROM sections WHERE code = 'MS (DS)')
            LIMIT 1
            """
        )
    )
    # Point migrated MS offerings at the new sections when still on the combined one.
    db.execute(
        text(
            """
            UPDATE course_offerings AS o
            SET section_id = s.id
            FROM sections AS s
            WHERE o.offering_group = 'ms_cs'::offering_group
              AND s.code = 'MS (CS)'
              AND o.section_id IN (
                  SELECT id FROM sections WHERE code = 'MS (CS & DS)'
              )
            """
        )
    )
    db.execute(
        text(
            """
            UPDATE course_offerings AS o
            SET section_id = s.id
            FROM sections AS s
            WHERE o.offering_group = 'ms_ds'::offering_group
              AND s.code = 'MS (DS)'
              AND o.section_id IN (
                  SELECT id FROM sections WHERE code = 'MS (CS & DS)'
              )
            """
        )
    )

    # Visiting is a faculty rank (distinct from Other) for visiting teachers.
    db.execute(
        text(
            """
            INSERT INTO faculty_ranks (code, name, sort_order)
            SELECT 'visiting', 'Visiting', 70
            WHERE NOT EXISTS (
                SELECT 1 FROM faculty_ranks WHERE code = 'visiting'
            )
            """
        )
    )

    # Preferences is Pref 1–2 only. Drop leftover rank-3 rows, then tighten
    # the check so new writes cannot recreate them.
    if _table_exists(db, "teaching_assignments"):
        db.execute(
            text("DELETE FROM teaching_assignments WHERE preference_rank >= 3")
        )
        rank_check = db.execute(
            text(
                """
                SELECT pg_get_constraintdef(oid)
                FROM pg_constraint
                WHERE conname = 'ck_teaching_assignments_rank'
                """
            )
        ).scalar()
        if rank_check is None or "3" in str(rank_check):
            if rank_check is not None:
                db.execute(
                    text(
                        """
                        ALTER TABLE teaching_assignments
                            DROP CONSTRAINT ck_teaching_assignments_rank
                        """
                    )
                )
            db.execute(
                text(
                    """
                    ALTER TABLE teaching_assignments
                        ADD CONSTRAINT ck_teaching_assignments_rank
                        CHECK (preference_rank BETWEEN 1 AND 2)
                    """
                )
            )

    # After backup restores with explicit ids, identity sequences can lag behind
    # MAX(id). Realign common tables so Pref-1 / CRUD inserts do not 409.
    for table_name in (
        "departments",
        "programs",
        "faculty_ranks",
        "role_types",
        "curriculum_slots",
        "terms",
        "courses",
        "course_type_tags",
        "sections",
        "faculty",
        "assignees",
        "batches",
        "faculty_roles",
        "batch_advisors",
        "course_prerequisites",
        "course_type_assignments",
        "workload_rule_definitions",
        "workload_rule_values",
        "faculty_constraint_overrides",
        "course_offerings",
        "teaching_assignments",
        "preference_drafts",
        "elective_offerings_history",
        "planned_core_strengths",
        "planned_core_strength_breakdowns",
        "audit_logs",
    ):
        db.execute(
            text(
                f"""
                DO $$
                DECLARE
                    seq_name text;
                    max_id bigint;
                    has_id boolean;
                BEGIN
                    IF to_regclass('public.{table_name}') IS NULL THEN
                        RETURN;
                    END IF;
                    SELECT EXISTS (
                        SELECT 1
                        FROM information_schema.columns
                        WHERE table_schema = 'public'
                          AND table_name = '{table_name}'
                          AND column_name = 'id'
                    ) INTO has_id;
                    IF NOT has_id THEN
                        RETURN;
                    END IF;
                    seq_name := pg_get_serial_sequence('public.{table_name}', 'id');
                    IF seq_name IS NULL THEN
                        RETURN;
                    END IF;
                    EXECUTE format('SELECT MAX(id) FROM %I', '{table_name}') INTO max_id;
                    IF max_id IS NULL THEN
                        PERFORM setval(seq_name, 1, false);
                    ELSE
                        PERFORM setval(seq_name, max_id, true);
                    END IF;
                END $$;
                """
            )
        )

    db.commit()
