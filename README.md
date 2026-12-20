# FWMS — Faculty Workload Management System

I built this monorepo to manage faculty teaching workload: catalog, offerings,
preferences, assignments, and planning. Backend is FastAPI + SQLAlchemy on
PostgreSQL; frontend is React 19 + Vite.

For folder layout and layering rules, see [ARCHITECTURE.md](./ARCHITECTURE.md).
Schema lives under [`database/`](./database/).

---

## Prerequisites

| Tool | Notes |
|------|--------|
| Python | 3.11+ (I run 3.14) |
| Node.js | 20+ |
| PostgreSQL | 14+ (I use 18 on Arch) |
| Arch Linux | `pacman` / `systemctl` below |

Python packages live in the **repo-root** venv (`venv/`), not `backend/.venv`.

---

## Ports (Docker vs local)

| | Frontend (GUI) | API | API docs |
|---|---|---|---|
| **Local (`python run.py`)** | http://127.0.0.1:8085 | http://127.0.0.1:8000 | http://127.0.0.1:8000/docs |
| **Docker** | http://127.0.0.1:8086 | http://127.0.0.1:8001 | http://127.0.0.1:8001/docs |

Local GUI uses **8085**; Docker GUI uses **8086** so both can run at once.
APIs stay on **8000** (local) and **8001** (Docker).

---

## Docker (recommended)

Run the whole system in isolated containers (frontend, backend, postgres):

```bash
docker compose up --build -d
```

Docker Compose runs the backend with `APP_ENV=production` and **does not
provide default database credentials**. Create a gitignored project-root
`.env` (see `.env.example`) before the first `up`:

```env
POSTGRES_USER=replace-me-with-a-db-username
POSTGRES_PASSWORD=replace-me-with-a-strong-db-password
POSTGRES_DB=fwms
FWMS_ADMIN_TOKEN=replace-me-with-output-of-secrets-token-urlsafe-32
```

Generate secrets with `python -c "import secrets; print(secrets.token_urlsafe(32))"`.
Do not reuse `FWMS_ADMIN_TOKEN` as `POSTGRES_PASSWORD`. Do not commit `.env`.

`POSTGRES_*` are applied by PostgreSQL **only when the data volume is first
created**. Changing them later does not rotate an existing `postgres_data`
volume.

Services (host ports):

| Service | URL |
|---|---|
| Frontend | http://127.0.0.1:8086 |
| API (direct) | http://127.0.0.1:8001 |
| API docs | http://127.0.0.1:8001/docs |

**LAN demo (colleagues on the same Wi‑Fi):** open only the frontend URL on your
machine’s LAN IP — e.g. `http://192.168.x.x:8086`. The UI talks to `/api` on
that same host; nginx proxies to the backend. They do **not** need to open
port 8001 in the browser. Still open the firewall for **8086** (and 8001 if
you want direct API docs). For Docker-only LAN, set:

```bash
FWMS_FE_PORT=8086 FWMS_API_PORT=8001 ./scripts/allow_lan_fwms.sh --enable
```

Useful commands:

```bash
docker compose logs -f
docker compose down
docker compose down -v   # also remove postgres volume/data
```

Notes:
- Set `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_DB`, and
  `FWMS_ADMIN_TOKEN` before `docker compose up` (host environment or a
  gitignored project-root `.env`). Compose interpolates them into the Postgres
  container and into backend `DATABASE_URL`. Missing `POSTGRES_*` values fail
  at Compose interpolation; a default/weak DB password also fails backend
  startup. `APP_ENV=production` has no `fwms:fwms` fallback.
- `FWMS_ADMIN_TOKEN` is a separate administrative API secret. The backend
  **will not start** if it is missing or weak.
  Generate values with `python -c "import secrets; print(secrets.token_urlsafe(32))"`.
  Do not put secrets in frontend source or Docker image build args.
- `database/schema.sql` is applied automatically on first DB boot. Later additive
  schema changes are applied at API startup by `schema_patches.py`. Alembic is
  not part of the Docker or local startup path.
