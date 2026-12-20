"""Persistence for the read-only Sections lookup."""

from sqlalchemy import select
from sqlalchemy.orm import joinedload

from app.models.catalog import Section
from app.repositories.base import BaseRepository


class SectionRepository(BaseRepository):
    def list(self, *, program_id: int | None = None) -> list[Section]:
        stmt = select(Section).options(joinedload(Section.program))
        if program_id is not None:
            stmt = stmt.where(Section.program_id == program_id)
        stmt = stmt.order_by(Section.code)
        return list(self.db.scalars(stmt).unique().all())
