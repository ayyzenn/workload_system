"""Historical elective offerings list use-cases."""

from sqlalchemy import case, func, select
from sqlalchemy.orm import Session

from app.models.electives import ElectiveOfferingHistory
from app.models.enums import TermSeason
from app.schemas.electives import (
    ElectiveOfferingHistoryListResponse,
    ElectiveOfferingHistoryRead,
)
from app.services.electives_excel import export_electives_excel
from app.utils.catalog_order import catalog_code_rank_expr


class ElectiveHistoryService:
    def __init__(self, db: Session) -> None:
        self.db = db

    def list_offerings(
        self,
        *,
        skip: int,
        limit: int,
        year: int | None = None,
        season: TermSeason | None = None,
        program_code: str | None = None,
    ) -> ElectiveOfferingHistoryListResponse:
        stmt = select(ElectiveOfferingHistory)
        count_stmt = select(func.count()).select_from(ElectiveOfferingHistory)

        if year is not None:
            stmt = stmt.where(ElectiveOfferingHistory.year == year)
            count_stmt = count_stmt.where(ElectiveOfferingHistory.year == year)
        if season is not None:
            stmt = stmt.where(ElectiveOfferingHistory.season == season)
            count_stmt = count_stmt.where(ElectiveOfferingHistory.season == season)
        if program_code:
            code = program_code.strip().upper()
            stmt = stmt.where(
                func.upper(ElectiveOfferingHistory.program_code) == code
            )
            count_stmt = count_stmt.where(
                func.upper(ElectiveOfferingHistory.program_code) == code
            )

        total = int(self.db.scalar(count_stmt) or 0)

        # CS → SE → AI, then newest batch year, newest offering term (Fall first), then code.
        season_rank = case(
            (ElectiveOfferingHistory.season == TermSeason.fall, 0),
            (ElectiveOfferingHistory.season == TermSeason.spring, 1),
            (ElectiveOfferingHistory.season == TermSeason.summer, 2),
            else_=99,
        )
        items = list(
            self.db.scalars(
                stmt.order_by(
                    catalog_code_rank_expr(ElectiveOfferingHistory.program_code),
                    ElectiveOfferingHistory.program_code,
                    ElectiveOfferingHistory.year.desc(),
                    ElectiveOfferingHistory.offering_year.desc(),
                    season_rank,
                    ElectiveOfferingHistory.course_code,
                    ElectiveOfferingHistory.section,
                )
                .offset(skip)
                .limit(limit)
            ).all()
        )
        return ElectiveOfferingHistoryListResponse(
            items=[ElectiveOfferingHistoryRead.model_validate(item) for item in items],
            total=total,
            skip=skip,
            limit=limit,
        )

    def export_excel(
        self,
        *,
        year: int | None = None,
        season: TermSeason | None = None,
        program_code: str | None = None,
    ) -> tuple[bytes, int]:
        result = self.list_offerings(
            skip=0,
            limit=10_000,
            year=year,
            season=season,
            program_code=program_code,
        )
        content = export_electives_excel(list(result.items))
        return content, len(result.items)
