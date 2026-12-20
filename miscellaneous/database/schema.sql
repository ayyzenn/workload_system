-- =============================================================================
-- FWMS — Faculty Workload Management System
-- PostgreSQL schema (normalized to 3NF)
-- =============================================================================
-- Design notes (brief):
-- 1. Preferences is the conceptual source of offerings/assignments; Overall/Final
--    become views, not tables.
-- 2. sections owns program_id so offerings do not duplicate a dependency on
--    section_code (3NF).
-- 3. credit_hours and catalog course types live on courses / type maps — not
--    copied onto offerings.
-- 4. assignees separates real faculty from department buckets / placeholders.
-- 5. faculty titles like "HoD" are roles, not part of rank (avoids mixed attrs).
-- =============================================================================

BEGIN;

CREATE EXTENSION IF NOT EXISTS "pgcrypto";

-- -----------------------------------------------------------------------------
-- Enumerations (closed sets)
-- -----------------------------------------------------------------------------

CREATE TYPE term_season AS ENUM ('spring', 'fall', 'summer');
CREATE TYPE term_status AS ENUM ('draft', 'active', 'archived');
CREATE TYPE assignee_kind AS ENUM ('faculty', 'department', 'placeholder');
CREATE TYPE course_type_category AS ENUM (
    'core',
    'elective',
    'supporting',
    'thesis',
    'fyp',
    'nc',
    'other'
);
CREATE TYPE offering_group AS ENUM ('regular', 'repeat', 'graduate', 'ms_cs', 'ms_ds');

-- -----------------------------------------------------------------------------
-- Reference tables
-- -----------------------------------------------------------------------------

CREATE TABLE departments (
    id              BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    code            VARCHAR(32)  NOT NULL,
    name            VARCHAR(120) NOT NULL,
    created_at      TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
    updated_at      TIMESTAMPTZ  NOT NULL DEFAULT NOW(),

    CONSTRAINT uq_departments_code UNIQUE (code),
    CONSTRAINT uq_departments_name UNIQUE (name),
    CONSTRAINT ck_departments_code_nonempty CHECK (btrim(code) <> ''),
    CONSTRAINT ck_departments_name_nonempty CHECK (btrim(name) <> '')
);

CREATE TABLE programs (
    id              BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    code            VARCHAR(32)  NOT NULL,          -- CS, SE, AI, MS_CS, ...
    name            VARCHAR(120) NOT NULL,
    department_id   BIGINT       NULL REFERENCES departments (id)
                        ON UPDATE CASCADE ON DELETE SET NULL,
    created_at      TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
    updated_at      TIMESTAMPTZ  NOT NULL DEFAULT NOW(),

    CONSTRAINT uq_programs_code UNIQUE (code),
    CONSTRAINT uq_programs_name UNIQUE (name),
    CONSTRAINT ck_programs_code_nonempty CHECK (btrim(code) <> '')
);

CREATE TABLE faculty_ranks (
    id              BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    code            VARCHAR(32)  NOT NULL,          -- professor, lecturer, ...
    name            VARCHAR(80)  NOT NULL,
    sort_order      INT          NOT NULL DEFAULT 0,

    CONSTRAINT uq_faculty_ranks_code UNIQUE (code),
    CONSTRAINT uq_faculty_ranks_name UNIQUE (name)
);

CREATE TABLE role_types (
    id              BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    code            VARCHAR(64)  NOT NULL,          -- hod, director, batch_advisor, ...
    name            VARCHAR(120) NOT NULL,

    CONSTRAINT uq_role_types_code UNIQUE (code),
    CONSTRAINT uq_role_types_name UNIQUE (name)
);

CREATE TABLE curriculum_slots (
    id              BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    code            VARCHAR(64)  NOT NULL,          -- CS_ELECTIVE_III, CORE_COURSE, ...
    label           VARCHAR(120) NOT NULL,          -- Excel display text

    CONSTRAINT uq_curriculum_slots_code UNIQUE (code),
    CONSTRAINT uq_curriculum_slots_label UNIQUE (label)
);

