"""Excel export for Faculty directory."""

from __future__ import annotations

from app.schemas.teachers import TeacherRead
from app.services.excel_table_export import ExcelTableSpec, build_table_workbook


def _status_label(*, is_active: bool, on_leave: bool) -> str:
    if on_leave:
        return "On leave"
    if is_active:
        return "Active"
    return "Inactive"


def export_teachers_excel(rows: list[TeacherRead]) -> bytes:
    data = [
        [
            row.display_name or "",
            row.full_name or "",
            row.rank_name or row.rank_code or "",
            row.department_code or "",
            row.department_name or "",
            row.max_courses,
            _status_label(is_active=row.is_active, on_leave=row.on_leave),
        ]
        for row in rows
    ]
    return build_table_workbook(
        ExcelTableSpec(
            sheet_title="Faculty",
            title="Faculty",
            headers=[
                "Display name",
                "Full name",
                "Designation",
                "Department",
                "Department name",
                "Max courses",
                "Status",
            ],
            rows=data,
            column_widths=[28, 32, 22, 12, 28, 12, 12],
            center_columns=frozenset({4, 6, 7}),
        )
    )
