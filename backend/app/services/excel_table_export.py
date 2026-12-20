"""Shared professional Excel table layout for directory-style exports.

Preferences board and Workload keep domain-specific layouts, but reuse these
style tokens so navy headers, zebra rows, and borders stay consistent.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime
from io import BytesIO
from typing import Any
from zoneinfo import ZoneInfo

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.worksheet import Worksheet

_PK_TZ = ZoneInfo("Asia/Karachi")

HEADER_FILL = PatternFill("solid", fgColor="1F4E79")
HEADER_FONT = Font(bold=True, color="FFFFFF", size=11)
TITLE_FONT = Font(bold=True, size=16, color="1F4E79")
SUBTITLE_FONT = Font(size=10, color="475569")
SECTION_FILL = PatternFill("solid", fgColor="D6E3F0")
SECTION_FONT = Font(bold=True, size=11, color="1F2937")
ZEBRA_FILL = PatternFill("solid", fgColor="F8FAFC")
THIN_BORDER = Border(
    left=Side(style="thin", color="CBD5E1"),
    right=Side(style="thin", color="CBD5E1"),
    top=Side(style="thin", color="CBD5E1"),
    bottom=Side(style="thin", color="CBD5E1"),
)
CENTER = Alignment(horizontal="center", vertical="center", wrap_text=True)
LEFT = Alignment(horizontal="left", vertical="center", wrap_text=True)


@dataclass(frozen=True)
class ExcelTableSpec:
    """Flat sheet: title + subtitle + header + data rows."""

    sheet_title: str
    title: str
    headers: Sequence[str]
    rows: Sequence[Sequence[Any]]
    column_widths: Sequence[float]
    subtitle: str | None = None
    """If omitted, built as ``Exported {stamp} · N rows``."""
    center_columns: frozenset[int] | None = None
    """1-based column indexes centered (S. No., codes, years, …)."""
    landscape: bool = True
    include_serial: bool = True
    """Prepend an ``S. No.`` column when True (rows should not include it)."""


def export_stamp() -> str:
    return datetime.now(_PK_TZ).strftime("%Y-%m-%d %I:%M:%S %p %Z").strip()


def _default_subtitle(row_count: int) -> str:
    noun = "row" if row_count == 1 else "rows"
    return f"Exported {export_stamp()} · {row_count} {noun}"


def _write_title_block(
    ws: Worksheet,
    *,
    title: str,
    subtitle: str,
    col_count: int,
) -> int:
    """Write title + subtitle; return header row index (4)."""
    ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=col_count)
    title_cell = ws.cell(row=1, column=1, value=title)
    title_cell.font = TITLE_FONT
    title_cell.alignment = Alignment(horizontal="left", vertical="center")

    ws.merge_cells(start_row=2, start_column=1, end_row=2, end_column=col_count)
    subtitle_cell = ws.cell(row=2, column=1, value=subtitle)
    subtitle_cell.font = SUBTITLE_FONT
    subtitle_cell.alignment = Alignment(horizontal="left", vertical="center")

    ws.row_dimensions[1].height = 26
    ws.row_dimensions[2].height = 18
    return 4


def build_table_workbook(spec: ExcelTableSpec) -> bytes:
    """Build a single-sheet workbook matching Preferences directory styling."""
    headers = list(spec.headers)
    data_rows = [list(row) for row in spec.rows]
    if spec.include_serial:
        headers = ["S. No.", *headers]
        data_rows = [[index, *row] for index, row in enumerate(data_rows, start=1)]

    col_count = len(headers)
    if col_count == 0:
        raise ValueError("Excel export requires at least one column")

    center_cols = set(spec.center_columns or ())
    if spec.include_serial:
        center_cols = {1, *(index + 1 for index in center_cols)}

    widths = list(spec.column_widths)
    if spec.include_serial:
        widths = [8, *widths]
    while len(widths) < col_count:
        widths.append(16)
    widths = widths[:col_count]

    wb = Workbook()
    ws = wb.active
    ws.title = spec.sheet_title[:31]

    subtitle = spec.subtitle or _default_subtitle(len(data_rows))
    header_row = _write_title_block(
        ws,
        title=spec.title,
        subtitle=subtitle,
        col_count=col_count,
    )

    for col_idx, header in enumerate(headers, start=1):
        cell = ws.cell(row=header_row, column=col_idx, value=header)
        cell.font = HEADER_FONT
        cell.fill = HEADER_FILL
        cell.alignment = CENTER
        cell.border = THIN_BORDER
    ws.row_dimensions[header_row].height = 24

    row_idx = header_row + 1
    for serial, values in enumerate(data_rows, start=1):
        zebra = serial % 2 == 0
        for col_idx, value in enumerate(values, start=1):
            cell = ws.cell(row=row_idx, column=col_idx, value=value)
            cell.border = THIN_BORDER
            cell.alignment = CENTER if col_idx in center_cols else LEFT
            if zebra:
                cell.fill = ZEBRA_FILL
        ws.row_dimensions[row_idx].height = 18
        row_idx += 1

    for idx, width in enumerate(widths, start=1):
        ws.column_dimensions[get_column_letter(idx)].width = width

    ws.freeze_panes = f"A{header_row + 1}"
    last_data = max(header_row, row_idx - 1)
    ws.auto_filter.ref = f"A{header_row}:{get_column_letter(col_count)}{last_data}"
    ws.print_title_rows = f"{header_row}:{header_row}"
    if spec.landscape:
        ws.page_setup.orientation = "landscape"
    ws.page_setup.fitToPage = True
    ws.page_setup.fitToWidth = 1
    ws.page_setup.fitToHeight = 0

    buffer = BytesIO()
    wb.save(buffer)
    return buffer.getvalue()
