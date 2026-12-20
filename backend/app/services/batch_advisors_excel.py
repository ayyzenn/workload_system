"""Excel export for Batch Advisors directory."""

from __future__ import annotations

from app.schemas.batch_advisors import BatchAdvisorRead
from app.services.excel_table_export import ExcelTableSpec, build_table_workbook


def export_batch_advisors_excel(rows: list[BatchAdvisorRead]) -> bytes:
    """Flat professional sheet matching Preferences directory styling."""
    data = [
        [
            row.faculty_name or "",
            row.faculty_full_name or "",
            row.designation or "",
            row.department_code or "",
            row.department_name or "",
            row.batch_label or "",
            row.program_code or "",
            row.entry_year,
            row.notes or "",
        ]
        for row in rows
    ]
    return build_table_workbook(
        ExcelTableSpec(
            sheet_title="Batch Advisors",
            title="Batch Advisors",
            subtitle=None,
            headers=[
                "Faculty",
                "Full name",
                "Designation",
                "Department",
                "Department name",
                "Batch",
                "Program",
                "Entry year",
                "Notes",
            ],
            rows=data,
            column_widths=[28, 32, 22, 12, 28, 22, 10, 12, 36],
            center_columns=frozenset({4, 7, 8}),
        )
    )
