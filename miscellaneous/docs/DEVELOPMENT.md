# Development

Everything runs in Docker. You need Docker with Compose v2. Python and Node are
only needed for the optional hot-reload frontend below.

## Run the stack

```bash
docker compose -f docker-compose.dev.yml up -d --build
```

| What | Where |
| --- | --- |
| App | <http://localhost:8086> |
| API docs | <http://localhost:8001/docs> (this machine only) |
| PostgreSQL | `localhost:5433`, user/password/db `fwms` unless set in `.env` |
| Backups | `./miscellaneous/storage/backup/{settings,preferences}/` |

After changing code, run the same command again: `--build` rebuilds only what
changed.

```bash
docker compose -f docker-compose.dev.yml logs -f backend   # follow API logs
docker compose -f docker-compose.dev.yml down              # stop
docker compose -f docker-compose.dev.yml down -v           # stop and wipe the database
```

Without a `.env` the backend runs with `APP_ENV=development`, which skips the
strong-password and admin-token checks. To run the same checks as the server,
set `FWMS_APP_ENV=production` and real secrets in `.env` (see
[CONFIGURATION.md](./CONFIGURATION.md)).

### Colleagues on the same network

Colleagues on the same network can open `http://<your-LAN-IP>:8086`. The UI
calls `/api` on the address the browser opened, and nginx proxies that to the
backend, so only port 8086 needs to be reachable. If your firewall blocks it,
see `miscellaneous/scripts/allow_lan_fwms.sh`.

### Hot-reload frontend (optional)

With the dev stack running:

```bash
cd frontend
npm ci
npm run dev        # http://localhost:8085, proxies /api to localhost:8001
```

## Tests

```bash
./miscellaneous/scripts/test.sh                            # all backend tests
./miscellaneous/scripts/test.sh tests/test_admin_auth.py   # any pytest arguments
```

The script runs pytest in a throwaway container from the dev backend image,
with `./backend` mounted. Build the image first with
`docker compose -f docker-compose.dev.yml build backend`.

The frontend has no unit tests. Check it with a typecheck and a build:

```bash
cd frontend && npm ci && npx tsc -b && npm run build
```

## Schema changes

- `miscellaneous/database/schema.sql` is the full schema for a **new**
  database. It is baked into the `fwms-db` image and runs only when the volume
  is empty.
- Existing databases are upgraded when the backend starts, by
  `backend/app/db/schema_patches.py`. Patches must be additive and must not
  delete rows.

Change both: add the patch for existing databases, and update `schema.sql` so
new databases start with the same schema. Alembic revisions under
`backend/alembic/` are historical and are not run (see its README).

## Release

```bash
docker login                               # once, as ayyzenn
./miscellaneous/scripts/publish.sh         # build + push ayyzenn/fwms-*:latest
```

Then update the server as described in [DEPLOYMENT.md](./DEPLOYMENT.md).

## Clean up

```bash
./miscellaneous/scripts/clean.sh           # node_modules, dist, __pycache__
./miscellaneous/scripts/clean.sh --docker  # also the dev database volume and dev images
```

Neither command deletes `.env` or the backups in `./miscellaneous/storage/`.
