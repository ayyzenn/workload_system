"""Workload teaching-load rules (HOD/Director vs others, visiting/error slots)."""

from __future__ import annotations

from types import SimpleNamespace

from app.services.preference_load import (
    AssigneeLoadState,
    assignee_max_courses,
    counts_toward_load,
    load_status_for,
    worse_load_status,
)


def test_hod_and_director_count_pref_1_and_2() -> None:
    for rank in ("hod", "director"):
        assert counts_toward_load(rank, 1) is True
        assert counts_toward_load(rank, 2) is True
        assert counts_toward_load(rank, 3) is False


def test_other_ranks_count_pref_1_only() -> None:
    for rank in ("asst_prof", "lab_instructor", "visiting", None):
        assert counts_toward_load(rank, 1) is True
        assert counts_toward_load(rank, 2) is False
        assert counts_toward_load(rank, 3) is False


def test_load_status_within_cap_is_ok() -> None:
    status = load_status_for("asst_prof", ordinal=3, max_courses=3, assignee_id=9)
    assert status.level == "ok"
    assert status.message is None
    assert status.count == 3
    assert status.max_courses == 3
    assert status.assignee_id == 9


def test_load_status_one_over_cap_is_visiting() -> None:
    status = load_status_for("asst_prof", ordinal=4, max_courses=3)
    assert status.level == "visiting"
    assert status.message == "Visiting course"


def test_load_status_lab_instructor_visiting_label() -> None:
    status = load_status_for("lab_instructor", ordinal=5, max_courses=4)
    assert status.level == "visiting"
    assert status.message == "Visiting lab"


def test_load_status_two_over_cap_is_error() -> None:
    status = load_status_for("asst_prof", ordinal=5, max_courses=3)
    assert status.level == "error"
    assert "Cannot take more than one visiting course" in (status.message or "")


def test_load_status_without_cap_never_flags() -> None:
    status = load_status_for(None, ordinal=20, max_courses=None)
    assert status.level == "ok"
    assert status.max_courses is None


def test_worse_load_status_ranks_error_above_visiting() -> None:
    ok = load_status_for("asst_prof", 1, 3)
    visiting = load_status_for("asst_prof", 4, 3)
    error = load_status_for("asst_prof", 5, 3)
    assert worse_load_status(ok, visiting).level == "visiting"
    assert worse_load_status(visiting, error).level == "error"
    assert worse_load_status(error, visiting).level == "error"


def test_assignee_max_courses_none_for_placeholder() -> None:
    assert assignee_max_courses(None) is None
    dept = SimpleNamespace(faculty=None)
    assert assignee_max_courses(dept) is None


def test_assignee_max_courses_reads_faculty_column() -> None:
    assignee = SimpleNamespace(faculty=SimpleNamespace(max_courses=2))
    assert assignee_max_courses(assignee) == 2


def test_visiting_offering_ids_are_slots_past_cap() -> None:
    state = AssigneeLoadState(
        assignee_id=1,
        faculty_id=1,
        rank_code="asst_prof",
        max_courses=2,
        department_code="CS",
        label="Ada",
        offering_ids=[10, 20, 30, 40],
    )
    assert state.count == 4
    assert state.under_slots == 0
    assert state.visiting_offering_ids == [30, 40]
