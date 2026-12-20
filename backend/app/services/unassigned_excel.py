"""Excel export for unassigned Preference 1 offerings."""

from __future__ import annotations

from app.services.excel_table_export import ExcelTableSpec, build_table_workbook
from app.services.workload_generation.models import WorkloadUnassignedOffering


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


def _group_label(group: str | None) -> str:
    if group == "repeat":
        return "Repeat"
    if group == "ms_cs":
        return "MS (CS)"
    if group == "ms_ds":
        return "MS (DS)"
    if group == "graduate":
        return "MS (CS)"
    if group == "regular":
        return "Regular"
    return (group or "").strip()


def export_unassigned_excel(
    rows: list[WorkloadUnassignedOffering],
    *,
    term_name: str,
) -> bytes:
    data = [
        [
            row.course_code or "",
            row.course_title or "",
            row.section_code or "",
            row.course_type or "",
            _format_credits(row.credit_hours),
            row.students if row.students is not None else "",
            _group_label(row.offering_group),
            row.batch_label or "",
        ]
        for row in rows
    ]
    return build_table_workbook(
        ExcelTableSpec(
            sheet_title="Unassigned",
            title=f"Unassigned courses — {term_name}",
            headers=[
                "Code",
                "Course",
                "Section",
                "Type",
                "Cr.",
                "Students",
                "Group",
                "Batch",
            ],
            rows=data,
            column_widths=[14, 40, 12, 16, 8, 10, 12, 22],
            center_columns=frozenset({1, 3, 5, 6, 7}),
        )
    )
