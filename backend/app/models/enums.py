"""PostgreSQL enum types mirrored as Python enums."""

import enum

from sqlalchemy import Enum as SAEnum


class TermSeason(str, enum.Enum):
    spring = "spring"
    fall = "fall"
    summer = "summer"


class TermStatus(str, enum.Enum):
    draft = "draft"
    active = "active"
    archived = "archived"


class AssigneeKind(str, enum.Enum):
    faculty = "faculty"
    department = "department"
    placeholder = "placeholder"


class CourseTypeCategory(str, enum.Enum):
    core = "core"
    elective = "elective"
    supporting = "supporting"
    thesis = "thesis"
    fyp = "fyp"
    nc = "nc"
    other = "other"


class OfferingGroup(str, enum.Enum):
    regular = "regular"
    repeat = "repeat"
    graduate = "graduate"  # legacy; prefer ms_cs / ms_ds
    ms_cs = "ms_cs"
    ms_ds = "ms_ds"


def pg_enum(enum_cls: type[enum.Enum], name: str) -> SAEnum:
    """Bind to an existing PostgreSQL ENUM (created by schema.sql)."""
    return SAEnum(
        enum_cls,
        name=name,
        values_callable=lambda members: [item.value for item in members],
        create_type=False,
        native_enum=True,
    )


term_season_enum = pg_enum(TermSeason, "term_season")
term_status_enum = pg_enum(TermStatus, "term_status")
assignee_kind_enum = pg_enum(AssigneeKind, "assignee_kind")
course_type_category_enum = pg_enum(CourseTypeCategory, "course_type_category")
offering_group_enum = pg_enum(OfferingGroup, "offering_group")
