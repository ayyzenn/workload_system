# backend/

FastAPI + SQLAlchemy service for FWMS.

## Run

```bash
source /home/ayyzenn/Desktop/uni/work_load/venv/bin/activate
cd /home/ayyzenn/Desktop/uni/work_load/backend
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

Docs: http://127.0.0.1:8000/docs

## Apply schema (once)

```bash
psql -U fwms -d fwms -h localhost -f /home/ayyzenn/Desktop/uni/work_load/database/schema.sql
```

## API map

All under `/api/v1`. Layering: **router → schema → service → repository → model**.

| Resource | Path | DB mapping |
|----------|------|------------|
| Departments | `/departments` | `departments` |
| Teachers | `/teachers` | `faculty` + `assignees` |
| Batch Advisors | `/batch-advisors` | `batch_advisors` |
| Courses | `/courses` | `courses` |
| Preferences | `/preferences` | `course_offerings` + primary `teaching_assignments` |
| Workload | `/workload` | `teaching_assignments` (+ `/workload/summary`) |

### Common CRUD

Each of the five resources supports:

- `GET /` — list (pagination `skip`/`limit` + filters)
- `GET /{id}` — get one
- `POST /` — create (`201`)
- `PUT /{id}` — full update
- `DELETE /{id}` — delete (`204`)

Errors: `{ "code", "message", "details?" }` (`401`, `404`, `409`, `422`, …).

### Administrative operations

`POST /system/reset` and `DELETE /courses` require
`Authorization: Bearer <FWMS_ADMIN_TOKEN>` (environment variable; never
hardcoded). Export and import do not. Ordinary catalog/workload CRUD is
unchanged.

| Method | Path | Purpose |
|--------|------|---------|
| `POST` | `/system/export` | Full database backup to `backup/settings/` (includes `audit_logs`) |
| `POST` | `/system/import` | Restore from a backup payload (restores `audit_logs` when present) |
| `POST` | `/system/reset` | Full wipe of all application tables (catalog, faculty, preferences, workload, audit, …). Requires `confirm=RESET_ALL_DATA` and admin token |
| `DELETE` | `/courses` | Delete every catalog course (admin token) |

Production (`APP_ENV` other than development/dev/local) refuses to start if
`FWMS_ADMIN_TOKEN` is missing or obviously weak, or if `DATABASE_URL` uses
missing or default development database credentials (`fwms:fwms`). Docker
Compose requires `POSTGRES_USER`, `POSTGRES_PASSWORD`, and `POSTGRES_DB`
explicitly; it does not default them.

### Preferences notes

- Optional `assignee_id` sets/clears primary preference (`preference_rank = 1`).
- Unique per `(term_id, course_id, section_id)`.
- Needs existing `terms`, `courses`, `sections` (and optional batch/slot/assignee).

### Workload notes

- CRUD rows are teaching assignments (`offering_id`, `assignee_id`, `preference_rank` 1–2).
- Extra read: `GET /workload/summary?term_id=` — faculty offering count + total credits.

### Delete guards

| Resource | Blocked when |
|----------|----------------|
| Department | Faculty or programs still reference it |
| Teacher | Teaching assignments exist |
| Course | Offerings or prerequisites exist |
| Preference | Cascades assignments (allowed) |
| Workload assignment | Always deletable |

## Seed helpers (testing)

```bash
psql -U fwms -d fwms -h localhost <<'SQL'
INSERT INTO departments (code, name) VALUES ('CS', 'Computer Science')
ON CONFLICT (code) DO NOTHING;
INSERT INTO faculty_ranks (code, name, sort_order)
VALUES ('asst_prof', 'Assistant Professor', 30)
ON CONFLICT (code) DO NOTHING;
INSERT INTO terms (name, season, year, status)
VALUES ('Spring 2026', 'spring', 2026, 'draft')
ON CONFLICT (name) DO NOTHING;
INSERT INTO programs (code, name)
VALUES ('CS', 'Computer Science')
ON CONFLICT (code) DO NOTHING;
INSERT INTO sections (code, program_id, study_year, section_letter)
SELECT 'BCS-6A', id, 6, 'A' FROM programs WHERE code = 'CS'
ON CONFLICT (code) DO NOTHING;
SQL
```

## Excel import

Insert-only workbook import (never overwrites existing rows).

```bash
pip install openpyxl python-multipart reportlab   # once, in project venv
python scripts/import_workbook.py --file ../working_spring2026.xlsx \
  --term-name "Spring 2026" --season spring --year 2026 --dry-run
```

API: `POST /api/v1/imports/excel`

See `scripts/README.md` for details.

## Workload generate / export

Derives Overall + Final from primary assignments (Excel logic), then exports:

```bash
# JSON preview
curl "http://127.0.0.1:8000/api/v1/workload/generate?term_id=1" | jq .

# Excel (Final + Overall sheets)
curl -OJ "http://127.0.0.1:8000/api/v1/workload/export/excel?term_id=1"

# PDF (Final then Overall, landscape)
curl -OJ "http://127.0.0.1:8000/api/v1/workload/export/pdf?term_id=1"
```

## Layout

```text
api/ → schemas/ → services/ → repositories/ → models/ + db/
             ↘ core/
```
