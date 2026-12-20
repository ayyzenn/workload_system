# FWMS: project architecture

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
3. **Schema source of truth**: `miscellaneous/database/schema.sql` is greenfield DDL.
   Existing databases are upgraded by `schema_patches.py` at API startup.
   Alembic revisions are dormant (see `backend/alembic/README.md`).

## Top-level tree

```text
fwms/
├── backend/                     # FastAPI (Dockerfile, docker-entrypoint.sh)
│   ├── app/
│   ├── tests/
│   ├── alembic/                 # dormant
│   └── requirements.txt
├── frontend/                    # React + Vite; Docker image is nginx
├── docker-compose.dev.yml       # db + backend + frontend, built from source
├── docker-compose.server.yml    # same services, published images
├── miscellaneous/
│   ├── database/                # schema.sql, ER diagram, fwms-db Dockerfile
│   ├── docs/
│   ├── scripts/                 # publish, test, clean, LAN firewall
│   ├── samples/                 # reference workbooks
│   ├── storage/backup/          # dev backups (gitignored)
│   └── .env.example
└── README.md
```

---

## Containers

| Service | Image | Host port | Role |
|---------|-------|-----------|------|
| `db` | `fwms-db` (`miscellaneous/database/Dockerfile`) | dev only: `127.0.0.1:5433` | PostgreSQL 16. An empty volume gets `schema.sql`. |
| `backend` | `fwms-backend` (`backend/Dockerfile`) | dev only: `127.0.0.1:8001` | FastAPI on uvicorn. On start, `schema_patches.py` upgrades the database. |
| `frontend` | `fwms-frontend` (`frontend/Dockerfile`) | `8086` | nginx: serves the built UI and proxies `/api` and `/health` to `backend:8000`. |

**Browser → UI:** `http://host:8086`.
**UI → API:** relative `/api` on the same origin; nginx proxies it, and does not
buffer the live-sync event stream.
**Persistence:** the database lives in a Docker volume. Backups are written to
`FWMS_BACKUP_DIR` (`/var/lib/fwms/backup`), a bind mount of
`./miscellaneous/storage/backup` (dev) or `./storage/backup` (server). The
backend drops to the owner of that folder, so files stay editable on the host.

**Exports:**

| Export | Where it goes |
|--------|---------------|
| Settings → Export all | Saved in `backup/settings/` on the server, then downloaded to the browser |
| Preferences board / draft JSON | Saved in `backup/preferences/` on the server, then downloaded to the browser |
| Every Excel export | Downloaded to the browser only |

---

## `miscellaneous/database/`

| Item | Role |
|------|------|
| `ER_DIAGRAM.txt` | Text ER + cardinality |
| `schema.sql` | Tables, keys, constraints, indexes, views |
| `Dockerfile` | Bakes `schema.sql` into the `fwms-db` image |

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
