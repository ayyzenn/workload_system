"""Persistence for departments."""

from sqlalchemy import func, select

from app.models.people import Faculty
from app.models.reference import Department, Program
from app.repositories.base import BaseRepository
from app.utils.catalog_order import catalog_code_rank_expr


class DepartmentRepository(BaseRepository):
    def get_by_id(self, department_id: int) -> Department | None:
        return self.db.get(Department, department_id)

    def list(
        self,
        *,
        skip: int,
        limit: int,
        q: str | None = None,
    ) -> tuple[list[Department], int]:
        filters = []
        if q:
            pattern = f"%{q.strip()}%"
            filters.append(
                (Department.code.ilike(pattern)) | (Department.name.ilike(pattern))
            )

        count_stmt = select(func.count()).select_from(Department)
        list_stmt = (
            select(Department)
            .order_by(
                catalog_code_rank_expr(Department.code),
                Department.code,
                Department.name,
            )
            .offset(skip)
            .limit(limit)
        )
        if filters:
            count_stmt = count_stmt.where(*filters)
            list_stmt = list_stmt.where(*filters)

        total = int(self.db.scalar(count_stmt) or 0)
        items = list(self.db.scalars(list_stmt).all())
        return items, total

    def find_by_code(self, code: str, *, exclude_id: int | None = None) -> Department | None:
        stmt = select(Department).where(Department.code == code)
        if exclude_id is not None:
            stmt = stmt.where(Department.id != exclude_id)
        return self.db.scalars(stmt).first()

    def find_by_name(self, name: str, *, exclude_id: int | None = None) -> Department | None:
        stmt = select(Department).where(Department.name == name)
        if exclude_id is not None:
            stmt = stmt.where(Department.id != exclude_id)
        return self.db.scalars(stmt).first()

    def faculty_count(self, department_id: int) -> int:
        stmt = select(func.count()).select_from(Faculty).where(
            Faculty.department_id == department_id
        )
        return int(self.db.scalar(stmt) or 0)

    def program_count(self, department_id: int) -> int:
        stmt = select(func.count()).select_from(Program).where(
            Program.department_id == department_id
        )
        return int(self.db.scalar(stmt) or 0)
