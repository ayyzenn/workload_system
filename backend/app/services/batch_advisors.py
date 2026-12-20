"""Batch advisor assignment use-cases."""

from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.core.exceptions import ConflictError, NotFoundError, ValidationAppError
from app.models.people import Batch, BatchAdvisor, Faculty
from app.models.reference import Program
from app.schemas.batch_advisors import (
    BatchAdvisorCreate,
    BatchAdvisorListResponse,
    BatchAdvisorRead,
    BatchAdvisorUpdate,
)
from app.services.audit import record_audit
from app.services.batch_advisors_excel import export_batch_advisors_excel
from app.utils.catalog_order import catalog_code_rank_expr, normalize_catalog_code


def _batch_label(*, entry_year: int, program_code: str, batch: Batch | None) -> str:
    if batch is not None and batch.label:
        return batch.label
    short = str(entry_year)[-2:]
    return f"Batch {short} ({program_code})"


def _to_read(row: BatchAdvisor) -> BatchAdvisorRead:
    faculty = row.faculty
    department = faculty.department if faculty else None
    rank = faculty.rank if faculty else None
    program_code = normalize_catalog_code(row.program_code) or row.program_code
    return BatchAdvisorRead(
        id=row.id,
        faculty_id=row.faculty_id,
        faculty_name=faculty.display_name if faculty else "",
        faculty_full_name=faculty.full_name if faculty else "",
        designation=rank.name if rank else None,
        department_id=faculty.department_id if faculty else None,
        department_code=department.code if department else None,
        department_name=department.name if department else None,
        batch_id=row.batch_id,
        batch_label=_batch_label(
            entry_year=row.entry_year,
            program_code=program_code,
            batch=row.batch,
        ),
        entry_year=row.entry_year,
        program_code=program_code,
        notes=row.notes,
        created_at=row.created_at,
        updated_at=row.updated_at,
    )


