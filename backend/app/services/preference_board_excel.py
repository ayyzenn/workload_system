"""Excel export of Preferences board offerings for a term."""

from __future__ import annotations

from io import BytesIO

from openpyxl import Workbook
from openpyxl.styles import Alignment
from openpyxl.utils import get_column_letter

from app.schemas.preferences import PreferenceBoardGroup, PreferenceBoardResponse, PreferenceBoardRow
from app.services.excel_import.normalize import categorize_course_type
from app.services.excel_table_export import (
    CENTER,
    HEADER_FILL,
    HEADER_FONT,
    LEFT,
    SECTION_FILL,
    SECTION_FONT,
    SUBTITLE_FONT,
    THIN_BORDER,
    TITLE_FONT,
    ZEBRA_FILL,
    export_stamp,
)
from app.utils.course_kind import is_lab_course_code

# Faculty teaching departments used when Pref 1 is a person or a dept bucket.
EXPORT_DEPARTMENT_CODES = frozenset({"CS", "SH", "EE_CE"})
# courses = theory only, labs = lab codes only, both = no kind filter.


def parse_entry_year_filters(
    entry_year: int | None,
    entry_years: str | None,
) -> list[int] | None:
    """Union of ``entry_year`` and comma-separated ``entry_years``.

    Neither supplied → no year filter (``None``).
    Either or both supplied → unique sorted years (OR match).
    """
    years: list[int] = []
    if entry_years:
        for part in entry_years.split(","):
            text = part.strip()
            if not text:
                continue
            years.append(int(text))
    if entry_year is not None:
        years.append(int(entry_year))
    unique = sorted(set(years))
    return unique or None


EXPORT_OFFERING_KINDS = frozenset({"both", "courses", "labs"})
EXPORT_TYPE_CATEGORIES = frozenset(
    {"core", "elective", "supporting", "thesis", "fyp", "nc", "other"}
)
EXPORT_OFFERING_GROUPS = frozenset(
    {"regular", "repeat", "graduate", "ms_cs", "ms_ds"}
)


def _group_label(offering_group: object) -> str:
    value = str(offering_group)
    if value == "repeat":
        return "Repeat"
    if value == "ms_cs":
        return "MS (CS)"
    if value == "ms_ds":
        return "MS (DS)"
    if value == "graduate":
        return "MS (CS)"
    return "Regular"


def _format_credits(value: float | None) -> int | float | str:
    if value is None:
        return ""
    if float(value).is_integer():
        return int(value)
    return value


def _row_matches_batch(row: PreferenceBoardRow, group: PreferenceBoardGroup, batch_id: int) -> bool:
    if row.batch_id is not None:
        return row.batch_id == batch_id
    return group.batch_id == batch_id


def _row_program_code(row: PreferenceBoardRow, group: PreferenceBoardGroup) -> str:
    return (row.batch_program_code or group.program_code or "").strip()


def _row_entry_year(row: PreferenceBoardRow, group: PreferenceBoardGroup) -> int | None:
    if row.batch_entry_year is not None:
        return row.batch_entry_year
    return group.entry_year


def _normalize_department_code(value: str | None) -> str | None:
    if value is None:
        return None
    code = value.strip().upper().replace(" ", "_").replace("-", "_")
    aliases = {
        "HS": "SH",
        "H_S": "SH",
        "H&S": "SH",
        "S_H": "SH",
        "S&H": "SH",
        "SNH": "SH",
        "EE": "EE_CE",
        "ECE": "EE_CE",
        "EECE": "EE_CE",
    }
    code = aliases.get(code, code)
    if code in EXPORT_DEPARTMENT_CODES:
        return code
    return None


def _pref1_department_code(
    row: PreferenceBoardRow,
    dept_by_assignee: dict[int, str],
) -> str | None:
    """Resolve Pref 1 department from faculty membership or department-bucket assignee."""
    if row.pref1_assignee_id is None:
        return None
    raw = dept_by_assignee.get(row.pref1_assignee_id) or ""
    return _normalize_department_code(raw)


def _pref_department_code(
    assignee_id: int | None,
    dept_by_assignee: dict[int, str],
) -> str:
    if assignee_id is None:
        return ""
    return _normalize_department_code(dept_by_assignee.get(assignee_id, "")) or ""