CREATE TABLE terms (
    id              BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    name            VARCHAR(64)  NOT NULL,          -- "Spring 2026"
    season          term_season  NOT NULL,
    year            SMALLINT     NOT NULL,
    status          term_status  NOT NULL DEFAULT 'draft',
    starts_on       DATE         NULL,
    ends_on         DATE         NULL,
    created_at      TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
    updated_at      TIMESTAMPTZ  NOT NULL DEFAULT NOW(),

    CONSTRAINT uq_terms_name UNIQUE (name),
    CONSTRAINT uq_terms_season_year UNIQUE (season, year),
    CONSTRAINT ck_terms_year_range CHECK (year BETWEEN 2000 AND 2100),
    CONSTRAINT ck_terms_date_order CHECK (
        starts_on IS NULL OR ends_on IS NULL OR starts_on <= ends_on
    )
);

-- -----------------------------------------------------------------------------
-- People
-- -----------------------------------------------------------------------------

CREATE TABLE faculty (
    id              BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    department_id   BIGINT       NOT NULL REFERENCES departments (id)
                        ON UPDATE CASCADE ON DELETE RESTRICT,
    rank_id         BIGINT       NOT NULL REFERENCES faculty_ranks (id)
                        ON UPDATE CASCADE ON DELETE RESTRICT,
    full_name       VARCHAR(160) NOT NULL,          -- canonical match key
    display_name    VARCHAR(160) NOT NULL,          -- UI / Excel-facing
    sort_order      INT          NOT NULL DEFAULT 0,
    max_courses     INT          NOT NULL DEFAULT 3, -- normal load; +1 visiting
    is_active       BOOLEAN      NOT NULL DEFAULT TRUE,
    on_leave        BOOLEAN      NOT NULL DEFAULT FALSE,
    created_at      TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
    updated_at      TIMESTAMPTZ  NOT NULL DEFAULT NOW(),

    CONSTRAINT uq_faculty_dept_full_name UNIQUE (department_id, full_name),
    CONSTRAINT ck_faculty_full_name_nonempty CHECK (btrim(full_name) <> ''),
    CONSTRAINT ck_faculty_display_name_nonempty CHECK (btrim(display_name) <> ''),
    CONSTRAINT ck_faculty_max_courses_range CHECK (max_courses BETWEEN 1 AND 20)
);

-- Teaching target: person, whole department, or placeholder bucket
CREATE TABLE assignees (
    id              BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    kind            assignee_kind NOT NULL,
    faculty_id      BIGINT        NULL REFERENCES faculty (id)
                        ON UPDATE CASCADE ON DELETE RESTRICT,
    department_id   BIGINT        NULL REFERENCES departments (id)
                        ON UPDATE CASCADE ON DELETE RESTRICT,
    label           VARCHAR(160)  NULL,
    created_at      TIMESTAMPTZ   NOT NULL DEFAULT NOW(),
    updated_at      TIMESTAMPTZ   NOT NULL DEFAULT NOW(),

    CONSTRAINT uq_assignees_faculty UNIQUE (faculty_id),
    CONSTRAINT uq_assignees_department UNIQUE (department_id),
    CONSTRAINT uq_assignees_placeholder_label UNIQUE (label),
    CONSTRAINT ck_assignees_shape CHECK (
        (kind = 'faculty'
            AND faculty_id IS NOT NULL
            AND department_id IS NULL
            AND label IS NULL)
        OR
        (kind = 'department'
            AND department_id IS NOT NULL
            AND faculty_id IS NULL
            AND label IS NULL)
        OR
        (kind = 'placeholder'
            AND label IS NOT NULL
            AND btrim(label) <> ''
            AND faculty_id IS NULL
            AND department_id IS NULL)
    )
);

CREATE TABLE batches (
    id              BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    entry_year      SMALLINT     NOT NULL,
    program_id      BIGINT       NOT NULL REFERENCES programs (id)
                        ON UPDATE CASCADE ON DELETE RESTRICT,
    label           VARCHAR(80)  NOT NULL,          -- "Batch 25 (CS)"
    created_at      TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
    updated_at      TIMESTAMPTZ  NOT NULL DEFAULT NOW(),

    CONSTRAINT uq_batches_year_program UNIQUE (entry_year, program_id),
    CONSTRAINT uq_batches_label UNIQUE (label),
    CONSTRAINT ck_batches_entry_year CHECK (entry_year BETWEEN 2000 AND 2100)
);

