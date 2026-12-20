"""POT-01: startup must not DELETE duplicate course_offerings."""

from __future__ import annotations

import inspect

import pytest

from app.db import schema_patches
from app.db.schema_patches import (
    DuplicateCourseOfferingsError,
    OFFERING_GROUP_UNIQUE,
    ensure_course_offering_group_unique,
    plan_offering_group_unique,
)


def test_plan_skips_when_constraint_already_exists() -> None:
    assert (
        plan_offering_group_unique(constraint_exists=True, duplicate_count=3)
        == "already_unique"
    )


def test_plan_fails_closed_on_dirty_duplicates() -> None:
    assert (
        plan_offering_group_unique(constraint_exists=False, duplicate_count=2)
        == "fail_closed"
    )


def test_plan_adds_constraint_on_clean_upgrade() -> None:
    assert (
        plan_offering_group_unique(constraint_exists=False, duplicate_count=0)
        == "add_constraint"
    )


def test_schema_patches_source_does_not_delete_offerings() -> None:
    source = inspect.getsource(schema_patches)
    assert "DELETE FROM course_offerings" not in source
    assert "ensure_course_offering_group_unique" in source


class _Result:
    def __init__(self, *, scalar=None, rows=None) -> None:
        self._scalar = scalar
        self._rows = rows or []

    def scalar(self):
        return self._scalar

    def fetchall(self):
        return self._rows


class _FakeSession:
    def __init__(
        self,
        *,
        table_exists: bool = True,
        new_constraint: bool = False,
        duplicates: list[tuple] | None = None,
    ) -> None:
        self.table_exists = table_exists
        self.new_constraint = new_constraint
        self.duplicates = duplicates or []
        self.statements: list[str] = []

    def execute(self, stmt, params=None):
        sql = str(stmt)
        self.statements.append(sql)
        lowered = sql.lower()
        params = params or {}
        if "to_regclass" in lowered:
            return _Result(scalar=self.table_exists)
        if "pg_constraint" in lowered and "select exists" in lowered:
            name = params.get("name", "")
            if name == OFFERING_GROUP_UNIQUE:
                return _Result(scalar=self.new_constraint)
            return _Result(scalar=False)
        if "having count" in lowered:
            return _Result(rows=self.duplicates)
        return _Result(scalar=None, rows=[])


def test_clean_startup_skips_when_unique_constraint_exists() -> None:
    db = _FakeSession(new_constraint=True, duplicates=[(1, 2, 3, "regular", 2)])
    assert ensure_course_offering_group_unique(db) == "already_unique"
    joined = "\n".join(db.statements)
    assert "DELETE FROM course_offerings" not in joined
    assert "HAVING COUNT" not in joined.upper().replace(" ", "")


def test_dirty_duplicates_fail_closed_without_delete() -> None:
    db = _FakeSession(
        new_constraint=False,
        duplicates=[(10, 20, 30, "regular", 2)],
    )
    with pytest.raises(DuplicateCourseOfferingsError) as exc:
        ensure_course_offering_group_unique(db)
    assert "duplicate course_offerings" in str(exc.value)
    joined = "\n".join(db.statements)
    assert "DELETE FROM course_offerings" not in joined
    assert "ADD CONSTRAINT" not in joined.upper()


def test_clean_upgrade_adds_constraint_without_delete() -> None:
    db = _FakeSession(new_constraint=False, duplicates=[])
    assert ensure_course_offering_group_unique(db) == "add_constraint"
    joined = "\n".join(db.statements)
    assert "DELETE FROM course_offerings" not in joined
    assert OFFERING_GROUP_UNIQUE in joined
