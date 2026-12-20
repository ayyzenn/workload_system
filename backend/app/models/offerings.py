"""Term course offerings and teaching assignments."""

from __future__ import annotations

from typing import TYPE_CHECKING, Optional

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    ForeignKey,
    Identity,
    Index,
    Integer,
    SmallInteger,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.models.enums import OfferingGroup, offering_group_enum
from app.models.mixins import TimestampMixin

if TYPE_CHECKING:
    from app.models.catalog import Course, Section
    from app.models.people import Assignee, Batch
    from app.models.reference import CurriculumSlot, Term


class CourseOffering(TimestampMixin, Base):
    """A course offered in a term for a specific section (system of record row)."""

    __tablename__ = "course_offerings"
    __table_args__ = (
        UniqueConstraint(
            "term_id",
            "course_id",
            "section_id",
            "offering_group",
            name="uq_course_offerings_term_course_section_group",
        ),
        CheckConstraint(
            "expected_students IS NULL OR expected_students >= 0",
            name="ck_course_offerings_expected_students",
        ),
        Index("ix_course_offerings_term_id", "term_id"),
        Index("ix_course_offerings_course_id", "course_id"),
        Index("ix_course_offerings_section_id", "section_id"),
        Index("ix_course_offerings_batch_id", "batch_id"),
        Index("ix_course_offerings_curriculum_slot_id", "curriculum_slot_id"),
        Index("ix_course_offerings_term_assignee_lookup", "term_id", "course_id"),
        Index("ix_course_offerings_batch_sort", "batch_id", "sort_order"),
        Index(
            "ix_course_offerings_term_batch_sort",
            "term_id",
            "batch_id",
            "sort_order",
        ),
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
    section_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("sections.id", onupdate="CASCADE", ondelete="RESTRICT"),
        nullable=False,
    )
    batch_id: Mapped[Optional[int]] = mapped_column(
        BigInteger,
        ForeignKey("batches.id", onupdate="CASCADE", ondelete="SET NULL"),
        nullable=True,
    )
    curriculum_slot_id: Mapped[Optional[int]] = mapped_column(
        BigInteger,
        ForeignKey("curriculum_slots.id", onupdate="CASCADE", ondelete="SET NULL"),
        nullable=True,
    )
    expected_students: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    offering_group: Mapped[OfferingGroup] = mapped_column(
        offering_group_enum,
        nullable=False,
        server_default=text("'regular'"),
    )
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    sort_order: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        server_default=text("0"),
    )

    term: Mapped[Term] = relationship(back_populates="offerings")
    course: Mapped[Course] = relationship(back_populates="offerings")
    section: Mapped[Section] = relationship(back_populates="offerings")
    batch: Mapped[Optional[Batch]] = relationship(back_populates="offerings")
    curriculum_slot: Mapped[Optional[CurriculumSlot]] = relationship(
        back_populates="offerings"
    )
    teaching_assignments: Mapped[list[TeachingAssignment]] = relationship(
        back_populates="offering",
        cascade="all, delete-orphan",
    )


class TeachingAssignment(TimestampMixin, Base):
    """Links an offering to an assignee at a preference rank (1 primary, 2 alternate)."""

    __tablename__ = "teaching_assignments"
    __table_args__ = (
        UniqueConstraint(
            "offering_id",
            "preference_rank",
            name="uq_teaching_assignments_offering_rank",
        ),
        CheckConstraint(
            "preference_rank BETWEEN 1 AND 2",
            name="ck_teaching_assignments_rank",
        ),
        Index("ix_teaching_assignments_offering_id", "offering_id"),
        Index("ix_teaching_assignments_assignee_id", "assignee_id"),
        Index(
            "ix_teaching_assignments_assignee_rank",
            "assignee_id",
            "preference_rank",
        ),
        Index(
            "ix_teaching_assignments_primary",
            "assignee_id",
            "offering_id",
            postgresql_where=text("preference_rank = 1"),
        ),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    offering_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("course_offerings.id", onupdate="CASCADE", ondelete="CASCADE"),
        nullable=False,
    )
    assignee_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("assignees.id", onupdate="CASCADE", ondelete="RESTRICT"),
        nullable=False,
    )
    preference_rank: Mapped[int] = mapped_column(
        SmallInteger,
        nullable=False,
        server_default=text("1"),
    )

    offering: Mapped[CourseOffering] = relationship(back_populates="teaching_assignments")
    assignee: Mapped[Assignee] = relationship(back_populates="teaching_assignments")