- Persistent data uses Docker volumes/bind mounts:
  - Postgres data volume
  - `backup/`, `uploads/`, `exports/` bind-mounted into backend container
- Docker frontend is built **without** baking `localhost:8000` into the JS
  bundle (same-origin `/api` via nginx). Rebuild after pulling this change:
  `docker compose up --build -d`
---

## Fresh machine (local, non-docker)

```bash
cd /path/to/work_load
chmod +x setup.sh
./setup.sh
```

`setup.sh` installs system packages (unless `--skip-system`), creates `venv/`,
installs Python + npm deps, prepares PostgreSQL (`fwms` role/db), applies
`database/schema.sql`, and offers to open the LAN firewall ports.

Useful flags:

```bash
./setup.sh --skip-system     # packages already installed
./setup.sh --skip-db         # DB already set up
./setup.sh --skip-firewall   # I'll handle ufw myself
./setup.sh --yes             # non-interactive defaults
```

Then:

```bash
source venv/bin/activate
python run.py
```

| Service  | On this machine | Same Wi-Fi colleague |
|----------|-----------------|----------------------|
| Frontend | http://127.0.0.1:8085 | http://YOUR_LAN_IP:8085 |
| API      | http://127.0.0.1:8000 | http://YOUR_LAN_IP:8000 |
| API docs | http://127.0.0.1:8000/docs | http://YOUR_LAN_IP:8000/docs |

Ctrl+C stops both processes.

```bash
python run.py --no-browser
python run.py --backend-only
python run.py --frontend-only
python run.py --dev              # hot reload (solo coding)
python run.py --skip-build       # reuse frontend/dist in multi-user mode
```

### Data

The database is the source of truth. Startup does **not** insert catalog data.
On a clean install, restore with **Settings → Import all** from your backup export.
**Export all** runs immediately. Import asks you to confirm because it replaces
data. **Reset all** wipes the entire database (catalog, faculty, preferences,
workload, audit, …) and, like Courses → Delete all, requires the administrator
token from `FWMS_ADMIN_TOKEN`; the UI does not store it.

---

## Sharing on the same Wi-Fi

`run.py` and Vite bind to `0.0.0.0`, so the UI/API listen on the LAN interface.
Postgres stays on **localhost only** — I do not open `5432` to the network.

`python run.py` starts in **multi-user mode** by default (one frontend build,
`vite preview`, API without reload) so concurrent browsers stay usable.
For solo coding with hot reload: `python run.py --dev`.

1. Find my IP:

```bash
ip -4 addr show scope global
# or: hostname -I
```

2. Open or close HTTP ports on the host firewall (not Postgres):

```bash
./scripts/allow_lan_fwms.sh              # interactive: Enable / Disable
./scripts/allow_lan_fwms.sh --enable     # allow 8000 + 8085
./scripts/allow_lan_fwms.sh --disable    # remove those app-port rules only
```

On this Arch box I use **ufw**. The script detects `firewalld` / `ufw` /
`nftables` and opens or removes **8000** (API) + **8085** (frontend GUI). Needs sudo.
It never wipes the whole firewall — only FWMS app ports.

3. Start the app and tell a colleague:

```bash
python run.py
```

```text
http://192.168.x.x:8085
```

(use whatever IP `ip addr` showed). They must be on the same LAN; guest Wi-Fi
with client isolation will block this.

If the browser loads the UI but API calls fail, check that firewall ports are
open (`./scripts/allow_lan_fwms.sh --enable`) and they used your LAN IP (not
`localhost`). Guest Wi‑Fi with client isolation will block this.

---

## Environment

```bash
cp backend/.env.example backend/.env
cp frontend/.env.example frontend/.env   # if missing
```

Typical `backend/.env` (local `python run.py` only; `fwms:fwms` is rejected
when `APP_ENV=production`):

