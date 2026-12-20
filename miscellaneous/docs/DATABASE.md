# Database Design — Workload Rules + Faculty Constraints (FWMS v2.2)

Canonical DDL: [`miscellaneous/database/schema.sql`](../database/schema.sql).  
ORM: [`backend/app/models/workload_rules.py`](../backend/app/models/workload_rules.py).  
Alembic: revision `20260724_0001`.  
Runtime bootstrap for existing DBs: [`backend/app/db/schema_patches.py`](../backend/app/db/schema_patches.py).

## Architecture

Two layers, **one catalog**. Institutional policy and per-faculty constraint codes share `workload_rule_definitions`. Faculty-specific differences are **overrides only** — not a second fixed-column schema.

| Layer | Tables | Responsibility |
|-------|--------|----------------|
| Workload Rules | `workload_rule_definitions`, `workload_rule_values` | What policies exist + scoped defaults (global / rank / department / term / program) |
| Faculty Constraints | `faculty_constraint_overrides` | Per-faculty overrides of allowlisted rule codes; effective set resolved at read time |

**Hard rule:** application services must not embed numeric/boolean policy defaults. Defaults live in `workload_rule_definitions.default_value` and scoped `workload_rule_values`. Prefer **TEXT + CHECK** for `category` / `value_type` / scope (avoid brittle PG enum migrations).

## Resolution order

For faculty `F` and rule code `C` in optional term `T` (Constraints Engine):

1. Faculty override for `(F, C)` if present → source `faculty_override`
2. Term-scoped rule value (`scope=term`, `scope_id=T`) → `term`
3. Department-scoped rule value (`F.department_id`) → `department`
4. Rank-scoped rule value (`F.rank_id`) → `rank`
5. Program-scoped rule value (when `program_id` is passed to the shared resolver) → `program`
6. Global rule value → `global`
7. Definition `default_value` → `definition_default`

Shared helper: `resolve_rule_value` in `backend/app/services/rule_resolution.py` (scopes 2–7; no override).  
`FacultyConstraintService.get_effective` applies step 1, then calls the resolver.

Each effective entry exposes `{ code, value, source, … }` with `source` one of:
`faculty_override | term | department | rank | program | global | definition_default`.

## Tables

### `workload_rule_definitions` (catalog)

| Column | Notes |
|--------|--------|
| `id` | PK (identity) |
| `code` | Unique slug |
| `name`, `description` | Labels |
| `category` | CHECK: `capacity` / `priority` / `assignment` / `eligibility` / `expertise` / `faculty` |
| `value_type` | CHECK: `integer` / `boolean` / `decimal` / `text` / `json` |
| `unit` | Optional |
| `default_value` | JSONB |
| `validation` | JSONB (`min` / `max` / `enum` / `required`) |
| `allowed_scopes` | JSONB array of scopes that may set values |
| `allow_faculty_override` | If false, Constraints API rejects overrides |
| `is_system` | Seeded; cannot delete via API |
| `is_active`, `sort_order` | |
| `created_at`, `updated_at` | Timestamp mixin |

### `workload_rule_values` (scoped policy)

| Column | Notes |
|--------|--------|
| `rule_definition_id` | FK → definitions ON DELETE CASCADE |
| `scope_type` | `global` / `department` / `rank` / `term` / `program` |
| `scope_id` | NULL for global; required otherwise |
| Typed value cols | `value_integer`, `value_boolean`, `value_decimal`, `value_text`, `value_json` |
| UNIQUE | `(rule_definition_id, scope_type, COALESCE(scope_id, 0))` |
| CHECK | Exactly one typed value column set |

### `faculty_constraint_overrides` (per-faculty)

| Column | Notes |
|--------|--------|
| `faculty_id` | FK → `faculty` ON DELETE CASCADE |
| `rule_definition_id` | FK → definitions ON DELETE CASCADE |
| Typed value cols | Same pattern as rule values |
| UNIQUE | `(faculty_id, rule_definition_id)` |
| CHECK | Exactly one typed value column set |

Only rows that **override** policy are stored. Absence ⇒ inherit from rules.

## Seeded system codes

### Institutional / assignment (Workload Rules)

| code | type | category | faculty override? |
|------|------|----------|-------------------|
| `max_credit_hours` | integer | capacity | yes |
| `max_courses` | integer | capacity | yes |
| `director_priority` | boolean | priority | no |
| `hod_priority` | boolean | priority | no |
| `preferred_expertise` | boolean | expertise | no |
| `permanent_pairing_allowed` | boolean | assignment | no |
| `visiting_faculty_allowed` | boolean | eligibility | no |
| `max_instructors_per_course` | integer | assignment | no |

### Faculty constraint codes (Constraints Engine consumes these)

| code | type | default | notes |
|------|------|---------|--------|
| `max_credit_hours` | integer | from definition | shared with rules |
| `max_courses` | integer | from definition | shared; rank-scoped values for hod/director/lab |
| `available_for_labs` | boolean | true | |
| `available_for_lectures` | boolean | true | |
| `can_supervise_projects` | boolean | true | |
| `teaching_status` | text | `"active"` | enum: `active`, `on_leave`, `inactive`, `visiting` |
| `faculty_active` | boolean | true | mirrors roster availability |

Rank-scoped `max_courses` values (hod/director → 2, lab_instructor → 4) live as
**rule values** in the database, not Python constants at runtime.

Allowlist for override APIs: `FACULTY_CONSTRAINT_CODES` in `backend/app/services/rule_values.py`.

## Legacy column policy

Existing `faculty.max_courses`, `is_active`, `on_leave` remain for Preferences / Teachers UI.

- Constraints Engine is the **canonical** API for limits/flags going forward.
- On override write (and after delete, re-resolve) for `max_courses` / `faculty_active` / `teaching_status`, sync legacy columns so existing screens keep working.
- Do not introduce new hardcoded ranges in services; validate against definition `validation` JSON from DB.
- Deprecation / drop of legacy columns is a **later** migration (documented only; not in this milestone).

## Migration dual-path

| Path | Role |
|------|------|
| `miscellaneous/database/schema.sql` | **Authoritative** greenfield DDL (baked into the `fwms-db` image, runs on an empty volume) |
| `schema_patches.ensure_schema_patches` | **Authoritative** upgrade path for existing volumes (runs on every API start). Additive DDL only; must not silently delete rows. |
| Alembic (`backend/alembic/`) | Dormant. Not applied in Docker or at API startup. Kept as history; do not `alembic upgrade` in production. |

A full cutover to Alembic is a later project: baseline revision matching `schema.sql`, stamp existing databases, then retire `schema_patches.py`. Until then, do not treat Alembic as live.

## Live workload vs rules engine

Teaching-load **runtime** (Preferences badges, Workload generate) reads **`faculty.max_courses`**. The Teachers form is the operational editor.

The Workload Rules Engine (`workload_rule_definitions` / `workload_rule_values` / `faculty_constraint_overrides`) is a **policy catalog + API** with no frontend. It supplies:

- default `max_courses` when creating faculty (`default_max_courses_for_rank`)
- optional per-faculty overrides that **sync back** to `faculty.max_courses`

It is not a second live calculator. Do not delete the APIs; do not switch Preferences/Workload to resolve rules on every request until a dedicated UI exists.

## ER (logical)

```text
workload_rule_definitions 1──* workload_rule_values
workload_rule_definitions 1──* faculty_constraint_overrides
faculty 1──* faculty_constraint_overrides
```
