"""Reference / lookup tables."""

from __future__ import annotations

from datetime import date
from typing import TYPE_CHECKING, Optional

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    Date,
    ForeignKey,
    Identity,
    Integer,
    SmallInteger,
    String,
    UniqueConstraint,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.models.enums import (
    TermSeason,
    TermStatus,
    term_season_enum,
    term_status_enum,
)
from app.models.mixins import TimestampMixin

if TYPE_CHECKING:
    from app.models.catalog import Course, CourseTypeTag, Section
    from app.models.offerings import CourseOffering
    from app.models.people import Assignee, Batch, Faculty, FacultyRole
    from app.models.planning import PlannedCoreStrength


class Department(TimestampMixin, Base):
    """Academic or support department (CS, S&H, EE/CE, …)."""

    __tablename__ = "departments"
    __table_args__ = (
        UniqueConstraint("code", name="uq_departments_code"),
        UniqueConstraint("name", name="uq_departments_name"),
        CheckConstraint("btrim(code) <> ''", name="ck_departments_code_nonempty"),
        CheckConstraint("btrim(name) <> ''", name="ck_departments_name_nonempty"),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    code: Mapped[str] = mapped_column(String(32), nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False)

    programs: Mapped[list[Program]] = relationship(back_populates="department")
    faculty_members: Mapped[list[Faculty]] = relationship(back_populates="department")
    assignees: Mapped[list[Assignee]] = relationship(back_populates="department")
    courses: Mapped[list[Course]] = relationship(back_populates="department")


class Program(TimestampMixin, Base):
    """Degree program (CS, SE, AI, MS_CS, …), optionally owned by a department."""

    __tablename__ = "programs"
    __table_args__ = (
        UniqueConstraint("code", name="uq_programs_code"),
        UniqueConstraint("name", name="uq_programs_name"),
        CheckConstraint("btrim(code) <> ''", name="ck_programs_code_nonempty"),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    code: Mapped[str] = mapped_column(String(32), nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    department_id: Mapped[Optional[int]] = mapped_column(
        BigInteger,
        ForeignKey("departments.id", onupdate="CASCADE", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )

    department: Mapped[Optional[Department]] = relationship(back_populates="programs")
    batches: Mapped[list[Batch]] = relationship(back_populates="program")
    sections: Mapped[list[Section]] = relationship(back_populates="program")
    course_type_tags: Mapped[list[CourseTypeTag]] = relationship(back_populates="program")


class FacultyRank(Base):
    """Canonical academic rank (professor, lecturer, lab instructor, …)."""

    __tablename__ = "faculty_ranks"
    __table_args__ = (
        UniqueConstraint("code", name="uq_faculty_ranks_code"),
        UniqueConstraint("name", name="uq_faculty_ranks_name"),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    code: Mapped[str] = mapped_column(String(32), nullable=False)
    name: Mapped[str] = mapped_column(String(80), nullable=False)
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    faculty_members: Mapped[list[Faculty]] = relationship(back_populates="rank")


class RoleType(Base):
    """Administrative / advising role vocabulary (HoD, director, batch advisor, …)."""

    __tablename__ = "role_types"
    __table_args__ = (
        UniqueConstraint("code", name="uq_role_types_code"),
        UniqueConstraint("name", name="uq_role_types_name"),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    code: Mapped[str] = mapped_column(String(64), nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False)

    faculty_roles: Mapped[list[FacultyRole]] = relationship(back_populates="role_type")


class CurriculumSlot(Base):
    """Curriculum bucket label (Core Course, CS Elective-III, …)."""

    __tablename__ = "curriculum_slots"
    __table_args__ = (
        UniqueConstraint("code", name="uq_curriculum_slots_code"),
        UniqueConstraint("label", name="uq_curriculum_slots_label"),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    code: Mapped[str] = mapped_column(String(64), nullable=False)
    label: Mapped[str] = mapped_column(String(120), nullable=False)

    offerings: Mapped[list[CourseOffering]] = relationship(back_populates="curriculum_slot")


class Term(TimestampMixin, Base):
    """Academic term (e.g. Spring 2026) with lifecycle status."""

    __tablename__ = "terms"
    __table_args__ = (
        UniqueConstraint("name", name="uq_terms_name"),
        UniqueConstraint("season", "year", name="uq_terms_season_year"),
        CheckConstraint("year BETWEEN 2000 AND 2100", name="ck_terms_year_range"),
        CheckConstraint(
            "starts_on IS NULL OR ends_on IS NULL OR starts_on <= ends_on",
            name="ck_terms_date_order",
        ),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    name: Mapped[str] = mapped_column(String(64), nullable=False)
    season: Mapped[TermSeason] = mapped_column(term_season_enum, nullable=False)
    year: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    status: Mapped[TermStatus] = mapped_column(
        term_status_enum,
        nullable=False,
        server_default=text("'draft'"),
    )
    starts_on: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    ends_on: Mapped[Optional[date]] = mapped_column(Date, nullable=True)

    faculty_roles: Mapped[list[FacultyRole]] = relationship(back_populates="term")
    offerings: Mapped[list[CourseOffering]] = relationship(back_populates="term")
    planned_core_strengths: Mapped[list[PlannedCoreStrength]] = relationship(
        back_populates="term"
    )
