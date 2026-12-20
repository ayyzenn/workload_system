# requirements/

| File | Purpose |
|------|---------|
| `base.txt` | Runtime deps (FastAPI, SQLAlchemy, psycopg, …) |
| `dev.txt` | Test extras (`pytest`, `httpx`) |

Install from `backend/`:

```bash
pip install -r requirements.txt
pip install -r requirements/dev.txt   # optional, for pytest
```