CREATE TABLE faculty_roles (
    id              BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    faculty_id      BIGINT       NOT NULL REFERENCES faculty (id)
                        ON UPDATE CASCADE ON DELETE CASCADE,
    role_type_id    BIGINT       NOT NULL REFERENCES role_types (id)
                        ON UPDATE CASCADE ON DELETE RESTRICT,
    term_id         BIGINT       NULL REFERENCES terms (id)
                        ON UPDATE CASCADE ON DELETE CASCADE,
    batch_id        BIGINT       NULL REFERENCES batches (id)
                        ON UPDATE CASCADE ON DELETE SET NULL,
    notes           TEXT         NULL,
    created_at      TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
    updated_at      TIMESTAMPTZ  NOT NULL DEFAULT NOW()
);

-- One primary batch advisor per intake year + program (optional batch FK).
CREATE TABLE batch_advisors (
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

    CONSTRAINT uq_batch_advisors_year_program UNIQUE (entry_year, program_code),
    CONSTRAINT ck_batch_advisors_entry_year CHECK (entry_year BETWEEN 2000 AND 2100),
    CONSTRAINT ck_batch_advisors_program_nonempty CHECK (btrim(program_code) <> '')
);

CREATE UNIQUE INDEX uq_batch_advisors_batch_id
    ON batch_advisors (batch_id)
    WHERE batch_id IS NOT NULL;

-- -----------------------------------------------------------------------------
-- Catalog
-- -----------------------------------------------------------------------------

CREATE TABLE courses (
    id              BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    code            VARCHAR(32)  NOT NULL,
    name            VARCHAR(200) NOT NULL,
    credit_hours    NUMERIC(3,1) NOT NULL,
    department_id   BIGINT       NULL REFERENCES departments (id)
                        ON UPDATE CASCADE ON DELETE SET NULL,
    semester        VARCHAR(32)  NULL,          -- "Spring"/"Fall"/"Summer" or "1".."8"
    is_active       BOOLEAN      NOT NULL DEFAULT TRUE,
    created_at      TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
    updated_at      TIMESTAMPTZ  NOT NULL DEFAULT NOW(),

    CONSTRAINT uq_courses_code UNIQUE (code),
    CONSTRAINT ck_courses_code_nonempty CHECK (btrim(code) <> ''),
    CONSTRAINT ck_courses_name_nonempty CHECK (btrim(name) <> ''),
    CONSTRAINT ck_courses_credit_hours CHECK (credit_hours > 0 AND credit_hours <= 12),
    CONSTRAINT ck_courses_semester_nonempty CHECK (semester IS NULL OR btrim(semester) <> '')
);

CREATE TABLE course_type_tags (
    id              BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    code            VARCHAR(64)          NOT NULL,
    label           VARCHAR(120)         NOT NULL,  -- Excel "BS CS Core"
    category        course_type_category NOT NULL DEFAULT 'other',
    program_id      BIGINT               NULL REFERENCES programs (id)
                        ON UPDATE CASCADE ON DELETE SET NULL,

    CONSTRAINT uq_course_type_tags_code UNIQUE (code),
    CONSTRAINT uq_course_type_tags_label UNIQUE (label)
);

CREATE TABLE course_type_assignments (
    course_id           BIGINT NOT NULL REFERENCES courses (id)
                            ON UPDATE CASCADE ON DELETE CASCADE,
    course_type_tag_id  BIGINT NOT NULL REFERENCES course_type_tags (id)
                            ON UPDATE CASCADE ON DELETE RESTRICT,
    PRIMARY KEY (course_id, course_type_tag_id)
);

