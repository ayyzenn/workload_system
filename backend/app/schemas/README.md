# app/schemas/

Pydantic models for API validation and serialization.

Mirror domain modules under `models/` / `services/` where practical:

- request DTOs (`*Create`, `*Update`)
- response DTOs (`*Read`, list envelopes)
- shared primitives (pagination, error bodies)

Keep ORM models out of this package.
