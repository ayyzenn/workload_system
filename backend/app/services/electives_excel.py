"""Excel export for historical Electives."""

from __future__ import annotations

from app.schemas.electives import ElectiveOfferingHistoryRead
from app.services.excel_table_export import ExcelTableSpec, build_table_workbook


def _format_credits(value: object) -> int | float | str:
    if value is None:
        return ""
    try:
        number = float(value)
    except (TypeError, ValueError):
        return str(value)
    if number.is_integer():
        return int(number)
    return number


def _season_label(season: object) -> str:
    raw = str(season or "").strip().lower()
    if raw == "fall":
        return "Fall"
    if raw == "spring":
        return "Spring"
    if raw == "summer":
        return "Summer"
    return str(season or "")


def export_electives_excel(rows: list[ElectiveOfferingHistoryRead]) -> bytes:
    data = [
        [
            row.program_code or "",
            row.year,
            f"{_season_label(row.season)} {row.offering_year}".strip(),
            row.course_code or "",
            row.course_title or "",
            _format_credits(row.credits),
            row.section or "",
            row.department or "",
            row.notes or "",
        ]
        for row in rows
    ]
    return build_table_workbook(
        ExcelTableSpec(
            sheet_title="Electives",
            title="Electives history",
            headers=[
                "Program",
                "Batch year",
                "Offered",
                "Code",
                "Course",
                "Cr.",
                "Section",
                "Department",
                "Notes",
            ],
            rows=data,
            column_widths=[10, 12, 14, 14, 40, 8, 12, 14, 28],
            center_columns=frozenset({1, 2, 3, 4, 6, 7}),
        )
    )
