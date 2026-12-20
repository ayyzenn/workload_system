# FWMS — Project Architecture

Faculty Workload Management System monorepo.

## Stack

| Layer    | Technology        |
|----------|-------------------|
| Backend  | FastAPI           |
| ORM      | SQLAlchemy        |
| Database | PostgreSQL        |
| Frontend | React + Vite (TypeScript) |

## Design principles

1. **Modular by layer on the backend** — routers → services → repositories → models.
2. **Clear frontend folders** — pages, layouts, components, services, context, routes.
3. **Schema source of truth** — `database/schema.sql` is greenfield DDL.
   Existing databases are upgraded by `schema_patches.py` at API startup.
   Alembic revisions are dormant (see `backend/alembic/README.md`).

## Top-level tree

```text
fwms/
├── backend/                 # FastAPI (Dockerfile)
│   ├── app/
│   ├── alembic/             # dormant
│   └── requirements.txt
├── frontend/                # React + Vite; Docker image is nginx
├── database/schema.sql      # greenfield Postgres DDL
├── docker/db.Dockerfile
├── docker-compose.yml       # db + backend + frontend
├── backup/                  # runtime dumps (gitignored JSON)
├── uploads/
├── exports/
├── ARCHITECTURE.md
└── README.md
```

---

## `database/`

| Item | Role |
|------|------|
| `ER_DIAGRAM.txt` | Text ER + cardinality |
| `schema.sql` | Tables, keys, constraints, indexes, views |

---

## `docs/`

| Folder | Role |
|--------|------|
| `decisions/` | Architecture Decision Records |
| `domain/` | Glossary / workbook business-rule notes |

---

## `backend/`

### Folder roles

| Folder | Responsibility | Must not contain |
|--------|----------------|------------------|
| `api/` | Routes, status codes, dependency injection | Business rules, raw SQLAlchemy queries |
| `core/` | Settings, errors, constants | Domain workflows |
| `db/` | Connection/session/metadata | Feature logic |
| `models/` | Table mappings | Pydantic / HTTP |
| `schemas/` | Request/response validation | ORM sessions |
| `repositories/` | Persistence access | HTTP concerns |
| `services/` | Use-cases / invariants | FastAPI imports |
| `utils/` | Generic pure helpers | DB sessions |
| `alembic/` | Historical revisions (not applied at runtime) | API handlers |

**Request flow:**  
`Router → Schema → Service → Repository → Model/DB`

Install dependencies from `backend/`:

```bash
pip install -r requirements.txt
```

---

## `frontend/`

| Folder | Responsibility |
|--------|----------------|
| `components/` | Reusable UI primitives |
| `layouts/` | App chrome (shell, header, sidebar) |
| `pages/` | Route-level screens |
| `hooks/` | Shared React hooks |
| `services/` | HTTP client + FastAPI resource modules |
| `context/` | Theme and app providers |
| `routes/` | React Router + nav config |
| `styles/` | Global CSS tokens / resets |

Preference **named drafts** (`SaveDraftDialog`, `LoadDraftDialog`, draft hooks) are
implemented but not mounted on PreferencesPage. Backend `/preferences/drafts`
remains live. The supported UI is portable JSON import/export.

---

## `docker/`, `uploads/`, `exports/`, `backup/`

Compose (`docker-compose.yml`) runs three services:

| Service | Image / build | Host port | Role |
|---------|---------------|-----------|------|
| `db` | `docker/db.Dockerfile` | none (internal) | PostgreSQL. First boot applies `database/schema.sql`. |
| `backend` | `backend/Dockerfile` | **8001 → 8000** | FastAPI. On start, `schema_patches.py` upgrades existing volumes. |
| `frontend` | `frontend/Dockerfile` | **8086 → 80** | nginx static UI. `/api` is proxied to the backend (same-origin). |

Local `python run.py` is a separate path: Vite **8085** + API **8000**. Compose uses 8086/8001 so both can run together.

**Browser → UI:** `http://host:8086` (Docker) or `:8085` (local).  
**UI → API:** Docker uses relative `/api` (nginx → `backend:8000`). Local Vite talks to `VITE_API_BASE_URL` or LAN-rewritten `:8000`.  
**Persistence:** Postgres volume `postgres_data`; host binds `backup/`, `uploads/`, `exports/` into the API container.

Schema today: greenfield DDL is `database/schema.sql`; existing databases get additive patches at API startup. Alembic files exist but are not part of Compose or `setup.sh` (see `backend/alembic/README.md`).

| Path | Role |
|------|------|
| `docker-compose.yml` | db + API + UI |
| `docker/db.Dockerfile` | Postgres image |
| `backend/Dockerfile` | API image |
| `frontend/Dockerfile` | nginx UI image |
| `uploads/` | Runtime import files (contents gitignored) |
| `exports/` | Generated workload files (contents gitignored) |
| `backup/` | Server-side settings/preferences dumps (JSON/Excel gitignored) |
