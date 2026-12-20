"""Rank lookup use-cases (read-only)."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.reference import FacultyRank
from app.schemas.ranks import RankListResponse, RankRead


class RankService:
    def __init__(self, db: Session) -> None:
        self.db = db

    def list_ranks(self) -> RankListResponse:
        stmt = select(FacultyRank).order_by(FacultyRank.sort_order, FacultyRank.id)
        items = list(self.db.scalars(stmt).all())
        return RankListResponse(items=[RankRead.model_validate(item) for item in items])
