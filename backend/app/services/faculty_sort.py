"""Faculty department list ordering helpers (sort_order within rank groups)."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.people import Faculty
from app.models.reference import FacultyRank


def _next_sort_order_for_rank(
    db: Session,
    *,
    department_id: int,
    rank_id: int,
) -> int:
    """Return the sort_order slot at the end of the given rank group."""
    rank = db.get(FacultyRank, rank_id)
    if rank is None:
        raise ValueError(f"Unknown rank_id={rank_id}")

    last_same = db.scalars(
        select(Faculty)
        .where(
            Faculty.department_id == department_id,
            Faculty.rank_id == rank_id,
        )
        .order_by(Faculty.sort_order.desc(), Faculty.id.desc())
        .limit(1)
    ).first()
    if last_same is not None:
        return int(last_same.sort_order) + 1

    last_before = db.scalars(
        select(Faculty)
        .join(FacultyRank, Faculty.rank_id == FacultyRank.id)
        .where(
            Faculty.department_id == department_id,
            FacultyRank.sort_order < rank.sort_order,
        )
        .order_by(Faculty.sort_order.desc(), Faculty.id.desc())
        .limit(1)
    ).first()
    if last_before is not None:
        return int(last_before.sort_order) + 1

    return 1


def shift_faculty_sort_orders(
    db: Session,
    *,
    department_id: int,
    from_sort_order: int,
    delta: int = 1,
    exclude_id: int | None = None,
) -> None:
    """Bump sort_order for faculty at/after a slot (makes room for an insert)."""
    stmt = select(Faculty).where(
        Faculty.department_id == department_id,
        Faculty.sort_order >= from_sort_order,
    )
    if exclude_id is not None:
        stmt = stmt.where(Faculty.id != exclude_id)
    for person in db.scalars(stmt).all():
        person.sort_order = int(person.sort_order) + delta
    db.flush()


def allocate_sort_order(
    db: Session,
    *,
    department_id: int,
    rank_id: int,
) -> int:
    """Compute insertion sort_order at the end of a rank group and shift peers."""
    slot = _next_sort_order_for_rank(
        db,
        department_id=department_id,
        rank_id=rank_id,
    )
    shift_faculty_sort_orders(
        db,
        department_id=department_id,
        from_sort_order=slot,
        delta=1,
    )
    return slot


def relocate_faculty_in_order(
    db: Session,
    faculty: Faculty,
    *,
    new_department_id: int,
    new_rank_id: int,
) -> None:
    """Place (or re-place) a faculty member at the end of their rank group."""
    old_department_id = faculty.department_id
    old_sort = int(faculty.sort_order)

    faculty.sort_order = -1
    db.flush()
    shift_faculty_sort_orders(
        db,
        department_id=old_department_id,
        from_sort_order=old_sort + 1,
        delta=-1,
    )

    faculty.department_id = new_department_id
    faculty.rank_id = new_rank_id
    slot = _next_sort_order_for_rank(
        db,
        department_id=new_department_id,
        rank_id=new_rank_id,
    )
    shift_faculty_sort_orders(
        db,
        department_id=new_department_id,
        from_sort_order=slot,
        delta=1,
        exclude_id=faculty.id,
    )
    faculty.sort_order = slot
    db.flush()
