# backend/

FastAPI + SQLAlchemy service for FWMS.

## Run

The backend runs in Docker with the rest of the stack (see
`miscellaneous/docs/DEVELOPMENT.md`):

```bash
docker compose -f docker-compose.dev.yml up -d --build
```

Docs: http://127.0.0.1:8001/docs

The image entrypoint (`docker-entrypoint.sh`) creates the backup folders under
`FWMS_BACKUP_DIR` and then runs uvicorn as the owner of that folder. The schema
for a new database comes from `miscellaneous/database/schema.sql` (baked into
the `fwms-db` image). Existing databases are patched at startup by
`app/db/schema_patches.py`.

Tests: `./miscellaneous/scripts/test.sh` from the repo root.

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
Compose (`docker-compose.server.yml`) requires `POSTGRES_USER`,
`POSTGRES_PASSWORD`, `POSTGRES_DB` and `FWMS_ADMIN_TOKEN` explicitly.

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

## Excel import

Insert-only workbook import (never overwrites existing rows):
`POST /api/v1/imports/excel`.

## Workload generate / export

Derives Overall + Final from primary assignments (Excel logic), then exports:

```bash
# JSON preview
curl "http://127.0.0.1:8001/api/v1/workload/generate?term_id=1" | jq .

# Excel (Final + Overall sheets)
curl -OJ "http://127.0.0.1:8001/api/v1/workload/export/excel?term_id=1"

# PDF (Final then Overall, landscape)
curl -OJ "http://127.0.0.1:8001/api/v1/workload/export/pdf?term_id=1"
```

## Layout

```text
api/ → schemas/ → services/ → repositories/ → models/ + db/
             ↘ core/
```