def _normalize_offering_kind(value: str | None) -> str:
    if value is None or not str(value).strip():
        return "both"
    kind = str(value).strip().lower()
    aliases = {
        "course": "courses",
        "theory": "courses",
        "theories": "courses",
        "lab": "labs",
        "all": "both",
    }
    kind = aliases.get(kind, kind)
    if kind not in EXPORT_OFFERING_KINDS:
        return ""
    return kind


def _normalize_type_category(value: str | None) -> str | None:
    if value is None or not str(value).strip():
        return None
    category = str(value).strip().lower()
    aliases = {
        "elec": "elective",
        "electives": "elective",
        "cores": "core",
        "non-credit": "nc",
        "noncredit": "nc",
        "non_credit": "nc",
    }
    category = aliases.get(category, category)
    if category not in EXPORT_TYPE_CATEGORIES:
        return ""
    return category


def _normalize_offering_group(value: str | None) -> str | None:
    if value is None or not str(value).strip():
        return None
    group = str(value).strip().lower().replace("-", "_").replace(" ", "_")
    aliases = {
        "ms": "ms_cs",
        "grad": "ms_cs",
        "graduate": "ms_cs",
        "mscs": "ms_cs",
        "ms_cs": "ms_cs",
        "msds": "ms_ds",
        "ms_ds": "ms_ds",
        "repeats": "repeat",
    }
    group = aliases.get(group, group)
    if group not in EXPORT_OFFERING_GROUPS:
        return ""
    return group


def _row_matches_offering_kind(row: PreferenceBoardRow, offering_kind: str) -> bool:
    if offering_kind == "both":
        return True
    is_lab = is_lab_course_code(row.course_code)
    if offering_kind == "labs":
        return is_lab
    if offering_kind == "courses":
        return not is_lab
    return True


def _section_title(group: PreferenceBoardGroup, row: PreferenceBoardRow) -> str:
    label = (row.batch_label or group.batch_label or "").strip()
    group_name = _group_label(row.offering_group)
    if group_name in {"Repeat", "MS (CS)", "MS (DS)"}:
        return f"{group_name} — {label}" if label and label != group.batch_label else group_name
    return label or group_name


