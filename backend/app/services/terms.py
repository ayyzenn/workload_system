"""Term CRUD use-cases."""

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.exceptions import ConflictError, NotFoundError
from app.models.reference import Term
from app.schemas.terms import TermCreate, TermListResponse, TermRead, TermUpdate
from app.services.audit import record_audit


class TermService:
    def __init__(self, db: Session) -> None:
        self.db = db

    def list_terms(self) -> TermListResponse:
        stmt = select(Term).order_by(Term.year.desc(), Term.season, Term.id.desc())
        items = list(self.db.scalars(stmt).all())
        return TermListResponse(items=[TermRead.model_validate(item) for item in items])

    def get_term(self, term_id: int) -> Term:
        term = self.db.get(Term, term_id)
        if term is None:
            raise NotFoundError("Term not found", details={"id": term_id})
        return term

    def create_term(self, payload: TermCreate) -> TermRead:
        existing_name = self.db.scalars(
            select(Term).where(Term.name == payload.name)
        ).first()
        if existing_name:
            raise ConflictError("Term name already exists", details={"name": payload.name})
        existing_sy = self.db.scalars(
            select(Term).where(Term.season == payload.season, Term.year == payload.year)
        ).first()
        if existing_sy:
            raise ConflictError(
                "A term already exists for this season and year",
                details={"season": payload.season.value, "year": payload.year},
            )
        term = Term(
            name=payload.name,
            season=payload.season,
            year=payload.year,
            status=payload.status,
            starts_on=payload.starts_on,
            ends_on=payload.ends_on,
        )
        self.db.add(term)
        self.db.flush()
        record_audit(
            self.db,
            action="term.created",
            message=f"Created term {payload.name}",
            entity_type="term",
            entity_id=term.id,
            details={"name": payload.name, "status": payload.status.value},
        )
        self.db.commit()
        self.db.refresh(term)
        return TermRead.model_validate(term)

    def update_term(self, term_id: int, payload: TermUpdate) -> TermRead:
        term = self.get_term(term_id)
        existing_name = self.db.scalars(
            select(Term).where(Term.name == payload.name, Term.id != term_id)
        ).first()
        if existing_name:
            raise ConflictError("Term name already exists", details={"name": payload.name})
        existing_sy = self.db.scalars(
            select(Term).where(
                Term.season == payload.season,
                Term.year == payload.year,
                Term.id != term_id,
            )
        ).first()
        if existing_sy:
            raise ConflictError(
                "A term already exists for this season and year",
                details={"season": payload.season.value, "year": payload.year},
            )
        term.name = payload.name
        term.season = payload.season
        term.year = payload.year
        term.status = payload.status
        term.starts_on = payload.starts_on
        term.ends_on = payload.ends_on
        record_audit(
            self.db,
            action="term.updated",
            message=f"Updated term {payload.name}",
            entity_type="term",
            entity_id=term.id,
            details={"name": payload.name, "status": payload.status.value},
        )
        self.db.commit()
        self.db.refresh(term)
        return TermRead.model_validate(term)

    def delete_term(self, term_id: int) -> None:
        term = self.get_term(term_id)
        name = term.name
        try:
            self.db.delete(term)
            record_audit(
                self.db,
                action="term.deleted",
                message=f"Deleted term {name}",
                entity_type="term",
                entity_id=term_id,
                details={"name": name},
            )
            self.db.commit()
        except IntegrityError as exc:
            self.db.rollback()
            raise ConflictError(
                "Term is in use by offerings and cannot be deleted",
                details={"id": term_id},
            ) from exc
