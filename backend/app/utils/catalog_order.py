"""Stable display order for department / program codes.

Canonical rank: CS → SE → AI → SH (S&H) → EE_CE → everything else A–Z.
"""

from __future__ import annotations

from sqlalchemy import ColumnElement, case, func

# Primary identity programs / departments first, then support depts.
_CANONICAL_RANK: dict[str, int] = {
    "CS": 0,
    "SE": 1,
    "AI": 2,
    "SH": 10,
    "EE_CE": 11,
}

_ALIAS_TO_CANONICAL: dict[str, str] = {
    "S&H": "SH",
    "H&S": "SH",
    "SANDH": "SH",
    "EE": "EE_CE",
    "EECE": "EE_CE",
}

DEFAULT_CATALOG_RANK = 100


def normalize_catalog_code(code: str | None) -> str:
    """Uppercase / trim a code and map common aliases (S&H → SH, EE → EE_CE)."""
    if not code:
        return ""
    raw = code.strip().upper()
    compact = raw.replace(" ", "")
    if compact in _ALIAS_TO_CANONICAL:
        return _ALIAS_TO_CANONICAL[compact]
    if raw in _ALIAS_TO_CANONICAL:
        return _ALIAS_TO_CANONICAL[raw]
    return raw


def catalog_code_sort_rank(code: str | None) -> int:
    """Numeric sort rank for a department or program code."""
    key = normalize_catalog_code(code)
    if not key:
        return DEFAULT_CATALOG_RANK + 1
    return _CANONICAL_RANK.get(key, DEFAULT_CATALOG_RANK)


def catalog_code_sort_key(code: str | None) -> tuple[int, str]:
    """Sort key: ranked codes first, then alphabetical by normalized code."""
    normalized = normalize_catalog_code(code)
    return (catalog_code_sort_rank(code), normalized)


def catalog_code_rank_expr(column: ColumnElement[str]) -> ColumnElement[int]:
    """SQLAlchemy ORDER BY expression mirroring :func:`catalog_code_sort_rank`."""
    normalized = func.upper(func.trim(column))
    return case(
        (normalized == "CS", 0),
        (normalized == "SE", 1),
        (normalized == "AI", 2),
        (normalized.in_(("SH", "S&H", "H&S")), 10),
        (normalized.in_(("EE_CE", "EE", "EECE")), 11),
        else_=DEFAULT_CATALOG_RANK,
    )
