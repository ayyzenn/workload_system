"""Department use-cases."""

from app.core.exceptions import ConflictError, NotFoundError
from app.models.reference import Department
from app.repositories.department import DepartmentRepository
from app.schemas.departments import (
    DepartmentCreate,
    DepartmentListResponse,
    DepartmentRead,
    DepartmentUpdate,
)
from app.services.audit import record_audit


class DepartmentService:
    def __init__(self, repo: DepartmentRepository) -> None:
        self.repo = repo

    def _ensure_unique(
        self,
        *,
        code: str,
        name: str,
        exclude_id: int | None = None,
    ) -> None:
        if self.repo.find_by_code(code, exclude_id=exclude_id):
            raise ConflictError(
                "Department code already exists",
                details={"code": code},
            )
        if self.repo.find_by_name(name, exclude_id=exclude_id):
            raise ConflictError(
                "Department name already exists",
                details={"name": name},
            )

    def list_departments(
        self,
        *,
        skip: int,
        limit: int,
        q: str | None = None,
    ) -> DepartmentListResponse:
        items, total = self.repo.list(skip=skip, limit=limit, q=q)
        return DepartmentListResponse(
            items=[DepartmentRead.model_validate(item) for item in items],
            total=total,
            skip=skip,
            limit=limit,
        )

    def get_department(self, department_id: int) -> DepartmentRead:
        department = self.repo.get_by_id(department_id)
        if department is None:
            raise NotFoundError("Department not found", details={"id": department_id})
        return DepartmentRead.model_validate(department)

    def create_department(self, payload: DepartmentCreate) -> DepartmentRead:
        self._ensure_unique(code=payload.code, name=payload.name)
        department = Department(code=payload.code, name=payload.name)
        self.repo.create(department)
        record_audit(
            self.repo.db,
            action="department.created",
            message=f"Created department {payload.code} — {payload.name}",
            entity_type="department",
            entity_id=department.id,
            details={"code": payload.code, "name": payload.name},
        )
        self.repo.commit()
        return DepartmentRead.model_validate(self.repo.refresh(department))

    def update_department(
        self,
        department_id: int,
        payload: DepartmentUpdate,
    ) -> DepartmentRead:
        department = self.repo.get_by_id(department_id)
        if department is None:
            raise NotFoundError("Department not found", details={"id": department_id})
        self._ensure_unique(
            code=payload.code,
            name=payload.name,
            exclude_id=department_id,
        )
        department.code = payload.code
        department.name = payload.name
        record_audit(
            self.repo.db,
            action="department.updated",
            message=f"Updated department {payload.code} — {payload.name}",
            entity_type="department",
            entity_id=department.id,
            details={"code": payload.code, "name": payload.name},
        )
        self.repo.commit()
        return DepartmentRead.model_validate(self.repo.refresh(department))

    def delete_department(self, department_id: int) -> None:
        department = self.repo.get_by_id(department_id)
        if department is None:
            raise NotFoundError("Department not found", details={"id": department_id})

        faculty_count = self.repo.faculty_count(department_id)
        program_count = self.repo.program_count(department_id)
        if faculty_count or program_count:
            raise ConflictError(
                "Cannot delete department while faculty or programs reference it",
                details={
                    "id": department_id,
                    "faculty_count": faculty_count,
                    "program_count": program_count,
                },
            )

        code, name = department.code, department.name
        self.repo.delete(department)
        record_audit(
            self.repo.db,
            action="department.deleted",
            message=f"Deleted department {code} — {name}",
            entity_type="department",
            entity_id=department_id,
            details={"code": code, "name": name},
        )
        self.repo.commit()