class BatchAdvisorService:
    def __init__(self, db: Session) -> None:
        self.db = db

    def _load(self, advisor_id: int) -> BatchAdvisor:
        row = self.db.scalars(
            select(BatchAdvisor)
            .where(BatchAdvisor.id == advisor_id)
            .options(
                selectinload(BatchAdvisor.faculty).selectinload(Faculty.department),
                selectinload(BatchAdvisor.faculty).selectinload(Faculty.rank),
                selectinload(BatchAdvisor.batch),
            )
        ).first()
        if row is None:
            raise NotFoundError(
                "Batch advisor assignment not found",
                details={"id": advisor_id},
            )
        return row

    def _get_faculty(self, faculty_id: int) -> Faculty:
        faculty = self.db.scalars(
            select(Faculty)
            .where(Faculty.id == faculty_id)
            .options(
                selectinload(Faculty.department),
                selectinload(Faculty.rank),
            )
        ).first()
        if faculty is None:
            raise ValidationAppError(
                "Faculty not found",
                details={"faculty_id": faculty_id},
            )
        return faculty

    def _resolve_target(
        self,
        *,
        batch_id: int | None,
        entry_year: int | None,
        program_code: str | None,
    ) -> tuple[int | None, int, str, Batch | None]:
        if batch_id is not None:
            batch = self.db.scalars(
                select(Batch)
                .where(Batch.id == batch_id)
                .options(selectinload(Batch.program))
            ).first()
            if batch is None:
                raise ValidationAppError(
                    "Batch not found",
                    details={"batch_id": batch_id},
                )
            code = normalize_catalog_code(
                batch.program.code if batch.program else None
            )
            if not code:
                raise ValidationAppError(
                    "Batch program has no code",
                    details={"batch_id": batch_id},
                )
            return batch.id, batch.entry_year, code, batch

        assert entry_year is not None and program_code
        code = normalize_catalog_code(program_code) or program_code.strip().upper()
        program = self.db.scalars(
            select(Program).where(func.upper(Program.code) == code)
        ).first()
        batch = None
        if program is not None:
            batch = self.db.scalars(
                select(Batch).where(
                    Batch.entry_year == entry_year,
                    Batch.program_id == program.id,
                )
            ).first()
        return (
            batch.id if batch else None,
            entry_year,
            code,
            batch,
        )

    def _ensure_unique(
        self,
        *,
        entry_year: int,
        program_code: str,
        batch_id: int | None,
        exclude_id: int | None = None,
    ) -> None:
        year_stmt = select(BatchAdvisor).where(
            BatchAdvisor.entry_year == entry_year,
            func.upper(BatchAdvisor.program_code) == program_code.upper(),
        )
        if exclude_id is not None:
            year_stmt = year_stmt.where(BatchAdvisor.id != exclude_id)
        conflict = self.db.scalars(year_stmt).first()
        if conflict is not None:
            raise ConflictError(
                "This batch already has a primary advisor",
                details={
                    "entry_year": entry_year,
                    "program_code": program_code,
                    "existing_id": conflict.id,
                    "existing_faculty_id": conflict.faculty_id,
                },
            )

        if batch_id is not None:
            batch_stmt = select(BatchAdvisor).where(BatchAdvisor.batch_id == batch_id)
            if exclude_id is not None:
                batch_stmt = batch_stmt.where(BatchAdvisor.id != exclude_id)
            batch_conflict = self.db.scalars(batch_stmt).first()
            if batch_conflict is not None:
                raise ConflictError(
                    "This batch already has a primary advisor",
                    details={
                        "batch_id": batch_id,
                        "existing_id": batch_conflict.id,
                        "existing_faculty_id": batch_conflict.faculty_id,
                    },
                )

    def list_advisors(
        self,
        *,
        skip: int,
        limit: int,
        program_code: str | None = None,
        entry_year: int | None = None,
        q: str | None = None,
    ) -> BatchAdvisorListResponse:
        stmt = select(BatchAdvisor).options(
            selectinload(BatchAdvisor.faculty).selectinload(Faculty.department),
            selectinload(BatchAdvisor.faculty).selectinload(Faculty.rank),
            selectinload(BatchAdvisor.batch),
        )
        count_stmt = select(func.count()).select_from(BatchAdvisor)

        if program_code:
            code = normalize_catalog_code(program_code) or program_code.strip().upper()
            stmt = stmt.where(func.upper(BatchAdvisor.program_code) == code)
            count_stmt = count_stmt.where(
                func.upper(BatchAdvisor.program_code) == code
            )
        if entry_year is not None:
            stmt = stmt.where(BatchAdvisor.entry_year == entry_year)
            count_stmt = count_stmt.where(BatchAdvisor.entry_year == entry_year)
        if q:
            needle = f"%{q.strip()}%"
            stmt = stmt.join(BatchAdvisor.faculty).where(
                Faculty.display_name.ilike(needle)
                | Faculty.full_name.ilike(needle)
            )
            count_stmt = count_stmt.join(BatchAdvisor.faculty).where(
                Faculty.display_name.ilike(needle)
                | Faculty.full_name.ilike(needle)
            )

        total = int(self.db.scalar(count_stmt) or 0)
        items = list(
            self.db.scalars(
                stmt.order_by(
                    BatchAdvisor.entry_year.desc(),
                    catalog_code_rank_expr(BatchAdvisor.program_code),
                    BatchAdvisor.program_code,
                    BatchAdvisor.id,
                )
                .offset(skip)
                .limit(limit)
            ).all()
        )
        return BatchAdvisorListResponse(
            items=[_to_read(item) for item in items],
            total=total,
            skip=skip,
            limit=limit,
        )

    def export_excel(
        self,
        *,
        program_code: str | None = None,
        entry_year: int | None = None,
        q: str | None = None,
    ) -> tuple[bytes, int]:
        """Export all matching advisors (no pagination). Returns (xlsx, row_count)."""
        result = self.list_advisors(
            skip=0,
            limit=10_000,
            program_code=program_code,
            entry_year=entry_year,
            q=q,
        )
        content = export_batch_advisors_excel(list(result.items))
        return content, len(result.items)

    def get_advisor(self, advisor_id: int) -> BatchAdvisorRead:
        return _to_read(self._load(advisor_id))

    def create_advisor(self, payload: BatchAdvisorCreate) -> BatchAdvisorRead:
        faculty = self._get_faculty(payload.faculty_id)
        batch_id, entry_year, program_code, _batch = self._resolve_target(
            batch_id=payload.batch_id,
            entry_year=payload.entry_year,
            program_code=payload.program_code,
        )
        self._ensure_unique(
            entry_year=entry_year,
            program_code=program_code,
            batch_id=batch_id,
        )
        row = BatchAdvisor(
            faculty_id=faculty.id,
            batch_id=batch_id,
            entry_year=entry_year,
            program_code=program_code,
            notes=payload.notes,
        )
        self.db.add(row)
        self.db.flush()
        record_audit(
            self.db,
            action="batch_advisor.create",
            message=f"Assigned {_batch_label(entry_year=entry_year, program_code=program_code, batch=_batch)} to {faculty.display_name}",
            entity_type="batch_advisor",
            entity_id=row.id,
            details={
                "faculty_id": faculty.id,
                "batch_id": batch_id,
                "entry_year": entry_year,
                "program_code": program_code,
            },
            commit=False,
        )
        self.db.commit()
        return _to_read(self._load(row.id))

    def update_advisor(
        self, advisor_id: int, payload: BatchAdvisorUpdate
    ) -> BatchAdvisorRead:
        row = self._load(advisor_id)
        faculty = self._get_faculty(payload.faculty_id)
        batch_id, entry_year, program_code, _batch = self._resolve_target(
            batch_id=payload.batch_id,
            entry_year=payload.entry_year,
            program_code=payload.program_code,
        )
        self._ensure_unique(
            entry_year=entry_year,
            program_code=program_code,
            batch_id=batch_id,
            exclude_id=advisor_id,
        )
        row.faculty_id = faculty.id
        row.batch_id = batch_id
        row.entry_year = entry_year
        row.program_code = program_code
        row.notes = payload.notes
        self.db.flush()
        record_audit(
            self.db,
            action="batch_advisor.update",
            message=f"Updated advisor assignment for {_batch_label(entry_year=entry_year, program_code=program_code, batch=_batch)}",
            entity_type="batch_advisor",
            entity_id=row.id,
            details={
                "faculty_id": faculty.id,
                "batch_id": batch_id,
                "entry_year": entry_year,
                "program_code": program_code,
            },
            commit=False,
        )
        self.db.commit()
        return _to_read(self._load(advisor_id))

    def delete_advisor(self, advisor_id: int) -> None:
        row = self._load(advisor_id)
        label = _batch_label(
            entry_year=row.entry_year,
            program_code=row.program_code,
            batch=row.batch,
        )
        self.db.delete(row)
        record_audit(
            self.db,
            action="batch_advisor.delete",
            message=f"Removed advisor assignment for {label}",
            entity_type="batch_advisor",
            entity_id=advisor_id,
            details={
                "faculty_id": row.faculty_id,
                "entry_year": row.entry_year,
                "program_code": row.program_code,
            },
            commit=False,
        )
        self.db.commit()
