"""Audit trail API."""

from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import get_db, pagination_params
from app.schemas.audit import AuditLogListResponse
from app.services.audit import AuditService

router = APIRouter(prefix="/audit", tags=["audit"])


@router.get("", response_model=AuditLogListResponse)
def list_audit_logs(
    pagination: Annotated[tuple[int, int], Depends(pagination_params)],
    q: str | None = Query(None, max_length=120),
    action: str | None = Query(None, max_length=64),
    db: Session = Depends(get_db),
) -> AuditLogListResponse:
    """Newest-first audit trail of important FWMS actions."""
    skip, limit = pagination
    return AuditService(db).list_logs(
        skip=skip,
        limit=limit,
        q=q,
        action=action,
    )
