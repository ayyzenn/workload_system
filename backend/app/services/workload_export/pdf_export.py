"""Export generated workload to PDF resembling Final + Overall sheets."""

from __future__ import annotations

from io import BytesIO

from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from app.services.workload_generation.models import GeneratedWorkload

HEADER_BG = colors.Color(31 / 255, 78 / 255, 121 / 255)
ALT_BG = colors.Color(234 / 255, 242 / 255, 248 / 255)
GRID = colors.Color(140 / 255, 140 / 255, 140 / 255)


def export_workload_pdf(workload: GeneratedWorkload) -> bytes:
    buffer = BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=landscape(A4),
        leftMargin=12 * mm,
        rightMargin=12 * mm,
        topMargin=12 * mm,
        bottomMargin=12 * mm,
        title=f"Workload Final — {workload.term_name}",
    )
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "WorkloadTitle",
        parent=styles["Heading1"],
        fontName="Helvetica-Bold",
        fontSize=14,
        textColor=HEADER_BG,
        spaceAfter=8,
        alignment=TA_LEFT,
    )
    subtitle_style = ParagraphStyle(
        "WorkloadSub",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=9,
        textColor=colors.HexColor("#445566"),
        spaceAfter=10,
    )
    cell_style = ParagraphStyle(
        "Cell",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=8,
        leading=10,
    )

    story: list = []
    story.append(Paragraph(f"Workload Final For {workload.term_name}", title_style))
    story.append(
        Paragraph(
            f"Generated from primary teaching assignments · "
            f"{len(workload.people)} people · "
            f"{workload.unassigned_offering_count} unassigned offerings",
            subtitle_style,
        )
    )
    story.append(_final_table(workload, cell_style))
    story.append(PageBreak())
    story.append(Paragraph("Workload Overall", title_style))
    story.append(
        Paragraph(
            "Per-person course titles (Course-1 … Course-4) derived like Excel VLOOKUP slots",
            subtitle_style,
        )
    )
    story.append(_overall_table(workload, cell_style))

    doc.build(story)
    return buffer.getvalue()


def _p(text: object, style: ParagraphStyle) -> Paragraph:
    value = "" if text is None else str(text)
    value = (
        value.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
    )
    return Paragraph(value, style)


def _final_table(workload: GeneratedWorkload, cell_style: ParagraphStyle) -> Table:
    headers = [
        "S.No",
        "Name",
        "Designation",
        "No.",
        "Code",
        "Course Title",
        "Section",
        "Type",
        "Crds",
        "Stds",
        "Total",
    ]
    data: list[list] = [[_p(h, cell_style) for h in headers]]

    # Avoid ReportLab SPAN merges: spanned blocks prevent table row-splitting and
    # blow up large workloads with LayoutError ("too large on page").
    for person in workload.people:
        for offset, slot in enumerate(person.slots):
            title = slot.course_title or ""
            if slot.load_message and slot.load_level in {"visiting", "error"}:
                title = f"→ {slot.load_message}  {title}".strip()
            data.append(
                [
                    _p(person.serial_no if offset == 0 else "", cell_style),
                    _p(person.name if offset == 0 else "", cell_style),
                    _p(person.designation if offset == 0 else "", cell_style),
                    _p(slot.course_no, cell_style),
                    _p(slot.course_code or "", cell_style),
                    _p(title, cell_style),
                    _p(slot.section_code or "", cell_style),
                    _p(slot.course_type or "", cell_style),
                    _p(
                        f"{slot.credit_hours:g}" if slot.credit_hours is not None else "",
                        cell_style,
                    ),
                    _p(slot.students if slot.students is not None else "", cell_style),
                    _p(
                        f"{person.total_credit_hours:g}" if offset == 0 else "",
                        cell_style,
                    ),
                ]
            )

    table = Table(
        data,
        repeatRows=1,
        colWidths=[22, 85, 80, 22, 45, 150, 45, 70, 30, 30, 35],
    )
    style_commands = [
        ("BACKGROUND", (0, 0), (-1, 0), HEADER_BG),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("ALIGN", (0, 0), (-1, 0), "CENTER"),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("GRID", (0, 0), (-1, -1), 0.4, GRID),
        ("LEFTPADDING", (0, 0), (-1, -1), 3),
        ("RIGHTPADDING", (0, 0), (-1, -1), 3),
        ("TOPPADDING", (0, 0), (-1, -1), 3),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
        ("ALIGN", (0, 1), (0, -1), "CENTER"),
        ("ALIGN", (3, 1), (3, -1), "CENTER"),
        ("ALIGN", (8, 1), (10, -1), "CENTER"),
    ]
    # Alternating faculty block shading
    row_cursor = 1
    for person in workload.people:
        block_len = len(person.slots)
        if person.serial_no % 2 == 0:
            style_commands.append(
                (
                    "BACKGROUND",
                    (0, row_cursor),
                    (-1, row_cursor + block_len - 1),
                    ALT_BG,
                )
            )
        row_cursor += block_len

    table.setStyle(TableStyle(style_commands))
    return table


def _overall_table(workload: GeneratedWorkload, cell_style: ParagraphStyle) -> Table:
    headers = [
        "S.No",
        "Name",
        "Designation",
        "Pref1",
        "Course-1",
        "Course-2",
        "Course-3",
        "Course-4",
    ]
    data: list[list] = [[_p(h, cell_style) for h in headers]]
    for person in workload.people:
        titles = [s.course_title for s in person.slots if s.course_title]
        data.append(
            [
                _p(person.serial_no, cell_style),
                _p(person.name, cell_style),
                _p(person.designation, cell_style),
                _p(person.pref1_count, cell_style),
                _p(titles[0] if len(titles) > 0 else "", cell_style),
                _p(titles[1] if len(titles) > 1 else "", cell_style),
                _p(titles[2] if len(titles) > 2 else "", cell_style),
                _p(titles[3] if len(titles) > 3 else "", cell_style),
            ]
        )

    table = Table(
        data,
        repeatRows=1,
        colWidths=[28, 100, 95, 35, 120, 120, 120, 120],
    )
    table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), HEADER_BG),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("ALIGN", (0, 0), (-1, 0), "CENTER"),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("GRID", (0, 0), (-1, -1), 0.4, GRID),
                ("ALIGN", (0, 1), (0, -1), "CENTER"),
                ("ALIGN", (3, 1), (3, -1), "CENTER"),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, ALT_BG]),
                ("LEFTPADDING", (0, 0), (-1, -1), 3),
                ("RIGHTPADDING", (0, 0), (-1, -1), 3),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    return table