-- Atomic section identity; program depends on section, not on offering
CREATE TABLE sections (
    id              BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    code            VARCHAR(32)  NOT NULL,          -- BCS-6A
    program_id      BIGINT       NOT NULL REFERENCES programs (id)
                        ON UPDATE CASCADE ON DELETE RESTRICT,
    study_year      SMALLINT     NOT NULL,          -- 2,4,6,8 ...
    section_letter  CHAR(1)      NOT NULL,          -- A,B,C,D
    created_at      TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
    updated_at      TIMESTAMPTZ  NOT NULL DEFAULT NOW(),

    CONSTRAINT uq_sections_code UNIQUE (code),
    CONSTRAINT ck_sections_study_year CHECK (study_year BETWEEN 1 AND 16),
    CONSTRAINT ck_sections_letter CHECK (section_letter ~ '^[A-Z]$')
);

-- -----------------------------------------------------------------------------
-- Prerequisites & planning
-- -----------------------------------------------------------------------------

CREATE TABLE course_prerequisites (
    id                      BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    course_id               BIGINT NOT NULL REFERENCES courses (id)
                                ON UPDATE CASCADE ON DELETE CASCADE,
    prerequisite_course_id  BIGINT NOT NULL REFERENCES courses (id)
                                ON UPDATE CASCADE ON DELETE RESTRICT,
    created_at              TIMESTAMPTZ NOT NULL DEFAULT NOW(),

    CONSTRAINT uq_course_prerequisites UNIQUE (course_id, prerequisite_course_id),
    CONSTRAINT ck_course_prerequisites_not_self CHECK (course_id <> prerequisite_course_id)
);

CREATE TABLE course_prerequisite_programs (
    prerequisite_id BIGINT NOT NULL REFERENCES course_prerequisites (id)
                        ON UPDATE CASCADE ON DELETE CASCADE,
    program_id      BIGINT NOT NULL REFERENCES programs (id)
                        ON UPDATE CASCADE ON DELETE CASCADE,
    PRIMARY KEY (prerequisite_id, program_id)
);

CREATE TABLE planned_core_strengths (
    id                  BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    term_id             BIGINT NOT NULL REFERENCES terms (id)
                            ON UPDATE CASCADE ON DELETE CASCADE,
    course_id           BIGINT NOT NULL REFERENCES courses (id)
                            ON UPDATE CASCADE ON DELETE RESTRICT,
    expected_sections   INT    NOT NULL,
    created_at          TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at          TIMESTAMPTZ NOT NULL DEFAULT NOW(),

    CONSTRAINT uq_planned_core_strengths UNIQUE (term_id, course_id),
    CONSTRAINT ck_planned_core_expected_sections CHECK (expected_sections >= 0)
);

CREATE TABLE planned_core_strength_breakdowns (
    id                          BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    planned_core_strength_id    BIGINT NOT NULL REFERENCES planned_core_strengths (id)
                                    ON UPDATE CASCADE ON DELETE CASCADE,
    batch_id                    BIGINT NOT NULL REFERENCES batches (id)
                                    ON UPDATE CASCADE ON DELETE RESTRICT,
    section_count               INT    NOT NULL,

    CONSTRAINT uq_planned_core_breakdown UNIQUE (planned_core_strength_id, batch_id),
    CONSTRAINT ck_planned_core_section_count CHECK (section_count >= 0)
);

-- -----------------------------------------------------------------------------
-- Term offerings & teaching assignments (system of record)
-- -----------------------------------------------------------------------------

CREATE TABLE course_offerings (
    id                   BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    term_id              BIGINT         NOT NULL REFERENCES terms (id)
                             ON UPDATE CASCADE ON DELETE CASCADE,
    course_id            BIGINT         NOT NULL REFERENCES courses (id)
                             ON UPDATE CASCADE ON DELETE RESTRICT,
    section_id           BIGINT         NOT NULL REFERENCES sections (id)
                             ON UPDATE CASCADE ON DELETE RESTRICT,
    batch_id             BIGINT         NULL REFERENCES batches (id)
                             ON UPDATE CASCADE ON DELETE SET NULL,
    curriculum_slot_id   BIGINT         NULL REFERENCES curriculum_slots (id)
                             ON UPDATE CASCADE ON DELETE SET NULL,
    expected_students    INT            NULL,
    offering_group       offering_group NOT NULL DEFAULT 'regular',
    notes                TEXT           NULL,
    sort_order           INT            NOT NULL DEFAULT 0,
    created_at           TIMESTAMPTZ    NOT NULL DEFAULT NOW(),
    updated_at           TIMESTAMPTZ    NOT NULL DEFAULT NOW(),

    CONSTRAINT uq_course_offerings_term_course_section_group
        UNIQUE (term_id, course_id, section_id, offering_group),
    CONSTRAINT ck_course_offerings_expected_students
        CHECK (expected_students IS NULL OR expected_students >= 0)
);

