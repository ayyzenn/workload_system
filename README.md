# FWMS: Faculty Workload Management System

FWMS plans a department's teaching workload for each term. It covers the course
catalog, faculty, course offerings and the faculty preferences for them, the
assignment of faculty to offerings, and workload checks against the
department's rules.

Designed and built by [ayyzenn](https://github.com/ayyzenn).

## Features

- **Catalog.** Departments, programs, batches, sections, courses and course
  types, imported from or exported to Excel.
- **Faculty.** Teachers with ranks, workload rules and per-teacher constraints.
- **Preferences board.** Offerings per term, faculty preferences, assignments,
  load status per teacher, and named drafts.
- **Workload.** Per-teacher load against the rules, unassigned courses,
  electives and batch advisors, each exported to Excel.
- **Live sync.** Several colleagues can edit at once: other open browsers
  refresh when data changes.
- **Audit log.** Every change, with the client's LAN IP.
- **Backups.** Settings → Export all and the Preferences JSON exports are kept
  on the server and also downloaded to your browser.

## Tech stack

| Layer | Technology |
| --- | --- |
| Backend | Python 3.14, FastAPI, SQLAlchemy, openpyxl |
| Frontend | React 19, TypeScript, Vite |
| Data | PostgreSQL 16 |
| Runtime | Docker Compose, nginx, uvicorn |

## Quick start

Requires Docker with Compose v2.

```bash
git clone <this repository> fwms && cd fwms
docker compose -f docker-compose.dev.yml up -d --build
```

Open <http://localhost:8086> and sign in with the `FWMS_LOGIN_USERNAME` /
`FWMS_LOGIN_PASSWORD` from your `.env` (`admin` / `admin@123` if you have no
`.env`). API docs are at <http://localhost:8001/docs>.

The dev stack runs without a `.env`. To set your own values, copy
`miscellaneous/.env.example` to `.env` first.

A new database is empty. To load data, use **Settings → Import all** with a
backup file.

## How code reaches the server

```text
 source code  --(docker-compose.dev.yml)-->  local test at localhost:8086
      |
      '--(miscellaneous/scripts/publish.sh)-->  Docker Hub: ayyzenn/fwms-*:latest
                                                    |
          server: docker-compose.server.yml  <------'  docker compose pull && up -d
```

| File | Used on | What it does |
| --- | --- | --- |
| `docker-compose.dev.yml` | your machine | Builds every image from this source and runs the full stack. |
| `docker-compose.server.yml` | the server | Pulls the published images from Docker Hub and runs them. Builds nothing. |

Images: `ayyzenn/fwms-db` (PostgreSQL with the schema baked in),
`ayyzenn/fwms-backend` and `ayyzenn/fwms-frontend`.

## Project layout

```text
backend/                     FastAPI API (app/, tests/)
frontend/                    React app and the nginx config that serves it
docker-compose.dev.yml       local stack, built from source
docker-compose.server.yml    server stack, pulls published images
miscellaneous/
  docs/                      documentation (see below)
  scripts/                   publish, test, clean, LAN firewall
  database/                  schema.sql, ER diagram, and the fwms-db image
  samples/                   reference workbooks and schemes of study
  .env.example               configuration template
  storage/                   local backups written by the dev stack (not committed)
```

## Documentation

| Guide | For |
| --- | --- |
| [Development](miscellaneous/docs/DEVELOPMENT.md) | Running locally, tests, schema changes, releasing |
| [Deployment](miscellaneous/docs/DEPLOYMENT.md) | Server install, updates, backups |
| [Configuration](miscellaneous/docs/CONFIGURATION.md) | Every `.env` setting explained |
| [Architecture](miscellaneous/docs/ARCHITECTURE.md) | How the containers, backend and frontend fit together |
| [Database](miscellaneous/docs/DATABASE.md) | Schema design notes |

## Author

**ayyzenn**: design, development and deployment.
