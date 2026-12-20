# app/core/

Cross-cutting application concerns.

| Module | Purpose |
|--------|---------|
| `config.py` | Settings from environment; production rejects default DB credentials |
| `security.py` | Admin Bearer token for destructive system operations |
| `exceptions.py` | Domain/HTTP exception types |

Keep this package free of SQLAlchemy queries and route handlers.
