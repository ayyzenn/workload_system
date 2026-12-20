# app/api/

HTTP interface. No business logic here.

| Path | Purpose |
|------|---------|
| `deps/` | Shared FastAPI dependencies (DB session, auth, pagination) |
| `v1/` | Versioned public API |
| `v1/routers/` | Route modules grouped by domain |
| `v1/router.py` | Aggregates v1 routers (added when features start) |
