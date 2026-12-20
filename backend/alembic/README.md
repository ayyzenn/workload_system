# Alembic — dormant

Alembic is **not** the runtime schema path for FWMS.

| Path | Role |
|------|------|
| `miscellaneous/database/schema.sql` | Authoritative greenfield DDL (baked into the `fwms-db` image) |
| `backend/app/db/schema_patches.py` | Additive upgrades on every API startup for existing volumes |
| `backend/alembic/` | Historical / unused revision files. Do not `alembic upgrade` in production. |

Heads were linearized so the graph is not forked (`20260728_0004` follows `20260725_0004`). Do not rewrite older revisions.

A future cutover to Alembic would need a baseline revision matching `schema.sql`, an `alembic_version` stamp plan, and retirement of `schema_patches.py`. That work is not done.
