# app/db/

SQLAlchemy engine, session factory, and declarative base.

| Future modules | Purpose |
|----------------|---------|
| `base.py` | Declarative Base / metadata |
| `session.py` | Engine + SessionLocal + `get_db` generator |
| `init_db.py` | Optional bootstrap helpers |

Does not contain business queries (those go in `repositories/`).
