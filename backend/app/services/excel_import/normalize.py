"""Normalization helpers for Excel values."""

from __future__ import annotations

import re
from decimal import Decimal, InvalidOperation


SECTION_RE = re.compile(
    r"^(?P<prefix>BCS|BSE|BAI|MCS|MDS|MS)\s*-?\s*(?P<year>\d{1,2})(?P<letter>[A-Z])$",
    re.IGNORECASE,
)

PREFIX_TO_PROGRAM = {
    "BCS": "CS",
    "BSE": "SE",
    "BAI": "AI",
    "MCS": "MS_CS",
    "MDS": "MS_DS",
    "MS": "MS",
}

PROGRAM_NAMES = {
    "CS": "Computer Science",
    "SE": "Software Engineering",
    "AI": "Artificial Intelligence",
    "MS_CS": "MS Computer Science",
    "MS_DS": "MS Data Science",
    "MS": "Graduate MS",
}


def clean_str(value: object | None) -> str | None:
    if value is None:
        return None
    text = str(value).replace("\xa0", " ").strip()
    if not text or text.upper() in {"#N/A", "N/A", "NONE", "-"}:
        return None
    return text


def parse_credit_hours(value: object | None) -> Decimal | None:
    text = clean_str(value)
    if text is None:
        return None
    try:
        credit = Decimal(text)
    except (InvalidOperation, ValueError):
        return None
    if credit <= 0 or credit > 12:
        return None
    return credit


def parse_int(value: object | None) -> int | None:
    text = clean_str(value)
    if text is None:
        return None
    try:
        return int(Decimal(text))
    except (InvalidOperation, ValueError):
        return None


def normalize_name(value: str) -> str:
    return re.sub(r"\s+", " ", value).strip()


def map_rank_code(designation: str | None) -> str:
    """Map free-text designation to a faculty_ranks.code."""
    if not designation:
        return "other"
    d = designation.lower()
    if "lab instructor" in d:
        return "lab_instructor"
    if "visiting" in d:
        return "visiting"
    if "fyp" in d:
        return "fyp_coordinator"
    if "hod" in d:
        return "hod"
    if "director" in d:
        return "director"
    if "lecturer" in d:
        return "lecturer"
    if "assoc" in d:
        return "assoc_prof"
    if "asst" in d or "assistant" in d:
        return "asst_prof"
    if "professor" in d:
        return "professor"
    return "other"


# Rank codes / labels used when Excel import creates missing ranks.
RANK_LABELS = {
    "hod": ("hod", "Head of Department", 1),
    "director": ("director", "Director", 5),
    "professor": ("professor", "Professor", 10),
    "assoc_prof": ("assoc_prof", "Associate Professor", 20),
    "asst_prof": ("asst_prof", "Assistant Professor", 30),
    "lecturer": ("lecturer", "Lecturer", 40),
    "lab_instructor": ("lab_instructor", "Lab Instructor", 50),
    "fyp_coordinator": ("fyp_coordinator", "FYP Coordinator", 60),
    "visiting": ("visiting", "Visiting", 70),
    "other": ("other", "Other", 90),
}


def parse_section_code(section: str) -> dict[str, object] | None:
    text = clean_str(section)
    if text is None:
        return None
    # Normalize "BCS-6A" / "BCS 6A"
    compact = re.sub(r"\s+", "", text.upper())
    match = SECTION_RE.match(compact)
    if not match:
        return None
    prefix = match.group("prefix").upper()
    program_code = PREFIX_TO_PROGRAM.get(prefix)
    if not program_code:
        return None
    return {
        "code": f"{prefix}-{int(match.group('year'))}{match.group('letter').upper()}",
        "program_code": program_code,
        "study_year": int(match.group("year")),
        "section_letter": match.group("letter").upper(),
    }


BATCH_HEADER_RE = re.compile(
    r"Batch\s*(?P<yy>\d{2,4})\s*\((?P<prog>CS|SE|AI)\)",
    re.IGNORECASE,
)


def parse_batch_header(text: str) -> dict[str, object] | None:
    cleaned = clean_str(text)
    if cleaned is None:
        return None
    match = BATCH_HEADER_RE.search(cleaned)
    if not match:
        return None
    yy = match.group("yy")
    year = int(yy) if len(yy) == 4 else 2000 + int(yy)
    prog = match.group("prog").upper()
    return {
        "entry_year": year,
        "program_code": prog,
        "label": f"Batch {year} ({prog})",
    }


def categorize_course_type(label: str | None) -> str:
    if not label:
        return "other"
    low = label.lower().strip()
    # “Elec.” / “Elec” abbreviations used on preference Type labels.
    if "elect" in low or "elec." in low or re.search(r"(^|[^a-z])elec([^a-z]|$)", low):
        return "elective"
    if "support" in low:
        return "supporting"
    if "thesis" in low:
        return "thesis"
    if "fyp" in low or "final year" in low:
        return "fyp"
    if low in {"nc", "non-credit"} or "non-credit" in low:
        return "nc"
    if "core" in low:
        return "core"
    return "other"


DEPARTMENT_BUCKETS = {
    "s & h department": ("SH", "Sciences & Humanities"),
    "s&h department": ("SH", "Sciences & Humanities"),
    "ee & ce department": ("EE_CE", "Electrical & Computer Engineering"),
    "ee&ce department": ("EE_CE", "Electrical & Computer Engineering"),
    "no teacher assigned": None,  # placeholder
}


def re_code(label: str) -> str:
    code = re.sub(r"[^A-Za-z0-9]+", "_", label.strip()).strip("_").upper()
    return (code or "TAG")[:64]

