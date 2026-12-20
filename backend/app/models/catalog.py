"""Course catalog, type tags, and sections."""

from __future__ import annotations

from decimal import Decimal
from typing import TYPE_CHECKING, Optional

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    ForeignKey,
    Identity,
    Index,
    Numeric,
    SmallInteger,
    String,
    UniqueConstraint,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.models.enums import CourseTypeCategory, course_type_category_enum
from app.models.mixins import TimestampMixin

if TYPE_CHECKING:
    from app.models.offerings import CourseOffering
    from app.models.planning import CoursePrerequisite, PlannedCoreStrength
    from app.models.reference import Department, Program


class Course(TimestampMixin, Base):
    """Master course catalog entry (code, name, credit hours)."""

    __tablename__ = "courses"
    __table_args__ = (
        UniqueConstraint("code", name="uq_courses_code"),
        CheckConstraint("btrim(code) <> ''", name="ck_courses_code_nonempty"),
        CheckConstraint("btrim(name) <> ''", name="ck_courses_name_nonempty"),
        CheckConstraint(
            "credit_hours > 0 AND credit_hours <= 12",
            name="ck_courses_credit_hours",
        ),
        CheckConstraint(
            "semester IS NULL OR btrim(semester) <> ''",
            name="ck_courses_semester_nonempty",
        ),
        Index("ix_courses_name", "name"),
        Index("ix_courses_department_id", "department_id"),
        Index("ix_courses_is_active", "is_active"),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    code: Mapped[str] = mapped_column(String(32), nullable=False)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    credit_hours: Mapped[Decimal] = mapped_column(Numeric(3, 1), nullable=False)
    department_id: Mapped[Optional[int]] = mapped_column(
        BigInteger,
        ForeignKey("departments.id", onupdate="CASCADE", ondelete="SET NULL"),
        nullable=True,
    )
    semester: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("true"))

    department: Mapped[Optional[Department]] = relationship(back_populates="courses")
    type_assignments: Mapped[list[CourseTypeAssignment]] = relationship(
        back_populates="course",
        cascade="all, delete-orphan",
    )
    prerequisites: Mapped[list[CoursePrerequisite]] = relationship(
        back_populates="course",
        foreign_keys="CoursePrerequisite.course_id",
        cascade="all, delete-orphan",
    )
    required_by: Mapped[list[CoursePrerequisite]] = relationship(
        back_populates="prerequisite_course",
        foreign_keys="CoursePrerequisite.prerequisite_course_id",
    )
    offerings: Mapped[list[CourseOffering]] = relationship(back_populates="course")
    planned_core_strengths: Mapped[list[PlannedCoreStrength]] = relationship(
        back_populates="course"
    )


class CourseTypeTag(Base):
    """Normalized course-type vocabulary (BS CS Core, elective labels, …)."""

    __tablename__ = "course_type_tags"
    __table_args__ = (
        UniqueConstraint("code", name="uq_course_type_tags_code"),
        UniqueConstraint("label", name="uq_course_type_tags_label"),
        Index("ix_course_type_tags_category", "category"),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    code: Mapped[str] = mapped_column(String(64), nullable=False)
    label: Mapped[str] = mapped_column(String(120), nullable=False)
    category: Mapped[CourseTypeCategory] = mapped_column(
        course_type_category_enum,
        nullable=False,
        server_default=text("'other'"),
    )
    program_id: Mapped[Optional[int]] = mapped_column(
        BigInteger,
        ForeignKey("programs.id", onupdate="CASCADE", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )

    program: Mapped[Optional[Program]] = relationship(back_populates="course_type_tags")
    course_assignments: Mapped[list[CourseTypeAssignment]] = relationship(
        back_populates="course_type_tag"
    )


class CourseTypeAssignment(Base):
    """M2M: which type tags apply to a catalog course."""

    __tablename__ = "course_type_assignments"
    __table_args__ = (
        Index("ix_course_type_assignments_tag", "course_type_tag_id"),
    )

    course_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("courses.id", onupdate="CASCADE", ondelete="CASCADE"),
        primary_key=True,
    )
    course_type_tag_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("course_type_tags.id", onupdate="CASCADE", ondelete="RESTRICT"),
        primary_key=True,
    )

    course: Mapped[Course] = relationship(back_populates="type_assignments")
    course_type_tag: Mapped[CourseTypeTag] = relationship(back_populates="course_assignments")


class Section(TimestampMixin, Base):
    """Section identity (e.g. BCS-6A); owns program to keep offerings in 3NF."""

    __tablename__ = "sections"
    __table_args__ = (
        UniqueConstraint("code", name="uq_sections_code"),
        CheckConstraint("study_year BETWEEN 1 AND 16", name="ck_sections_study_year"),
        CheckConstraint("section_letter ~ '^[A-Z]$'", name="ck_sections_letter"),
        Index("ix_sections_study_year", "study_year"),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    code: Mapped[str] = mapped_column(String(32), nullable=False)
    program_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("programs.id", onupdate="CASCADE", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    study_year: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    section_letter: Mapped[str] = mapped_column(String(1), nullable=False)

    program: Mapped[Program] = relationship(back_populates="sections")
    offerings: Mapped[list[CourseOffering]] = relationship(back_populates="section")
