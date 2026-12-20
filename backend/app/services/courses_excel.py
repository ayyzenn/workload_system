"""Excel export for Courses catalog."""

from __future__ import annotations

from app.schemas.courses import CourseRead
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


def export_courses_excel(rows: list[CourseRead]) -> bytes:
    data = [
        [
            row.code or "",
            row.name or "",
            _format_credits(row.credit_hours),
            row.department_code or "",
            row.department_name or "",
            row.semester or "",
            ", ".join(row.prerequisite_codes or []),
            "Active" if row.is_active else "Inactive",
        ]
        for row in rows
    ]
    return build_table_workbook(
        ExcelTableSpec(
            sheet_title="Courses",
            title="Courses",
            headers=[
                "Code",
                "Course",
                "Cr.",
                "Department",
                "Department name",
                "Semester",
                "Prerequisites",
                "Status",
            ],
            rows=data,
            column_widths=[14, 40, 8, 12, 28, 14, 28, 12],
            center_columns=frozenset({1, 3, 4, 6, 8}),
        )
    )
