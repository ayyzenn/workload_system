"""People, assignees, batches, and faculty roles."""

from __future__ import annotations

from typing import TYPE_CHECKING, Optional

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    ForeignKey,
    Identity,
    Index,
    Integer,
    SmallInteger,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.models.enums import AssigneeKind, assignee_kind_enum
from app.models.mixins import TimestampMixin

if TYPE_CHECKING:
    from app.models.offerings import CourseOffering, TeachingAssignment
    from app.models.planning import PlannedCoreStrengthBreakdown
    from app.models.reference import Department, FacultyRank, Program, RoleType, Term


class Faculty(TimestampMixin, Base):
    """Individual faculty / lecturer / lab instructor belonging to a department."""

    __tablename__ = "faculty"
    __table_args__ = (
        UniqueConstraint("department_id", "full_name", name="uq_faculty_dept_full_name"),
        CheckConstraint("btrim(full_name) <> ''", name="ck_faculty_full_name_nonempty"),
        CheckConstraint(
            "btrim(display_name) <> ''",
            name="ck_faculty_display_name_nonempty",
        ),
        CheckConstraint(
            "max_courses BETWEEN 1 AND 20",
            name="ck_faculty_max_courses_range",
        ),
        Index("ix_faculty_full_name", "full_name"),
        Index("ix_faculty_dept_sort_order", "department_id", "sort_order"),
        Index("ix_faculty_is_active", "is_active"),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    department_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("departments.id", onupdate="CASCADE", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    rank_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("faculty_ranks.id", onupdate="CASCADE", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    full_name: Mapped[str] = mapped_column(String(160), nullable=False)
    display_name: Mapped[str] = mapped_column(String(160), nullable=False)
    # Display sequence within a department (HoD first … FYP last; new hires
    # append at the end of their designation / rank group).
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, server_default=text("0"))
    # Normal Pref courses allowed this term; (max_courses + 1) is visiting; beyond that is error.
    max_courses: Mapped[int] = mapped_column(Integer, nullable=False, server_default=text("3"))
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("true"))
    on_leave: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("false"))

    department: Mapped[Department] = relationship(back_populates="faculty_members")
    rank: Mapped[FacultyRank] = relationship(back_populates="faculty_members")
    roles: Mapped[list[FacultyRole]] = relationship(
        back_populates="faculty",
        cascade="all, delete-orphan",
    )
    batch_advisor_assignments: Mapped[list["BatchAdvisor"]] = relationship(
        back_populates="faculty",
        cascade="all, delete-orphan",
    )
    assignee: Mapped[Optional[Assignee]] = relationship(
        back_populates="faculty",
        uselist=False,
    )