def export_preference_board_excel(
    board: PreferenceBoardResponse,
    *,
    batch_id: int | None = None,
    department_code: str | None = None,
    offering_kind: str | None = None,
    program_code: str | None = None,
    entry_year: int | None = None,
    program_codes: list[str] | None = None,
    entry_years: list[int] | None = None,
    type_category: str | None = None,
    type_note: str | None = None,
    offering_group: str | None = None,
) -> tuple[bytes, int]:
    """Readable workbook of offerings with board-aligned filters.

    Returns ``(xlsx_bytes, data_row_count)``.
    """
    dept_filter = _normalize_department_code(department_code)
    kind_filter = _normalize_offering_kind(offering_kind) or "both"
    category_filter = _normalize_type_category(type_category)
    group_filter = _normalize_offering_group(offering_group)
    program_filters: set[str] = set()
    if program_codes:
        program_filters.update(
            code.strip().upper() for code in program_codes if code and code.strip()
        )
    if program_code:
        program_filters.update(
            part.strip().upper()
            for part in program_code.split(",")
            if part.strip()
        )
    year_filters: set[int] = set()
    if entry_years:
        year_filters.update(int(year) for year in entry_years)
    if entry_year is not None:
        year_filters.add(int(entry_year))
    note_filter = (type_note or "").strip().casefold() or None
    dept_by_assignee = {
        option.id: (option.department_code or "")
        for option in board.assignee_options
    }

    headers = [
        "S. No.",
        "Batch / Board",
        "Program",
        "Code",
        "Course",
        "Section",
        "Type",
        "Cr.",
        "Students",
        "Preference 1",
        "Pref 1 Dept",
        "Preference 2",
        "Pref 2 Dept",
    ]
    col_count = len(headers)

    filtered: list[tuple[PreferenceBoardGroup, PreferenceBoardRow]] = []
    for group in board.groups:
        for row in group.rows:
            if batch_id is not None and not _row_matches_batch(row, group, batch_id):
                continue
            if group_filter is not None and str(row.offering_group) != group_filter:
                continue
            if not _row_matches_offering_kind(row, kind_filter):
                continue
            if program_filters:
                if _row_program_code(row, group).upper() not in program_filters:
                    continue
            if year_filters:
                year = _row_entry_year(row, group)
                if year is None or year not in year_filters:
                    continue
            if note_filter is not None:
                if (row.note or "").strip().casefold() != note_filter:
                    continue
            if category_filter:
                if categorize_course_type(row.note) != category_filter:
                    continue
            pref1_dept = _pref1_department_code(row, dept_by_assignee)
            if dept_filter is not None and pref1_dept != dept_filter:
                continue
            filtered.append((group, row))

    wb = Workbook()
    ws = wb.active
    ws.title = "Preferences"

    stamp = export_stamp()
    ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=col_count)
    title_cell = ws.cell(row=1, column=1, value=f"Preferences — {board.term_name}")
    title_cell.font = TITLE_FONT
    title_cell.alignment = Alignment(horizontal="left", vertical="center")

    ws.merge_cells(start_row=2, start_column=1, end_row=2, end_column=col_count)
    subtitle = ws.cell(
        row=2,
        column=1,
        value=f"Exported {stamp} · {len(filtered)} offering{'s' if len(filtered) != 1 else ''}",
    )
    subtitle.font = SUBTITLE_FONT
    subtitle.alignment = Alignment(horizontal="left", vertical="center")

    header_row = 4
    for col_idx, header in enumerate(headers, start=1):
        cell = ws.cell(row=header_row, column=col_idx, value=header)
        cell.font = HEADER_FONT
        cell.fill = HEADER_FILL
        cell.alignment = CENTER
        cell.border = THIN_BORDER

    serial = 0
    current_section: str | None = None
    row_idx = header_row + 1
    data_start = row_idx

    for group, row in filtered:
        section = _section_title(group, row)
        if section != current_section:
            current_section = section
            ws.merge_cells(
                start_row=row_idx,
                start_column=1,
                end_row=row_idx,
                end_column=col_count,
            )
            section_cell = ws.cell(row=row_idx, column=1, value=section)
            section_cell.font = SECTION_FONT
            section_cell.fill = SECTION_FILL
            section_cell.alignment = Alignment(horizontal="left", vertical="center")
            for col in range(1, col_count + 1):
                ws.cell(row=row_idx, column=col).fill = SECTION_FILL
                ws.cell(row=row_idx, column=col).border = THIN_BORDER
            ws.row_dimensions[row_idx].height = 22
            row_idx += 1

        serial += 1
        values = [
            serial,
            row.batch_label or group.batch_label or _group_label(row.offering_group),
            _row_program_code(row, group),
            row.course_code or "",
            row.course_name or "",
            row.section_code or "",
            row.note or "",
            _format_credits(row.credit_hours),
            row.expected_students if row.expected_students is not None else "",
            row.pref1_label or "",
            _pref1_department_code(row, dept_by_assignee) or "",
            row.pref2_label or "",
            _pref_department_code(row.pref2_assignee_id, dept_by_assignee),
        ]
        zebra = serial % 2 == 0
        for col_idx, value in enumerate(values, start=1):
            cell = ws.cell(row=row_idx, column=col_idx, value=value)
            cell.border = THIN_BORDER
            cell.alignment = CENTER if col_idx in {1, 3, 4, 6, 8, 9, 11, 13} else LEFT
            if zebra:
                cell.fill = ZEBRA_FILL
        ws.row_dimensions[row_idx].height = 18
        row_idx += 1

    widths = [8, 24, 10, 12, 40, 14, 16, 8, 10, 28, 12, 28, 12]
    for idx, width in enumerate(widths, start=1):
        ws.column_dimensions[get_column_letter(idx)].width = width

    ws.freeze_panes = f"A{header_row + 1}"
    ws.auto_filter.ref = f"A{header_row}:{get_column_letter(col_count)}{max(header_row, row_idx - 1)}"
    ws.row_dimensions[1].height = 26
    ws.row_dimensions[2].height = 18
    ws.row_dimensions[header_row].height = 24
    ws.print_title_rows = f"{header_row}:{header_row}"
    ws.page_setup.orientation = "landscape"
    ws.page_setup.fitToPage = True
    ws.page_setup.fitToWidth = 1
    ws.page_setup.fitToHeight = 0

    # Keep linters happy if data_start unused in edge cases.
    _ = data_start

    buffer = BytesIO()
    wb.save(buffer)
    return buffer.getvalue(), serial
