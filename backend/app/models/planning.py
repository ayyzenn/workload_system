"""Prerequisites and core-course strength planning."""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Identity,
    Index,
    Integer,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.models.mixins import TimestampMixin

if TYPE_CHECKING:
    from app.models.catalog import Course
    from app.models.people import Batch
    from app.models.reference import Program, Term


class CoursePrerequisite(Base):
    """Directed prerequisite edge between two catalog courses."""

    __tablename__ = "course_prerequisites"
    __table_args__ = (
        UniqueConstraint(
            "course_id",
            "prerequisite_course_id",
            name="uq_course_prerequisites",
        ),
        CheckConstraint(
            "course_id <> prerequisite_course_id",
            name="ck_course_prerequisites_not_self",
        ),
        Index("ix_course_prerequisites_course_id", "course_id"),
        Index("ix_course_prerequisites_prereq_id", "prerequisite_course_id"),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    course_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("courses.id", onupdate="CASCADE", ondelete="CASCADE"),
        nullable=False,
    )
    prerequisite_course_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("courses.id", onupdate="CASCADE", ondelete="RESTRICT"),
        nullable=False,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    course: Mapped[Course] = relationship(
        back_populates="prerequisites",
        foreign_keys=[course_id],
    )
    prerequisite_course: Mapped[Course] = relationship(
        back_populates="required_by",
        foreign_keys=[prerequisite_course_id],
    )
    programs: Mapped[list[CoursePrerequisiteProgram]] = relationship(
        back_populates="prerequisite",
        cascade="all, delete-orphan",
    )


class CoursePrerequisiteProgram(Base):
    """Programs for which a prerequisite edge applies (CS / SE / AI, …)."""

    __tablename__ = "course_prerequisite_programs"
    __table_args__ = (
        Index("ix_course_prerequisite_programs_program_id", "program_id"),
    )

    prerequisite_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("course_prerequisites.id", onupdate="CASCADE", ondelete="CASCADE"),
        primary_key=True,
    )
    program_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("programs.id", onupdate="CASCADE", ondelete="CASCADE"),
        primary_key=True,
    )

    prerequisite: Mapped[CoursePrerequisite] = relationship(back_populates="programs")
    program: Mapped[Program] = relationship()


class PlannedCoreStrength(TimestampMixin, Base):
    """Expected section count for a core course in a term."""

    __tablename__ = "planned_core_strengths"
    __table_args__ = (
        UniqueConstraint("term_id", "course_id", name="uq_planned_core_strengths"),
        CheckConstraint(
            "expected_sections >= 0",
            name="ck_planned_core_expected_sections",
        ),
        Index("ix_planned_core_strengths_term_id", "term_id"),
        Index("ix_planned_core_strengths_course_id", "course_id"),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    term_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("terms.id", onupdate="CASCADE", ondelete="CASCADE"),
        nullable=False,
    )
    course_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("courses.id", onupdate="CASCADE", ondelete="RESTRICT"),
        nullable=False,
    )
    expected_sections: Mapped[int] = mapped_column(Integer, nullable=False)

    term: Mapped[Term] = relationship(back_populates="planned_core_strengths")
    course: Mapped[Course] = relationship(back_populates="planned_core_strengths")
    breakdowns: Mapped[list[PlannedCoreStrengthBreakdown]] = relationship(
        back_populates="planned_core_strength",
        cascade="all, delete-orphan",
    )


class PlannedCoreStrengthBreakdown(Base):
    """Per-batch section count contribution to a planned core strength."""

    __tablename__ = "planned_core_strength_breakdowns"
    __table_args__ = (
        UniqueConstraint(
            "planned_core_strength_id",
            "batch_id",
            name="uq_planned_core_breakdown",
        ),
        CheckConstraint("section_count >= 0", name="ck_planned_core_section_count"),
        Index("ix_planned_core_breakdowns_batch_id", "batch_id"),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    planned_core_strength_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey(
            "planned_core_strengths.id",
            onupdate="CASCADE",
            ondelete="CASCADE",
        ),
        nullable=False,
    )
    batch_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("batches.id", onupdate="CASCADE", ondelete="RESTRICT"),
        nullable=False,
    )
    section_count: Mapped[int] = mapped_column(Integer, nullable=False)

    planned_core_strength: Mapped[PlannedCoreStrength] = relationship(
        back_populates="breakdowns"
    )
    batch: Mapped[Batch] = relationship(back_populates="planned_breakdowns")
