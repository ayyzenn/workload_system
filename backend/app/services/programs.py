"""Program CRUD use-cases."""

from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

from app.core.exceptions import ConflictError, NotFoundError, ValidationAppError
from app.models.reference import Department, Program
from app.schemas.programs import (
    ProgramCreate,
    ProgramListResponse,
    ProgramRead,
    ProgramUpdate,
)
from app.services.audit import record_audit
from app.utils.catalog_order import catalog_code_rank_expr


def _to_read(program: Program) -> ProgramRead:
    dept = program.department
    return ProgramRead(
        id=program.id,
        code=program.code,
        name=program.name,
        department_id=program.department_id,
        department_code=dept.code if dept else None,
        department_name=dept.name if dept else None,
        created_at=program.created_at,
        updated_at=program.updated_at,
    )


class ProgramService:
    def __init__(self, db: Session) -> None:
        self.db = db

    def _get(self, program_id: int) -> Program:
        program = self.db.scalars(
            select(Program)
            .where(Program.id == program_id)
            .options(joinedload(Program.department))
        ).first()
        if program is None:
            raise NotFoundError("Program not found", details={"id": program_id})
        return program

    def _ensure_unique(
        self,
        *,
        code: str,
        name: str,
        exclude_id: int | None = None,
    ) -> None:
        code_stmt = select(Program).where(func.lower(Program.code) == code.casefold())
        name_stmt = select(Program).where(func.lower(Program.name) == name.casefold())
        if exclude_id is not None:
            code_stmt = code_stmt.where(Program.id != exclude_id)
            name_stmt = name_stmt.where(Program.id != exclude_id)
        if self.db.scalars(code_stmt).first():
            raise ConflictError("Program code already exists", details={"code": code})
        if self.db.scalars(name_stmt).first():
            raise ConflictError("Program name already exists", details={"name": name})

    def _ensure_department(self, department_id: int | None) -> None:
        if department_id is None:
            return
        if self.db.get(Department, department_id) is None:
            raise ValidationAppError(
                "Department not found",
                details={"department_id": department_id},
            )

    def list_programs(
        self,
        *,
        skip: int,
        limit: int,
        q: str | None = None,
    ) -> ProgramListResponse:
        stmt = select(Program).options(joinedload(Program.department))
        count_stmt = select(func.count()).select_from(Program)
        if q:
            pattern = f"%{q.strip()}%"
            filt = or_(Program.code.ilike(pattern), Program.name.ilike(pattern))
            stmt = stmt.where(filt)
            count_stmt = count_stmt.where(filt)
        total = int(self.db.scalar(count_stmt) or 0)
        items = list(
            self.db.scalars(
                stmt.order_by(
                    catalog_code_rank_expr(Program.code),
                    Program.code,
                    Program.name,
                )
                .offset(skip)
                .limit(limit)
            )
            .unique()
            .all()
        )
        return ProgramListResponse(
            items=[_to_read(item) for item in items],
            total=total,
            skip=skip,
            limit=limit,
        )

    def create_program(self, payload: ProgramCreate) -> ProgramRead:
        self._ensure_unique(code=payload.code, name=payload.name)
        self._ensure_department(payload.department_id)
        program = Program(
            code=payload.code,
            name=payload.name,
            department_id=payload.department_id,
        )
        self.db.add(program)
        self.db.flush()
        record_audit(
            self.db,
            action="program.created",
            message=f"Created program {payload.code}",
            entity_type="program",
            entity_id=program.id,
            details={"code": payload.code, "name": payload.name},
        )
        self.db.commit()
        return _to_read(self._get(program.id))

    def update_program(self, program_id: int, payload: ProgramUpdate) -> ProgramRead:
        program = self._get(program_id)
        self._ensure_unique(code=payload.code, name=payload.name, exclude_id=program_id)
        self._ensure_department(payload.department_id)
        program.code = payload.code
        program.name = payload.name
        program.department_id = payload.department_id
        record_audit(
            self.db,
            action="program.updated",
            message=f"Updated program {payload.code}",
            entity_type="program",
            entity_id=program.id,
            details={"code": payload.code, "name": payload.name},
        )
        self.db.commit()
        return _to_read(self._get(program_id))

    def delete_program(self, program_id: int) -> None:
        program = self._get(program_id)
        code = program.code
        try:
            self.db.delete(program)
            record_audit(
                self.db,
                action="program.deleted",
                message=f"Deleted program {code}",
                entity_type="program",
                entity_id=program_id,
                details={"code": code},
            )
            self.db.commit()
        except IntegrityError as exc:
            self.db.rollback()
            raise ConflictError(
                "Program is in use by batches or sections and cannot be deleted",
                details={"id": program_id},
            ) from exc
