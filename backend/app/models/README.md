# app/models/

SQLAlchemy ORM mappings for `miscellaneous/database/schema.sql`.

| Module | Contents |
|--------|----------|
| `enums.py` | PG enum mirrors (`term_season`, `assignee_kind`, …) |
| `mixins.py` | `TimestampMixin` |
| `reference.py` | departments, programs, ranks, role types, slots, terms |
| `people.py` | faculty, assignees, batches, faculty_roles, batch_advisors |
| `catalog.py` | courses, type tags/assignments, sections |
| `planning.py` | prerequisites, planned core strengths |
| `offerings.py` | course_offerings, teaching_assignments |

Views (`v_*`) are not ORM models — query them with raw SQL or later view mappings if needed.

No APIs / CRUD in this package.
