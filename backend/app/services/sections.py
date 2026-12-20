"""Section CRUD use-cases."""

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import joinedload

from app.core.exceptions import ConflictError, NotFoundError, ValidationAppError
from app.models.catalog import Section
from app.models.reference import Program
from app.repositories.section import SectionRepository
from app.schemas.sections import (
    SectionCreate,
    SectionListResponse,
    SectionRead,
    SectionUpdate,
)
from app.services.audit import record_audit


def _to_read(section: Section) -> SectionRead:
    return SectionRead(
        id=section.id,
        code=section.code,
        program_id=section.program_id,
        study_year=section.study_year,
        section_letter=section.section_letter,
        program_code=section.program.code if section.program else None,
        program_name=section.program.name if section.program else None,
    )


class SectionService:
    def __init__(self, repo: SectionRepository) -> None:
        self.repo = repo

    def list_sections(self, *, program_id: int | None = None) -> SectionListResponse:
        items = self.repo.list(program_id=program_id)
        return SectionListResponse(items=[_to_read(item) for item in items])

    def _get(self, section_id: int) -> Section:
        section = self.repo.db.scalars(
            select(Section)
            .where(Section.id == section_id)
            .options(joinedload(Section.program))
        ).first()
        if section is None:
            raise NotFoundError("Section not found", details={"id": section_id})
        return section

    def _ensure_program(self, program_id: int) -> None:
        if self.repo.db.get(Program, program_id) is None:
            raise ValidationAppError(
                "Program not found",
                details={"program_id": program_id},
            )

    def _ensure_unique_code(self, code: str, *, exclude_id: int | None = None) -> None:
        stmt = select(Section).where(Section.code == code)
        if exclude_id is not None:
            stmt = stmt.where(Section.id != exclude_id)
        if self.repo.db.scalars(stmt).first():
            raise ConflictError("Section code already exists", details={"code": code})

    def create_section(self, payload: SectionCreate) -> SectionRead:
        self._ensure_program(payload.program_id)
        self._ensure_unique_code(payload.code)
        section = Section(
            code=payload.code,
            program_id=payload.program_id,
            study_year=payload.study_year,
            section_letter=payload.section_letter,
        )
        self.repo.db.add(section)
        self.repo.db.flush()
        record_audit(
            self.repo.db,
            action="section.created",
            message=f"Created section {payload.code}",
            entity_type="section",
            entity_id=section.id,
            details={"code": payload.code, "program_id": payload.program_id},
        )
        self.repo.db.commit()
        return _to_read(self._get(section.id))

    def update_section(self, section_id: int, payload: SectionUpdate) -> SectionRead:
        section = self._get(section_id)
        self._ensure_program(payload.program_id)
        self._ensure_unique_code(payload.code, exclude_id=section_id)
        section.code = payload.code
        section.program_id = payload.program_id
        section.study_year = payload.study_year
        section.section_letter = payload.section_letter
        record_audit(
            self.repo.db,
            action="section.updated",
            message=f"Updated section {payload.code}",
            entity_type="section",
            entity_id=section.id,
            details={"code": payload.code},
        )
        self.repo.db.commit()
        return _to_read(self._get(section_id))

    def delete_section(self, section_id: int) -> None:
        section = self._get(section_id)
        code = section.code
        try:
            self.repo.db.delete(section)
            record_audit(
                self.repo.db,
                action="section.deleted",
                message=f"Deleted section {code}",
                entity_type="section",
                entity_id=section_id,
                details={"code": code},
            )
            self.repo.db.commit()
        except IntegrityError as exc:
            self.repo.db.rollback()
            raise ConflictError(
                "Section is in use by offerings and cannot be deleted",
                details={"id": section_id},
            ) from exc
