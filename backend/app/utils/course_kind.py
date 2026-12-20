"""Catalog course kind helpers (lab vs theory).

Lab offerings in FWMS use letter-prefix codes that end in L:
CL (CS), SL (SE), AL (AI), EL (EE), ML (management).
"""

from __future__ import annotations

LAB_CODE_PREFIXES: tuple[str, ...] = ("CL", "SL", "AL", "EL", "ML")


def is_lab_course_code(code: str | None) -> bool:
    if not code:
        return False
    normalized = code.strip().upper()
    return any(normalized.startswith(prefix) for prefix in LAB_CODE_PREFIXES)
