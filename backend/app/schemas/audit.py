"""Schemas for audit trail API."""

from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.common import PaginatedResponse


class AuditLogRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    occurred_at: datetime
    action: str
    message: str
    entity_type: str | None = None
    entity_id: int | None = None
    actor: str
    actor_ip: str | None = None
    actor_label: str | None = None
    details: dict[str, Any] | None = None


class AuditLogListResponse(PaginatedResponse[AuditLogRead]):
    pass


class AuditLogCreate(BaseModel):
    """Internal create shape (not exposed as a public write API)."""

    action: str = Field(..., min_length=1, max_length=64)
    message: str = Field(..., min_length=1, max_length=500)
    entity_type: str | None = Field(default=None, max_length=64)
    entity_id: int | None = None
    actor: str = Field(default="system", max_length=120)
    actor_ip: str | None = Field(default=None, max_length=64)
    actor_label: str | None = Field(default=None, max_length=120)
    details: dict[str, Any] | None = None
