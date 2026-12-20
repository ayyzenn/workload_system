# database/

PostgreSQL design artifacts. Not application runtime code.

| Path | Purpose |
|------|---------|
| `ER_DIAGRAM.txt` | Text ER diagram (entities, cardinality, 3NF notes) |
| `schema.sql` | Full DDL: tables, PKs, FKs, CHECKs, indexes, views |

Alembic migrations will live under `backend/alembic/` and should stay consistent with this schema.
