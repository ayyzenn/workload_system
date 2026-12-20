# database/

PostgreSQL design files, and the image that applies them.

| Path | Purpose |
|------|---------|
| `schema.sql` | Full DDL: tables, PKs, FKs, CHECKs, indexes, views |
| `ER_DIAGRAM.txt` | Text ER diagram (entities, cardinality, 3NF notes) |
| `Dockerfile` | Builds `fwms-db`: `postgres:16-alpine` with `schema.sql` baked in |

`schema.sql` runs only when the database volume is empty (first start). Changes
after that are applied by the backend at startup in
`backend/app/db/schema_patches.py`, so an existing database is never re-created.

Baking the schema into an image means the server needs only its compose file
and `.env`: nothing from this repository.