CREATE TABLE teaching_assignments (
    id               BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    offering_id      BIGINT NOT NULL REFERENCES course_offerings (id)
                         ON UPDATE CASCADE ON DELETE CASCADE,
    assignee_id      BIGINT NOT NULL REFERENCES assignees (id)
                         ON UPDATE CASCADE ON DELETE RESTRICT,
    preference_rank  SMALLINT NOT NULL DEFAULT 1,
    created_at       TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at       TIMESTAMPTZ NOT NULL DEFAULT NOW(),

    CONSTRAINT uq_teaching_assignments_offering_rank
        UNIQUE (offering_id, preference_rank),
    CONSTRAINT ck_teaching_assignments_rank
        CHECK (preference_rank BETWEEN 1 AND 2)
);

-- Named Preference board snapshots (safe restore points)
CREATE TABLE preference_drafts (
    id           BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    term_id      BIGINT       NOT NULL REFERENCES terms (id)
                     ON UPDATE CASCADE ON DELETE CASCADE,
    name         VARCHAR(120) NOT NULL,
    payload      JSONB        NOT NULL DEFAULT '{}'::jsonb,
    created_at   TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
    updated_at   TIMESTAMPTZ  NOT NULL DEFAULT NOW(),

    CONSTRAINT uq_preference_drafts_term_name UNIQUE (term_id, name),
    CONSTRAINT ck_preference_drafts_name_nonempty CHECK (btrim(name) <> '')
);

CREATE INDEX ix_preference_drafts_term_id ON preference_drafts (term_id);

-- -----------------------------------------------------------------------------
-- Workload Rules Engine + Faculty Constraints (FWMS v2.2)
-- Extensible catalog: new rules are rows, not schema changes.
-- -----------------------------------------------------------------------------

CREATE TABLE workload_rule_definitions (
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
            'capacity', 'priority', 'assignment', 'eligibility', 'expertise', 'faculty'
        )),
    CONSTRAINT ck_workload_rule_definitions_value_type
        CHECK (value_type IN ('integer', 'boolean', 'decimal', 'text', 'json'))
);

CREATE TABLE workload_rule_values (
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
);

CREATE UNIQUE INDEX uq_workload_rule_values_scope
    ON workload_rule_values (rule_definition_id, scope_type, COALESCE(scope_id, 0));

CREATE INDEX ix_workload_rule_values_definition
    ON workload_rule_values (rule_definition_id);

CREATE TABLE faculty_constraint_overrides (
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
);

CREATE INDEX ix_faculty_constraint_overrides_faculty
    ON faculty_constraint_overrides (faculty_id);
CREATE INDEX ix_faculty_constraint_overrides_rule
    ON faculty_constraint_overrides (rule_definition_id);

-- -----------------------------------------------------------------------------
-- Historical electives (multi-year CS / SE / AI records; seed later)
-- -----------------------------------------------------------------------------

CREATE TABLE elective_offerings_history (
    id              BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    year            INT          NOT NULL,  -- batch / cohort year (e.g. Batch 22 → 2022)
    offering_year   INT          NOT NULL,  -- calendar year of the offering term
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
);

CREATE INDEX ix_elective_offerings_history_year
    ON elective_offerings_history (year);
CREATE INDEX ix_elective_offerings_history_season
    ON elective_offerings_history (season);
CREATE INDEX ix_elective_offerings_history_program
    ON elective_offerings_history (program_code);
CREATE INDEX ix_elective_offerings_history_year_season_program
    ON elective_offerings_history (year, season, program_code);

-- -----------------------------------------------------------------------------
-- Audit trail (important user / system actions)
-- -----------------------------------------------------------------------------

