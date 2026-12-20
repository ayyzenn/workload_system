"""Read FWMS Excel workbook sheets into plain Python structures."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from openpyxl import load_workbook

from app.services.excel_import.normalize import clean_str


@dataclass
class CourseRow:
    row: int
    code: str | None
    name: str | None
    course_type: str | None
    credit_hours: object | None
    prerequisites: str | None = None


@dataclass
class FacultyRow:
    row: int
    sheet: str
    department_code: str
    name: str | None
    designation: str | None
    serial: object | None = None


@dataclass
class PreferenceRow:
    row: int
    batch_label: str | None
    code: str | None
    name: str | None
    section: str | None
    note: str | None
    credit_hours: object | None
    students: object | None
    pref_v1: str | None
    pref1: str | None
    slot_label: str | None


@dataclass
class PrerequisiteRow:
    row: int
    prerequisite_name: str | None
    course_name: str | None
    programs: str | None


@dataclass
class CoreStrengthRow:
    row: int
    course_name: str | None
    expected_sections: object | None
    batches_text: str | None


@dataclass
class AdvisorRow:
    row: int
    name: str | None
    designation: str | None
    role_text: str | None


@dataclass
class WorkbookData:
    path: str
    courses: list[CourseRow] = field(default_factory=list)
    cs_faculty: list[FacultyRow] = field(default_factory=list)
    sh_faculty: list[FacultyRow] = field(default_factory=list)
    preferences: list[PreferenceRow] = field(default_factory=list)
    prerequisites: list[PrerequisiteRow] = field(default_factory=list)
    core_strengths: list[CoreStrengthRow] = field(default_factory=list)
    advisors: list[AdvisorRow] = field(default_factory=list)
    sheet_names: list[str] = field(default_factory=list)


_HEADER_NOISE_RE = re.compile(r"[^a-z0-9]+")

# Normalized header → logical field
_COURSE_HEADER_ALIASES: dict[str, str] = {
    "code": "code",
    "course code": "code",
    "course": "name",
    "name": "name",
    "course name": "name",
    "title": "name",
    "course title": "name",
    "type": "course_type",
    "note": "course_type",
    "course type": "course_type",
    "cr hrs": "credit_hours",
    "cr hr": "credit_hours",
    "credits": "credit_hours",
    "credit": "credit_hours",
    "credit hours": "credit_hours",
    "credit hour": "credit_hours",
    "ch": "credit_hours",
    "pre req": "prerequisites",
    "pre reqs": "prerequisites",
    "prereq": "prerequisites",
    "prereqs": "prerequisites",
    "prerequisite": "prerequisites",
    "prerequisites": "prerequisites",
    "pre requisite": "prerequisites",
    "pre requisites": "prerequisites",
}

_COURSE_SHEET_NAMES = (
    "Courses",
    "Course",
    "Course Catalog",
    "Catalog",
    "Course List",
)


def _cell(row_values: tuple[Any, ...], index: int) -> Any:
    if index < len(row_values):
        return row_values[index]
    return None


def _norm_header(value: object | None) -> str:
    text = clean_str(value)
    if not text:
        return ""
    return _HEADER_NOISE_RE.sub(" ", text.lower()).strip()


def read_workbook(path: str | Path) -> WorkbookData:
    file_path = Path(path).resolve()
    if not file_path.exists():
        raise FileNotFoundError(f"Workbook not found: {file_path}")

    wb = load_workbook(file_path, read_only=True, data_only=True)
    data = WorkbookData(path=str(file_path), sheet_names=list(wb.sheetnames))

    courses_ws, allow_legacy = _find_courses_sheet(wb)
    if courses_ws is not None:
        data.courses = _read_courses(courses_ws, allow_legacy=allow_legacy)
    if "CS Faculty" in wb.sheetnames:
        data.cs_faculty = _read_cs_faculty(wb["CS Faculty"])
    if "S&H Faculty" in wb.sheetnames:
        data.sh_faculty = _read_sh_faculty(wb["S&H Faculty"])
    if "Preferences" in wb.sheetnames:
        data.preferences = _read_preferences(wb["Preferences"])
    if "Pre-Requisites" in wb.sheetnames:
        data.prerequisites = _read_prerequisites(wb["Pre-Requisites"])
    if "Core Courses Strength" in wb.sheetnames:
        data.core_strengths = _read_core_strengths(wb["Core Courses Strength"])
    if "Advisor-Cycle" in wb.sheetnames:
        data.advisors = _read_advisors(wb["Advisor-Cycle"])

    wb.close()
    return data


def _find_courses_sheet(wb) -> tuple[Any, bool]:
    """Return ``(worksheet, allow_legacy_layout)``.

    Named Courses sheets may use the legacy FWMS fixed columns. Untitled /
    Sheet1 exports are only accepted when a header row maps Code + Course.
    """
    for name in _COURSE_SHEET_NAMES:
        if name in wb.sheetnames:
            return wb[name], True
    if wb.sheetnames:
        return wb[wb.sheetnames[0]], False
    return None, False


def _course_header_map(values: tuple[Any, ...]) -> dict[str, int] | None:
    mapping: dict[str, int] = {}
    for index, raw in enumerate(values):
        key = _COURSE_HEADER_ALIASES.get(_norm_header(raw))
        if key and key not in mapping:
            mapping[key] = index
    if "code" in mapping and "name" in mapping:
        return mapping
    return None


def _read_courses(ws, *, allow_legacy: bool = True) -> list[CourseRow]:
    """Read Courses sheet.

    Supports:
    - Academics export: ``Code | Course | Cr. Hrs. | Pre Req.`` (header row)
    - Legacy FWMS: code, name, type, credits starting at row 3 (fixed columns)
    """
    materialised = list(enumerate(ws.iter_rows(values_only=True), start=1))
    header_row_idx: int | None = None
    columns: dict[str, int] | None = None

    for idx, values in materialised[:20]:
        mapping = _course_header_map(values)
        if mapping is not None:
            header_row_idx = idx
            columns = mapping
            break

    rows: list[CourseRow] = []
    if columns is not None and header_row_idx is not None:
        for idx, values in materialised:
            if idx <= header_row_idx:
                continue
            code = clean_str(_cell(values, columns["code"]))
            name = clean_str(_cell(values, columns["name"]))
            if not code and not name:
                continue
            type_i = columns.get("course_type")
            credit_i = columns.get("credit_hours")
            prereq_i = columns.get("prerequisites")
            rows.append(
                CourseRow(
                    row=idx,
                    code=code,
                    name=name,
                    course_type=clean_str(_cell(values, type_i)) if type_i is not None else None,
                    credit_hours=_cell(values, credit_i) if credit_i is not None else None,
                    prerequisites=(
                        clean_str(_cell(values, prereq_i)) if prereq_i is not None else None
                    ),
                )
            )
        return rows

    if not allow_legacy:
        return []

    # Legacy FWMS layout: skip title/header rows 1–2.
    for idx, values in materialised:
        if idx < 3:
            continue
        code = clean_str(_cell(values, 0))
        name = clean_str(_cell(values, 1))
        if not code and not name:
            continue
        rows.append(
            CourseRow(
                row=idx,
                code=code,
                name=name,
                course_type=clean_str(_cell(values, 2)),
                credit_hours=_cell(values, 3),
            )
        )
    return rows


def _read_cs_faculty(ws) -> list[FacultyRow]:
    """CS Faculty sheet has three side-by-side name blocks."""
    rows: list[FacultyRow] = []
    blocks = (
        (0, 1, 2),  # A B C
        (4, 5, 6),  # E F G
        (8, 9, 10),  # I J K
    )
    for idx, values in enumerate(ws.iter_rows(values_only=True), start=1):
        if idx < 3:
            continue
        for serial_i, name_i, desig_i in blocks:
            name = clean_str(_cell(values, name_i))
            if not name or name.lower() == "name":
                continue
            # Skip non-person labels in the side panel (column N mixed into block 3 rarely)
            if name.lower() in {
                "fyp coordinator",
                "ms thesis coordinator",
                "phd thesis coordinator",
                "s & h department",
                "ee & ce department",
                "no teacher assigned",
                "total cs courses",
                "total s&h courses",
            }:
                continue
            rows.append(
                FacultyRow(
                    row=idx,
                    sheet="CS Faculty",
                    department_code="CS",
                    name=name,
                    designation=clean_str(_cell(values, desig_i)),
                    serial=_cell(values, serial_i),
                )
            )
    return rows


def _read_sh_faculty(ws) -> list[FacultyRow]:
    rows: list[FacultyRow] = []
    for idx, values in enumerate(ws.iter_rows(values_only=True), start=1):
        if idx < 2:
            continue
        name = clean_str(_cell(values, 1))
        if not name or name.lower() == "name":
            continue
        rows.append(
            FacultyRow(
                row=idx,
                sheet="S&H Faculty",
                department_code="SH",
                name=name,
                designation=clean_str(_cell(values, 2)),
                serial=_cell(values, 0),
            )
        )
    return rows


def _read_preferences(ws) -> list[PreferenceRow]:
    rows: list[PreferenceRow] = []
    current_batch: str | None = None
    for idx, values in enumerate(ws.iter_rows(values_only=True), start=1):
        if idx < 3:
            continue
        col_a = clean_str(_cell(values, 0))
        code = clean_str(_cell(values, 2))
        if col_a and not code:
            # Section / batch header row
            current_batch = col_a
            continue
        if not code:
            continue
        rows.append(
            PreferenceRow(
                row=idx,
                batch_label=current_batch,
                code=code,
                name=clean_str(_cell(values, 3)),
                section=clean_str(_cell(values, 4)),
                note=clean_str(_cell(values, 5)),
                credit_hours=_cell(values, 6),
                students=_cell(values, 7),
                pref_v1=clean_str(_cell(values, 8)),
                pref1=clean_str(_cell(values, 9)),
                slot_label=clean_str(_cell(values, 13)),
            )
        )
    return rows


def _read_prerequisites(ws) -> list[PrerequisiteRow]:
    rows: list[PrerequisiteRow] = []
    for idx, values in enumerate(ws.iter_rows(values_only=True), start=1):
        if idx < 2:
            continue
        prereq = clean_str(_cell(values, 0))
        course = clean_str(_cell(values, 1))
        if not prereq and not course:
            continue
        if prereq and prereq.lower() == "pre-requisite":
            continue
        rows.append(
            PrerequisiteRow(
                row=idx,
                prerequisite_name=prereq,
                course_name=course,
                programs=clean_str(_cell(values, 2)),
            )
        )
    return rows


def _read_core_strengths(ws) -> list[CoreStrengthRow]:
    rows: list[CoreStrengthRow] = []
    for idx, values in enumerate(ws.iter_rows(values_only=True), start=1):
        if idx < 3:
            continue
        name = clean_str(_cell(values, 1))
        if not name:
            continue
        rows.append(
            CoreStrengthRow(
                row=idx,
                course_name=name,
                expected_sections=_cell(values, 2),
                batches_text=clean_str(_cell(values, 3)),
            )
        )
    return rows


def _read_advisors(ws) -> list[AdvisorRow]:
    rows: list[AdvisorRow] = []
    for idx, values in enumerate(ws.iter_rows(values_only=True), start=1):
        if idx < 3:
            continue
        name = clean_str(_cell(values, 1))
        if not name:
            continue
        rows.append(
            AdvisorRow(
                row=idx,
                name=name,
                designation=clean_str(_cell(values, 2)),
                role_text=clean_str(_cell(values, 3)),
            )
        )
    return rows