```env
APP_NAME=FWMS
APP_ENV=development
API_PREFIX=/api/v1
DATABASE_URL=postgresql+psycopg://fwms:fwms@localhost:5432/fwms
CORS_ORIGINS=http://localhost:8085,http://127.0.0.1:8085
# Destructive admin operations (Settings reset/import/export, Courses
# "Delete all") require this Bearer token. Generate with:
#   python -c "import secrets; print(secrets.token_urlsafe(32))"
# Leave unset in development to keep those endpoints closed (401).
# Docker / APP_ENV=production will not start without a strong value.
FWMS_ADMIN_TOKEN=
```

In every environment the API also accepts private LAN origins via regex (so a
colleague at `http://192.168.x.x:8085` works without editing CORS every time).
Do not set `CORS_ORIGINS=*`.

**Docker:** copy `.env.example` to a gitignored project-root `.env` and set
`POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_DB`, and `FWMS_ADMIN_TOKEN`.
The UI uses same-origin `/api` (nginx → backend). Colleagues only
open `http://YOUR_LAN_IP:8086` — no localhost API URL is baked into the build.

**`python run.py`:** frontend `.env` points at `http://127.0.0.1:8000`. When
someone opens the UI via your LAN IP, the client rewrites that to
`http://YOUR_LAN_IP:8000` automatically.

---

## Testing

Backend (from `backend/`, repo-root `venv/`):

```bash
pip install -r requirements/dev.txt
pytest
```

There is no frontend unit-test runner (no Vitest/Jest). Typecheck and production build:

```bash
cd frontend
npx tsc -b
npm run build
```

`npm run lint` (`eslint .`) still reports pre-existing issues in unrelated files.

---

## Manual DB notes (Arch)

If I skip `setup.sh` DB steps:

```bash
sudo pacman -S postgresql
sudo -u postgres initdb -D /var/lib/postgres/data   # first time
sudo systemctl enable --now postgresql
sudo -u postgres psql -c "CREATE USER fwms WITH PASSWORD 'fwms';"
sudo -u postgres psql -c "CREATE DATABASE fwms OWNER fwms;"
sudo -u postgres psql -d fwms -c "CREATE EXTENSION IF NOT EXISTS pgcrypto;"
```

Connection URL (local development only): `postgresql+psycopg://fwms:fwms@localhost:5432/fwms`

Docker / `APP_ENV=production` must not use these defaults. Set `POSTGRES_USER`,
`POSTGRES_PASSWORD`, and `POSTGRES_DB` instead.

---

## Audit note (LAN)

Audit rows store the client LAN IP (`actor_ip`). Audit shows the IP alone.
Legacy auto labels like `LAN-{server-ip}` are ignored.

---

## Useful paths

| Path | Purpose |
|------|---------|
| `setup.sh` | One-shot Arch setup |
| `run.py` | Start API + Vite |
| `scripts/allow_lan_fwms.sh` | Enable/disable 8000/8085 on the host firewall |
| `backup/` | Runtime dumps; JSON/Excel gitignored (see `backup/README.md`) |
| `backup/settings/` | Full system export JSON (Settings → Export all), including audit |
| `backup/preferences/` | Preferences board / draft / offerings Excel exports |
| `ARCHITECTURE.md` | Folder responsibilities |
| `database/schema.sql` | Authoritative greenfield DDL |
| `backend/app/db/schema_patches.py` | Startup upgrades for existing databases |
| `backend/alembic/README.md` | Why Alembic is unused at runtime |

---

## Troubleshooting (Arch)

| Problem | Fix |
|---------|-----|
| Colleague can't connect | Same Wi-Fi? `./scripts/allow_lan_fwms.sh --enable`? AP isolation off? |
| `ufw` / sudo prompts | Run the firewall script in a real terminal with sudo |
| `psql: command not found` | `sudo pacman -S postgresql` |
| Wrong venv | `source venv/bin/activate` from repo root |
| Local auth fails for `fwms` | Prefer `-h localhost` or adjust `pg_hba.conf` |
| Port already in use | Stop the other process, or `python run.py --api-port … --fe-port …` |
