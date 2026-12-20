# app/services/

Application / domain services (use-cases).

Orchestrates repositories, enforces business rules (workload limits,
assignment uniqueness, term status, etc.).

No FastAPI imports here. Callable from API routers and later from scripts/tests.
