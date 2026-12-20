"""Audit trail recording and listing."""

from __future__ import annotations

from typing import Any

from sqlalchemy.orm import Session

from app.core.request_context import get_client_identity, is_generic_client_label
from app.models.audit import AuditLog
from app.repositories.audit import AuditRepository
from app.schemas.audit import AuditLogListResponse, AuditLogRead


class AuditService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.repo = AuditRepository(db)

    def record(
        self,
        *,
        action: str,
        message: str,
        entity_type: str | None = None,
        entity_id: int | None = None,
        actor: str | None = None,
        actor_ip: str | None = None,
        actor_label: str | None = None,
        details: dict[str, Any] | None = None,
        commit: bool = False,
    ) -> AuditLog:
        """
        Append an audit row.

        When ``commit`` is False, the caller is expected to commit the shared
        session (same transaction as the business mutation).

        Client IP / device label are taken from the request context unless
        explicitly overridden.
        """
        identity = get_client_identity()
        resolved_ip = (actor_ip if actor_ip is not None else identity.ip) or None
        if actor_label is not None:
            resolved_label = actor_label or None
        else:
            raw_label = identity.label
            resolved_label = (
                None if is_generic_client_label(raw_label) else raw_label
            )
        if actor is not None and actor.strip():
            resolved_actor = actor.strip()[:120]
        else:
            resolved_actor = identity.display_actor()

        entry = AuditLog(
            action=action.strip()[:64],
            message=message.strip()[:500],
            entity_type=entity_type,
            entity_id=entity_id,
            actor=resolved_actor or "system",
            actor_ip=(resolved_ip.strip()[:64] if resolved_ip else None),
            actor_label=(resolved_label.strip()[:120] if resolved_label else None),
            details=details,
        )
        self.repo.create(entry)
        if commit:
            self.repo.commit()
        return entry

    def list_logs(
        self,
        *,
        skip: int,
        limit: int,
        q: str | None = None,
        action: str | None = None,
    ) -> AuditLogListResponse:
        items, total = self.repo.list(
            skip=skip,
            limit=limit,
            q=q,
            action=action,
        )
        return AuditLogListResponse(
            items=[AuditLogRead.model_validate(item) for item in items],
            total=total,
            skip=skip,
            limit=limit,
        )


def record_audit(
    db: Session,
    *,
    action: str,
    message: str,
    entity_type: str | None = None,
    entity_id: int | None = None,
    actor: str | None = None,
    actor_ip: str | None = None,
    actor_label: str | None = None,
    details: dict[str, Any] | None = None,
    commit: bool = False,
) -> AuditLog:
    """Convenience wrapper used from services and routers."""
    return AuditService(db).record(
        action=action,
        message=message,
        entity_type=entity_type,
        entity_id=entity_id,
        actor=actor,
        actor_ip=actor_ip,
        actor_label=actor_label,
        details=details,
        commit=commit,
    )