CREATE TABLE audit_logs (
    id              BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    occurred_at     TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
    action          VARCHAR(64)  NOT NULL,
    message         VARCHAR(500) NOT NULL,
    entity_type     VARCHAR(64)  NULL,
    entity_id       BIGINT       NULL,
    actor           VARCHAR(120) NOT NULL DEFAULT 'system',
    actor_ip        VARCHAR(64)  NULL,
    actor_label     VARCHAR(120) NULL,
    details         JSONB        NULL,

    CONSTRAINT ck_audit_logs_action_nonempty CHECK (btrim(action) <> ''),
    CONSTRAINT ck_audit_logs_message_nonempty CHECK (btrim(message) <> '')
);

-- At most one primary assignee per offering is already implied by
-- UNIQUE(offering_id, preference_rank) with rank=1.
-- Optional: ensure a primary exists via application rules / deferred trigger later.

-- -----------------------------------------------------------------------------
-- Indexes
-- -----------------------------------------------------------------------------

CREATE INDEX ix_audit_logs_occurred_at ON audit_logs (occurred_at DESC);
CREATE INDEX ix_audit_logs_action ON audit_logs (action);
CREATE INDEX ix_audit_logs_entity ON audit_logs (entity_type, entity_id);
CREATE INDEX ix_audit_logs_actor_ip ON audit_logs (actor_ip);
-- Foreign-key supporting indexes (PostgreSQL does not auto-index FK columns)
CREATE INDEX ix_programs_department_id ON programs (department_id);

CREATE INDEX ix_faculty_department_id ON faculty (department_id);
CREATE INDEX ix_faculty_rank_id ON faculty (rank_id);
CREATE INDEX ix_faculty_full_name ON faculty (full_name);

CREATE INDEX ix_assignees_kind ON assignees (kind);

CREATE INDEX ix_batches_program_id ON batches (program_id);

CREATE INDEX ix_faculty_roles_faculty_id ON faculty_roles (faculty_id);
CREATE INDEX ix_faculty_roles_role_type_id ON faculty_roles (role_type_id);
CREATE INDEX ix_faculty_roles_term_id ON faculty_roles (term_id);
CREATE INDEX ix_faculty_roles_batch_id ON faculty_roles (batch_id);

CREATE INDEX ix_batch_advisors_faculty_id ON batch_advisors (faculty_id);
CREATE INDEX ix_batch_advisors_batch_id ON batch_advisors (batch_id);
CREATE INDEX ix_batch_advisors_entry_year ON batch_advisors (entry_year);
CREATE INDEX ix_batch_advisors_program_code ON batch_advisors (program_code);

-- NULL-safe uniqueness for standing vs term-scoped / batch-scoped roles
CREATE UNIQUE INDEX uq_faculty_roles_standing
    ON faculty_roles (faculty_id, role_type_id)
    WHERE term_id IS NULL AND batch_id IS NULL;

CREATE UNIQUE INDEX uq_faculty_roles_term_scoped
    ON faculty_roles (faculty_id, role_type_id, term_id)
    WHERE term_id IS NOT NULL AND batch_id IS NULL;

CREATE UNIQUE INDEX uq_faculty_roles_batch_advisor
    ON faculty_roles (faculty_id, role_type_id, term_id, batch_id)
    WHERE batch_id IS NOT NULL;

CREATE INDEX ix_courses_name ON courses (name);
CREATE INDEX ix_courses_department_id ON courses (department_id);

CREATE INDEX ix_course_type_tags_program_id ON course_type_tags (program_id);
CREATE INDEX ix_course_type_tags_category ON course_type_tags (category);
CREATE INDEX ix_course_type_assignments_tag ON course_type_assignments (course_type_tag_id);

CREATE INDEX ix_sections_program_id ON sections (program_id);
CREATE INDEX ix_sections_study_year ON sections (study_year);

CREATE INDEX ix_course_prerequisites_course_id ON course_prerequisites (course_id);
CREATE INDEX ix_course_prerequisites_prereq_id ON course_prerequisites (prerequisite_course_id);
CREATE INDEX ix_course_prerequisite_programs_program_id
    ON course_prerequisite_programs (program_id);

