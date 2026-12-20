"""Batch CRUD use-cases."""

from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, contains_eager, joinedload

from app.core.exceptions import ConflictError, NotFoundError, ValidationAppError
from app.models.people import Batch
from app.models.reference import Program
from app.schemas.batches import (
    BatchCreate,
    BatchListResponse,
    BatchRead,
    BatchUpdate,
)
from app.services.audit import record_audit
from app.utils.catalog_order import catalog_code_rank_expr


def _to_read(batch: Batch) -> BatchRead:
    program = batch.program
    return BatchRead(
        id=batch.id,
        entry_year=batch.entry_year,
        program_id=batch.program_id,
        label=batch.label,
        program_code=program.code if program else None,
        program_name=program.name if program else None,
        created_at=batch.created_at,
        updated_at=batch.updated_at,
    )


class BatchService:
    def __init__(self, db: Session) -> None:
        self.db = db

    def _get(self, batch_id: int) -> Batch:
        batch = self.db.scalars(
            select(Batch)
            .where(Batch.id == batch_id)
            .options(joinedload(Batch.program))
        ).first()
        if batch is None:
            raise NotFoundError("Batch not found", details={"id": batch_id})
        return batch

    def _ensure_program(self, program_id: int) -> Program:
        program = self.db.get(Program, program_id)
        if program is None:
            raise ValidationAppError(
                "Program not found",
                details={"program_id": program_id},
            )
        return program

    def _ensure_unique(
        self,
        *,
        entry_year: int,
        program_id: int,
        label: str,
        exclude_id: int | None = None,
    ) -> None:
        year_stmt = select(Batch).where(
            Batch.entry_year == entry_year,
            Batch.program_id == program_id,
        )
        label_stmt = select(Batch).where(func.lower(Batch.label) == label.casefold())
        if exclude_id is not None:
            year_stmt = year_stmt.where(Batch.id != exclude_id)
            label_stmt = label_stmt.where(Batch.id != exclude_id)
        if self.db.scalars(year_stmt).first():
            raise ConflictError(
                "A batch already exists for this year and program",
                details={"entry_year": entry_year, "program_id": program_id},
            )
        if self.db.scalars(label_stmt).first():
            raise ConflictError("Batch label already exists", details={"label": label})

    def list_batches(
        self,
        *,
        skip: int,
        limit: int,
        q: str | None = None,
        program_id: int | None = None,
        entry_year: int | None = None,
    ) -> BatchListResponse:
        stmt = (
            select(Batch)
            .outerjoin(Batch.program)
            .options(contains_eager(Batch.program))
        )
        count_stmt = select(func.count()).select_from(Batch)
        if program_id is not None:
            stmt = stmt.where(Batch.program_id == program_id)
            count_stmt = count_stmt.where(Batch.program_id == program_id)
        if entry_year is not None:
            stmt = stmt.where(Batch.entry_year == entry_year)
            count_stmt = count_stmt.where(Batch.entry_year == entry_year)
        if q:
            pattern = f"%{q.strip()}%"
            filt = or_(Batch.label.ilike(pattern))
            stmt = stmt.where(filt)
            count_stmt = count_stmt.where(filt)
        total = int(self.db.scalar(count_stmt) or 0)
        items = list(
            self.db.scalars(
                stmt.order_by(
                    Batch.entry_year.desc(),
                    catalog_code_rank_expr(Program.code),
                    Program.code,
                    Batch.label,
                )
                .offset(skip)
                .limit(limit)
            )
            .unique()
            .all()
        )
        return BatchListResponse(
            items=[_to_read(item) for item in items],
            total=total,
            skip=skip,
            limit=limit,
        )

    def create_batch(self, payload: BatchCreate) -> BatchRead:
        self._ensure_program(payload.program_id)
        self._ensure_unique(
            entry_year=payload.entry_year,
            program_id=payload.program_id,
            label=payload.label,
        )
        batch = Batch(
            entry_year=payload.entry_year,
            program_id=payload.program_id,
            label=payload.label,
        )
        self.db.add(batch)
        self.db.flush()
        record_audit(
            self.db,
            action="batch.created",
            message=f"Created batch {payload.label}",
            entity_type="batch",
            entity_id=batch.id,
            details={
                "label": payload.label,
                "entry_year": payload.entry_year,
                "program_id": payload.program_id,
            },
        )
        self.db.commit()
        return _to_read(self._get(batch.id))

    def update_batch(self, batch_id: int, payload: BatchUpdate) -> BatchRead:
        batch = self._get(batch_id)
        self._ensure_program(payload.program_id)
        self._ensure_unique(
            entry_year=payload.entry_year,
            program_id=payload.program_id,
            label=payload.label,
            exclude_id=batch_id,
        )
        batch.entry_year = payload.entry_year
        batch.program_id = payload.program_id
        batch.label = payload.label
        record_audit(
            self.db,
            action="batch.updated",
            message=f"Updated batch {payload.label}",
            entity_type="batch",
            entity_id=batch.id,
            details={"label": payload.label},
        )
        self.db.commit()
        return _to_read(self._get(batch_id))

    def delete_batch(self, batch_id: int) -> None:
        batch = self._get(batch_id)
        label = batch.label
        try:
            self.db.delete(batch)
            record_audit(
                self.db,
                action="batch.deleted",
                message=f"Deleted batch {label}",
                entity_type="batch",
                entity_id=batch_id,
                details={"label": label},
            )
            self.db.commit()
        except IntegrityError as exc:
            self.db.rollback()
            raise ConflictError(
                "Batch is in use by offerings and cannot be deleted",
                details={"id": batch_id},
            ) from exc
