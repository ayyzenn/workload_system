"""Export generated workload to an Excel workbook resembling Overall + Final sheets."""

from __future__ import annotations

from dataclasses import replace
from io import BytesIO

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

from app.services.workload_generation.models import GeneratedWorkload, WorkloadPersonBlock

_DEPARTMENT_ALIASES = {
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


def _normalize_department_code(value: str | None) -> str | None:
    if value is None:
        return None
    code = value.strip().upper().replace(" ", "_").replace("-", "_")
    if not code or code in {"ALL", "*"}:
        return None
    return _DEPARTMENT_ALIASES.get(code, code)


def _filter_workload_by_department(
    workload: GeneratedWorkload,
    department_code: str | None,
) -> GeneratedWorkload:
    code = _normalize_department_code(department_code)
    if code is None:
        return workload
    people: list[WorkloadPersonBlock] = []
    serial = 0
    for person in workload.people:
        person_code = (person.department_code or "").strip().upper()
        if person_code != code:
            continue
        serial += 1
        people.append(replace(person, serial_no=serial))
    return replace(workload, people=people)


def export_workload_excel(
    workload: GeneratedWorkload,
    *,
    department_code: str | None = None,
) -> bytes:
    scoped = _filter_workload_by_department(workload, department_code)
    wb = Workbook()
    overall_ws = wb.active
    overall_ws.title = "Workload-Overall"
    _build_overall_sheet(overall_ws, scoped)

    final_ws = wb.create_sheet("Workload-Final", 0)
    _build_final_sheet(final_ws, scoped, department_code=department_code)

    buffer = BytesIO()
    wb.save(buffer)
    return buffer.getvalue()


def _thin_border() -> Border:
    side = Side(style="thin", color="FF8A8A8A")
    return Border(left=side, right=side, top=side, bottom=side)


def _header_fill() -> PatternFill:
    return PatternFill("solid", fgColor="FF1F4E79")


def _header_font() -> Font:
    return Font(bold=True, color="FFFFFFFF", name="Calibri", size=11)


def _title_font() -> Font:
    return Font(bold=True, name="Calibri", size=14, color="FF1F4E79")


def _build_overall_sheet(ws, workload: GeneratedWorkload) -> None:
    border = _thin_border()

    ws.merge_cells("B1:I1")
    ws["B1"] = "Workload Overall"
    ws["B1"].font = _title_font()
    ws["B1"].alignment = Alignment(horizontal="left", vertical="center")

    ws["F2"] = 1
    ws["G2"] = 2
    ws["H2"] = 3
    ws["I2"] = 4

    headers = [
        "S. No",
        "Name",
        "Designation",
        "Pref 1",
        "Pref 2",
        "Course-1",
        "Course-2",
        "Course-3",
        "Course-4",
    ]
    for col, header in enumerate(headers, start=1):
        cell = ws.cell(3, col, header)
        cell.fill = _header_fill()
        cell.font = _header_font()
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        cell.border = border

    for person in workload.people:
        row_idx = 3 + person.serial_no
        titles = [slot.course_title for slot in person.slots if slot.course_title]
        values = [
            person.serial_no,
            person.name,
            person.designation,
            person.pref1_count or "",
            person.pref2_count or "",
            titles[0] if len(titles) > 0 else "",
            titles[1] if len(titles) > 1 else "",
            titles[2] if len(titles) > 2 else "",
            titles[3] if len(titles) > 3 else "",
        ]
        for col, value in enumerate(values, start=1):
            cell = ws.cell(row_idx, col, value)
            cell.border = border
            cell.alignment = Alignment(vertical="center", wrap_text=True)
            if col >= 4:
                cell.alignment = Alignment(
                    horizontal="center",
                    vertical="center",
                    wrap_text=True,
                )

    widths = [8, 28, 24, 10, 10, 28, 28, 28, 28]
    for idx, width in enumerate(widths, start=1):
        ws.column_dimensions[get_column_letter(idx)].width = width
    ws.row_dimensions[1].height = 24
    ws.row_dimensions[3].height = 30
    ws.freeze_panes = "A4"


def _build_final_sheet(
    ws,
    workload: GeneratedWorkload,
    *,
    department_code: str | None = None,
) -> None:
    border = _thin_border()
    alt_fill = PatternFill("solid", fgColor="FFEAF2F8")
    visiting_fill = PatternFill("solid", fgColor="FFFFF4E5")
    error_fill = PatternFill("solid", fgColor="FFFDECEC")

    dept = _normalize_department_code(department_code)
    title = f"Workload Final For {workload.term_name}"
    if dept:
        title = f"{title} ({dept})"

    ws.merge_cells("A1:L1")
    ws["A1"] = title
    ws["A1"].font = _title_font()
    ws["A1"].alignment = Alignment(horizontal="left", vertical="center")

    for col, num in enumerate(range(1, min(workload.max_slots, 7) + 1), start=5):
        ws.cell(2, col, num)

    headers = [
        "S. No.",
        "NOSHOW",
        "Name",
        "Designation",
        "Course No.",
        "Code",
        "Course Title",
        "Section",
        "Course Type",
        "Crds",
        "No. of Stds",
        "Total Cr.hrs",
    ]
    for col, header in enumerate(headers, start=1):
        cell = ws.cell(3, col, header)
        cell.fill = _header_fill()
        cell.font = _header_font()
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        cell.border = border

    current_row = 4
    for person in workload.people:
        block_start = current_row
        render_slots = person.slots
        block_end = block_start + len(render_slots) - 1
        use_alt = person.serial_no % 2 == 0

        for offset, slot in enumerate(render_slots):
            row_idx = block_start + offset
            title_cell = slot.course_title or ""
            if slot.load_message and slot.load_level in {"visiting", "error"}:
                title_cell = f"→ {slot.load_message}  {title_cell}".strip()
            row_values = [
                person.serial_no if offset == 0 else None,
                person.name if offset == 0 else None,
                person.name if offset == 0 else None,
                person.designation if offset == 0 else None,
                slot.course_no,
                slot.course_code or "",
                title_cell,
                slot.section_code or "",
                slot.course_type or "",
                float(slot.credit_hours) if slot.credit_hours is not None else "",
                slot.students if slot.students is not None else "",
                float(person.total_credit_hours) if offset == 0 else "",
            ]
            row_fill = None
            if slot.load_level == "error":
                row_fill = error_fill
            elif slot.load_level == "visiting":
                row_fill = visiting_fill
            elif use_alt:
                row_fill = alt_fill
            for col, value in enumerate(row_values, start=1):
                cell = ws.cell(row_idx, col, value)
                cell.border = border
                cell.alignment = Alignment(vertical="center", wrap_text=True)
                if row_fill is not None:
                    cell.fill = row_fill
                if col in {1, 5, 10, 11, 12}:
                    cell.alignment = Alignment(
                        horizontal="center",
                        vertical="center",
                        wrap_text=True,
                    )

        if block_end > block_start:
            for col in (1, 2, 3, 4, 12):
                ws.merge_cells(
                    start_row=block_start,
                    start_column=col,
                    end_row=block_end,
                    end_column=col,
                )
                cell = ws.cell(block_start, col)
                cell.alignment = Alignment(
                    horizontal="center" if col in {1, 12} else "left",
                    vertical="center",
                    wrap_text=True,
                )

        current_row = block_end + 2

    widths = [8, 18, 22, 22, 11, 12, 40, 12, 18, 8, 12, 12]
    for idx, width in enumerate(widths, start=1):
        ws.column_dimensions[get_column_letter(idx)].width = width
    ws.row_dimensions[1].height = 26
    ws.row_dimensions[3].height = 32
    ws.freeze_panes = "A4"
    ws.column_dimensions["B"].hidden = True
