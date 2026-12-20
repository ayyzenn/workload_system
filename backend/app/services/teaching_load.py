"""Per-teacher teaching load caps used by Preferences load flags.

Institutional defaults come from the Workload Rules Engine (DB), not hardcoded
rank maps, **when creating or defaulting faculty**. Preferences and Workload
generation still read ``faculty.max_courses`` as the live cap. Faculty constraint
overrides sync that column; they do not replace it at read time.
"""

from __future__ import annotations

from sqlalchemy.orm import Session

from app.core.exceptions import NotFoundError
from app.services.rule_resolution import resolve_rule_value


def default_max_courses_for_rank(
    db: Session,
    *,
    rank_id: int | None,
) -> int:
    """Resolve max_courses policy for a rank from workload rules."""
    try:
        resolved = resolve_rule_value(db, "max_courses", rank_id=rank_id)
    except NotFoundError:
        # Rules not seeded yet (very early bootstrap) — definition default is 3.
        return 3
    value = resolved.value
    try:
        return int(value)
    except (TypeError, ValueError):
        return 3
