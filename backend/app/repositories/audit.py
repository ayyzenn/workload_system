"""Audit log persistence."""

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.models.audit import AuditLog
from app.repositories.base import BaseRepository


class AuditRepository(BaseRepository):
    def __init__(self, db: Session) -> None:
        super().__init__(db)

    def list(
        self,
        *,
        skip: int,
        limit: int,
        q: str | None = None,
        action: str | None = None,
    ) -> tuple[list[AuditLog], int]:
        stmt = select(AuditLog)
        count_stmt = select(func.count()).select_from(AuditLog)

        if action:
            stmt = stmt.where(AuditLog.action == action)
            count_stmt = count_stmt.where(AuditLog.action == action)

        if q:
            pattern = f"%{q.strip()}%"
            filter_expr = or_(
                AuditLog.message.ilike(pattern),
                AuditLog.action.ilike(pattern),
                AuditLog.entity_type.ilike(pattern),
                AuditLog.actor.ilike(pattern),
                AuditLog.actor_ip.ilike(pattern),
                AuditLog.actor_label.ilike(pattern),
            )
            stmt = stmt.where(filter_expr)
            count_stmt = count_stmt.where(filter_expr)

        total = int(self.db.scalar(count_stmt) or 0)
        items = list(
            self.db.scalars(
                stmt.order_by(AuditLog.occurred_at.desc(), AuditLog.id.desc())
                .offset(skip)
                .limit(limit)
            ).all()
        )
        return items, total
