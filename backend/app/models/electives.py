"""Historical elective offerings (multi-year records, separate from Preferences)."""

from __future__ import annotations

from decimal import Decimal
from typing import Optional

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    Identity,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.models.enums import TermSeason, term_season_enum
from app.models.mixins import TimestampMixin


class ElectiveOfferingHistory(TimestampMixin, Base):
    """One historical elective: batch year + offering term (season/year)."""

    __tablename__ = "elective_offerings_history"
    __table_args__ = (
        UniqueConstraint(
            "year",
            "offering_year",
            "season",
            "program_code",
            "course_code",
            "section",
            name="uq_elective_offerings_history_key",
        ),
        CheckConstraint(
            "year BETWEEN 2000 AND 2100",
            name="ck_elective_offerings_history_year",
        ),
        CheckConstraint(
            "offering_year BETWEEN 2000 AND 2100",
            name="ck_elective_offerings_history_offering_year",
        ),
        CheckConstraint(
            "btrim(program_code) <> ''",
            name="ck_elective_offerings_history_program_nonempty",
        ),
        CheckConstraint(
            "btrim(course_code) <> ''",
            name="ck_elective_offerings_history_course_code_nonempty",
        ),
        CheckConstraint(
            "btrim(course_title) <> ''",
            name="ck_elective_offerings_history_course_title_nonempty",
        ),
        CheckConstraint(
            "credits IS NULL OR (credits > 0 AND credits <= 12)",
            name="ck_elective_offerings_history_credits",
        ),
        Index("ix_elective_offerings_history_year", "year"),
        Index("ix_elective_offerings_history_offering_year", "offering_year"),
        Index("ix_elective_offerings_history_season", "season"),
        Index("ix_elective_offerings_history_program", "program_code"),
        Index(
            "ix_elective_offerings_history_year_season_program",
            "year",
            "season",
            "program_code",
        ),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    year: Mapped[int] = mapped_column(Integer, nullable=False)  # batch / cohort
    offering_year: Mapped[int] = mapped_column(Integer, nullable=False)
    season: Mapped[TermSeason] = mapped_column(term_season_enum, nullable=False)
    program_code: Mapped[str] = mapped_column(String(32), nullable=False)
    course_code: Mapped[str] = mapped_column(String(32), nullable=False)
    course_title: Mapped[str] = mapped_column(String(200), nullable=False)
    credits: Mapped[Optional[Decimal]] = mapped_column(Numeric(3, 1), nullable=True)
    # Empty string = no section; keeps uniqueness simple (NULL would not).
    section: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        server_default=text("''"),
    )
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    department: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