class Assignee(TimestampMixin, Base):
    """Polymorphic teaching target: faculty person, department bucket, or placeholder."""

    __tablename__ = "assignees"
    __table_args__ = (
        UniqueConstraint("faculty_id", name="uq_assignees_faculty"),
        UniqueConstraint("department_id", name="uq_assignees_department"),
        UniqueConstraint("label", name="uq_assignees_placeholder_label"),
        CheckConstraint(
            """
            (kind = 'faculty'
                AND faculty_id IS NOT NULL
                AND department_id IS NULL
                AND label IS NULL)
            OR
            (kind = 'department'
                AND department_id IS NOT NULL
                AND faculty_id IS NULL
                AND label IS NULL)
            OR
            (kind = 'placeholder'
                AND label IS NOT NULL
                AND btrim(label) <> ''
                AND faculty_id IS NULL
                AND department_id IS NULL)
            """,
            name="ck_assignees_shape",
        ),
        Index("ix_assignees_kind", "kind"),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    kind: Mapped[AssigneeKind] = mapped_column(assignee_kind_enum, nullable=False)
    faculty_id: Mapped[Optional[int]] = mapped_column(
        BigInteger,
        ForeignKey("faculty.id", onupdate="CASCADE", ondelete="RESTRICT"),
        nullable=True,
    )
    department_id: Mapped[Optional[int]] = mapped_column(
        BigInteger,
        ForeignKey("departments.id", onupdate="CASCADE", ondelete="RESTRICT"),
        nullable=True,
    )
    label: Mapped[Optional[str]] = mapped_column(String(160), nullable=True)

    faculty: Mapped[Optional[Faculty]] = relationship(back_populates="assignee")
    department: Mapped[Optional[Department]] = relationship(back_populates="assignees")
    teaching_assignments: Mapped[list[TeachingAssignment]] = relationship(
        back_populates="assignee"
    )


class Batch(TimestampMixin, Base):
    """Student intake cohort for a program (e.g. Batch 2025 CS)."""

    __tablename__ = "batches"
    __table_args__ = (
        UniqueConstraint("entry_year", "program_id", name="uq_batches_year_program"),
        UniqueConstraint("label", name="uq_batches_label"),
        CheckConstraint(
            "entry_year BETWEEN 2000 AND 2100",
            name="ck_batches_entry_year",
        ),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    entry_year: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    program_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("programs.id", onupdate="CASCADE", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    label: Mapped[str] = mapped_column(String(80), nullable=False)

    program: Mapped[Program] = relationship(back_populates="batches")
    faculty_roles: Mapped[list[FacultyRole]] = relationship(back_populates="batch")
    batch_advisors: Mapped[list["BatchAdvisor"]] = relationship(back_populates="batch")
    offerings: Mapped[list[CourseOffering]] = relationship(back_populates="batch")
    planned_breakdowns: Mapped[list[PlannedCoreStrengthBreakdown]] = relationship(
        back_populates="batch"
    )


class FacultyRole(TimestampMixin, Base):
    """Role assignment for a faculty member (standing, term-scoped, or batch advisor)."""

    __tablename__ = "faculty_roles"
    __table_args__ = (
        Index("ix_faculty_roles_faculty_id", "faculty_id"),
        Index("ix_faculty_roles_role_type_id", "role_type_id"),
        Index("ix_faculty_roles_term_id", "term_id"),
        Index("ix_faculty_roles_batch_id", "batch_id"),
        Index(
            "uq_faculty_roles_standing",
            "faculty_id",
            "role_type_id",
            unique=True,
            postgresql_where=text("term_id IS NULL AND batch_id IS NULL"),
        ),
        Index(
            "uq_faculty_roles_term_scoped",
            "faculty_id",
            "role_type_id",
            "term_id",
            unique=True,
            postgresql_where=text("term_id IS NOT NULL AND batch_id IS NULL"),
        ),
        Index(
            "uq_faculty_roles_batch_advisor",
            "faculty_id",
            "role_type_id",
            "term_id",
            "batch_id",
            unique=True,
            postgresql_where=text("batch_id IS NOT NULL"),
        ),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    faculty_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("faculty.id", onupdate="CASCADE", ondelete="CASCADE"),
        nullable=False,
    )
    role_type_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("role_types.id", onupdate="CASCADE", ondelete="RESTRICT"),
        nullable=False,
    )
    term_id: Mapped[Optional[int]] = mapped_column(
        BigInteger,
        ForeignKey("terms.id", onupdate="CASCADE", ondelete="CASCADE"),
        nullable=True,
    )
    batch_id: Mapped[Optional[int]] = mapped_column(
        BigInteger,
        ForeignKey("batches.id", onupdate="CASCADE", ondelete="SET NULL"),
        nullable=True,
    )
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    faculty: Mapped[Faculty] = relationship(back_populates="roles")
    role_type: Mapped[RoleType] = relationship(back_populates="faculty_roles")
    term: Mapped[Optional[Term]] = relationship(back_populates="faculty_roles")
    batch: Mapped[Optional[Batch]] = relationship(back_populates="faculty_roles")


class BatchAdvisor(TimestampMixin, Base):
    """Primary advisor assignment for a batch (year + program), optionally linked to catalog batch."""

    __tablename__ = "batch_advisors"
    __table_args__ = (
        UniqueConstraint("entry_year", "program_code", name="uq_batch_advisors_year_program"),
        CheckConstraint(
            "entry_year BETWEEN 2000 AND 2100",
            name="ck_batch_advisors_entry_year",
        ),
        CheckConstraint(
            "btrim(program_code) <> ''",
            name="ck_batch_advisors_program_nonempty",
        ),
        Index("ix_batch_advisors_faculty_id", "faculty_id"),
        Index("ix_batch_advisors_batch_id", "batch_id"),
        Index("ix_batch_advisors_entry_year", "entry_year"),
        Index("ix_batch_advisors_program_code", "program_code"),
        Index(
            "uq_batch_advisors_batch_id",
            "batch_id",
            unique=True,
            postgresql_where=text("batch_id IS NOT NULL"),
        ),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    faculty_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("faculty.id", onupdate="CASCADE", ondelete="CASCADE"),
        nullable=False,
    )
    batch_id: Mapped[Optional[int]] = mapped_column(
        BigInteger,
        ForeignKey("batches.id", onupdate="CASCADE", ondelete="SET NULL"),
        nullable=True,
    )
    entry_year: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    program_code: Mapped[str] = mapped_column(String(32), nullable=False)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    faculty: Mapped[Faculty] = relationship(back_populates="batch_advisor_assignments")
    batch: Mapped[Optional[Batch]] = relationship(back_populates="batch_advisors")