CREATE INDEX ix_planned_core_strengths_term_id ON planned_core_strengths (term_id);
CREATE INDEX ix_planned_core_strengths_course_id ON planned_core_strengths (course_id);
CREATE INDEX ix_planned_core_breakdowns_batch_id ON planned_core_strength_breakdowns (batch_id);

CREATE INDEX ix_course_offerings_term_id ON course_offerings (term_id);
CREATE INDEX ix_course_offerings_course_id ON course_offerings (course_id);
CREATE INDEX ix_course_offerings_section_id ON course_offerings (section_id);
CREATE INDEX ix_course_offerings_batch_id ON course_offerings (batch_id);
CREATE INDEX ix_course_offerings_batch_sort ON course_offerings (batch_id, sort_order);
CREATE INDEX ix_course_offerings_curriculum_slot_id ON course_offerings (curriculum_slot_id);
CREATE INDEX ix_course_offerings_term_assignee_lookup
    ON course_offerings (term_id, course_id);

CREATE INDEX ix_teaching_assignments_offering_id ON teaching_assignments (offering_id);
CREATE INDEX ix_teaching_assignments_assignee_id ON teaching_assignments (assignee_id);
CREATE INDEX ix_teaching_assignments_primary
    ON teaching_assignments (assignee_id, offering_id)
    WHERE preference_rank = 1;

-- -----------------------------------------------------------------------------
-- 3NF-preserving reporting views (replace Excel Overall / Final)
-- -----------------------------------------------------------------------------

CREATE OR REPLACE VIEW v_offering_primary_assignment AS
SELECT
    o.id AS offering_id,
    o.term_id,
    o.course_id,
    o.section_id,
    o.batch_id,
    o.curriculum_slot_id,
    o.expected_students,
    o.offering_group,
    ta.id AS assignment_id,
    ta.assignee_id,
    ta.preference_rank
FROM course_offerings o
LEFT JOIN teaching_assignments ta
    ON ta.offering_id = o.id
   AND ta.preference_rank = 1;

CREATE OR REPLACE VIEW v_faculty_term_workload AS
SELECT
    t.id AS term_id,
    t.name AS term_name,
    f.id AS faculty_id,
    f.display_name,
    d.code AS department_code,
    fr.code AS rank_code,
    COUNT(o.id) AS offering_count,
    COALESCE(SUM(c.credit_hours), 0) AS total_credit_hours
FROM teaching_assignments ta
JOIN course_offerings o ON o.id = ta.offering_id
JOIN terms t ON t.id = o.term_id
JOIN courses c ON c.id = o.course_id
JOIN assignees a ON a.id = ta.assignee_id AND a.kind = 'faculty'
JOIN faculty f ON f.id = a.faculty_id
JOIN departments d ON d.id = f.department_id
JOIN faculty_ranks fr ON fr.id = f.rank_id
WHERE ta.preference_rank = 1
GROUP BY t.id, t.name, f.id, f.display_name, d.code, fr.code;

CREATE OR REPLACE VIEW v_workload_final AS
SELECT
    t.id AS term_id,
    f.id AS faculty_id,
    f.display_name AS faculty_name,
    fr.name AS rank_name,
    d.name AS department_name,
    c.code AS course_code,
    c.name AS course_name,
    c.credit_hours,
    s.code AS section_code,
    p.code AS program_code,
    o.expected_students,
    cs.label AS curriculum_slot,
    o.offering_group,
    ta.preference_rank
FROM teaching_assignments ta
JOIN course_offerings o ON o.id = ta.offering_id
JOIN terms t ON t.id = o.term_id
JOIN courses c ON c.id = o.course_id
JOIN sections s ON s.id = o.section_id
JOIN programs p ON p.id = s.program_id
JOIN assignees a ON a.id = ta.assignee_id
LEFT JOIN faculty f ON f.id = a.faculty_id
LEFT JOIN faculty_ranks fr ON fr.id = f.rank_id
LEFT JOIN departments d ON d.id = COALESCE(f.department_id, a.department_id)
LEFT JOIN curriculum_slots cs ON cs.id = o.curriculum_slot_id
WHERE ta.preference_rank = 1;

COMMIT;
