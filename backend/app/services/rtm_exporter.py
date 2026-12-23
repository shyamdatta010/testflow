"""Formula-safe CSV and XML-escaped ReportLab PDF exporters for Requirements Traceability Matrix."""

from __future__ import annotations

import csv
import io
from typing import Any
from xml.sax.saxutils import escape as _xml_escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from app.schemas.requirement import TraceabilityMatrixRead


def _pdf_text(value: object, limit: int = 240) -> str:
    return _xml_escape(str(value if value is not None else "")[:limit])


def _csv_safe(value: object) -> str:
    text = str(value if value is not None else "")
    if text and text[0] in {"=", "+", "-", "@", "\t", "\r"}:
        return f"'{text}"
    return text


def _fmt_pct(val: float | None) -> str:
    return f"{val}%" if val is not None else "N/A"


def export_rtm_csv(matrix: TraceabilityMatrixRead) -> bytes:
    """Export RTM summary KPIs, formulas, and full traceability rows as formula-safe CSV."""
    buf = io.StringIO()
    writer = csv.writer(buf)
    s = matrix.summary

    writer.writerow(["TestFlow Requirements Traceability Matrix (RTM)"])
    writer.writerow(["Project", _csv_safe(f"{matrix.project_key} — {matrix.project_name}")])
    writer.writerow(["Generated At (UTC)", _csv_safe(matrix.generated_at.isoformat())])
    writer.writerow(["Denominator Note", _csv_safe(s.denominator_note)])
    writer.writerow([])

    writer.writerow(["Summary Metric", "Value"])
    writer.writerow(["Active Requirements (Denominator)", s.total_requirements])
    writer.writerow(["Deprecated Requirements (Excluded)", s.deprecated_count])
    writer.writerow(["Test-Design Coverage (%)", _fmt_pct(s.test_design_coverage_pct)])
    writer.writerow(["Execution Coverage (%)", _fmt_pct(s.execution_coverage_pct)])
    writer.writerow(["Verification Coverage (%)", _fmt_pct(s.verification_coverage_pct)])
    writer.writerow(["Untested Requirements", s.untested_requirements_count])
    writer.writerow(["Requirements with Failing Tests", s.failing_requirements_count])
    writer.writerow(
        ["Requirements with Unresolved Defects", s.unresolved_defect_requirements_count]
    )
    writer.writerow([])

    writer.writerow(
        [
            "Requirement ID",
            "Title",
            "Description",
            "Category",
            "MoSCoW",
            "Priority",
            "Status",
            "Version",
            "Owner",
            "Linked Test Cases",
            "Latest Execution Results",
            "Linked Defects",
            "Coverage Status",
            "Verification Status",
        ]
    )
    for row in matrix.rows:
        tc_str = "; ".join(f"{tc.code} ({tc.title})" for tc in row.linked_test_cases) or "None"
        res_str = (
            "; ".join(
                f"{tc.code}: {tc.latest_result.status} ({tc.latest_result.run_name})"
                if tc.latest_result
                else f"{tc.code}: not_executed"
                for tc in row.linked_test_cases
            )
            or "None"
        )
        def_str = (
            "; ".join(f"{d.code} [{d.status}/{d.severity}]" for d in row.linked_defects) or "None"
        )
        writer.writerow(
            [
                _csv_safe(row.code),
                _csv_safe(row.title),
                _csv_safe(row.description),
                _csv_safe(row.category.value),
                _csv_safe(row.moscow.value),
                _csv_safe(row.priority.value),
                _csv_safe(row.status.value),
                _csv_safe(row.version),
                _csv_safe(row.owner_name or "Unassigned"),
                _csv_safe(tc_str),
                _csv_safe(res_str),
                _csv_safe(def_str),
                _csv_safe(row.coverage_status),
                _csv_safe(row.verification_status),
            ]
        )

    return buf.getvalue().encode("utf-8")


def export_rtm_pdf(matrix: TraceabilityMatrixRead) -> bytes:
    """Render a clean landscape A4 PDF Requirements Traceability Matrix using ReportLab."""
    buf = io.BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=landscape(A4),
        leftMargin=12 * mm,
        rightMargin=12 * mm,
        topMargin=12 * mm,
        bottomMargin=12 * mm,
        title=f"{matrix.project_key} Requirements Traceability Matrix",
    )
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "RTMTitle",
        parent=styles["Heading1"],
        fontSize=15,
        spaceAfter=3,
        textColor=colors.HexColor("#111827"),
    )
    h2_style = ParagraphStyle(
        "RTMH2",
        parent=styles["Heading2"],
        fontSize=10.5,
        spaceBefore=10,
        spaceAfter=4,
        textColor=colors.HexColor("#18181A"),
    )
    small_style = ParagraphStyle(
        "RTMSmall",
        parent=styles["Normal"],
        fontSize=7.5,
        leading=9.5,
        textColor=colors.HexColor("#4B5563"),
    )
    cell_style = ParagraphStyle("RTMCell", parent=styles["Normal"], fontSize=6.8, leading=8.5)

    s = matrix.summary
    story: list[Any] = [
        Paragraph(
            f"TestFlow — Requirements Traceability Matrix ({_pdf_text(matrix.project_key, 20)})",
            title_style,
        ),
        Paragraph(
            f"<b>Project:</b> {_pdf_text(matrix.project_name, 120)} | "
            f"<b>Generated (UTC):</b> {_pdf_text(matrix.generated_at.isoformat(), 40)} | "
            f"<b>Active Denominator:</b> {s.total_requirements} "
            f"(excl. {s.deprecated_count} deprecated)",
            small_style,
        ),
        Spacer(1, 6),
    ]

    kpi_rows = [
        [
            "Test-Design Cov.",
            "Execution Cov.",
            "Verification Cov.",
            "Untested",
            "Failing Tests",
            "Unresolved Defects",
        ],
        [
            _fmt_pct(s.test_design_coverage_pct),
            _fmt_pct(s.execution_coverage_pct),
            _fmt_pct(s.verification_coverage_pct),
            str(s.untested_requirements_count),
            str(s.failing_requirements_count),
            str(s.unresolved_defect_requirements_count),
        ],
    ]
    kpi_table = Table(kpi_rows, colWidths=[45 * mm] * 6)
    kpi_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#18181A")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 8),
                ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#D1D5DB")),
                ("PADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    story.append(kpi_table)

    story.append(Paragraph(f"Traceability Matrix ({len(matrix.rows)} requirement(s))", h2_style))
    if not matrix.rows:
        story.append(Paragraph("No requirements match the selected filters.", small_style))
    else:
        table_data = [
            [
                "Req ID",
                "Requirement & Category",
                "Linked Test Cases",
                "Latest Execution",
                "Linked Defects",
                "Coverage",
                "Verification",
            ]
        ]
        for row in matrix.rows[:120]:
            tc_txt = ", ".join(tc.code for tc in row.linked_test_cases) or "—"
            res_txt = row.latest_execution_summary
            def_txt = ", ".join(f"{d.code} ({d.status})" for d in row.linked_defects) or "—"
            table_data.append(
                [
                    Paragraph(_pdf_text(row.code, 32), cell_style),
                    Paragraph(
                        f"<b>{_pdf_text(row.title, 90)}</b><br/>"
                        f"{_pdf_text(row.description or '—', 130)}<br/>"
                        f"[{_pdf_text(row.category.value, 20)} · "
                        f"{_pdf_text(row.moscow.value, 20)} · v{_pdf_text(row.version, 12)}]",
                        cell_style,
                    ),
                    Paragraph(_pdf_text(tc_txt, 140), cell_style),
                    Paragraph(_pdf_text(res_txt, 120), cell_style),
                    Paragraph(_pdf_text(def_txt, 120), cell_style),
                    Paragraph(_pdf_text(row.coverage_status, 24), cell_style),
                    Paragraph(_pdf_text(row.verification_status, 24), cell_style),
                ]
            )
        rtm_table = Table(
            table_data,
            colWidths=[28 * mm, 78 * mm, 38 * mm, 36 * mm, 36 * mm, 27 * mm, 27 * mm],
            repeatRows=1,
        )
        rtm_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#18181A")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, 0), 7.5),
                    ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#D1D5DB")),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    (
                        "ROWBACKGROUNDS",
                        (0, 1),
                        (-1, -1),
                        [colors.white, colors.HexColor("#F9FAFB")],
                    ),
                    ("PADDING", (0, 0), (-1, -1), 3.2),
                ]
            )
        )
        story.append(rtm_table)

    story.append(Spacer(1, 8))
    story.append(
        Paragraph(
            f"<b>Metric Definitions:</b> {_pdf_text(s.denominator_note, 260)} "
            "A requirement is classified as <b>verified</b> ONLY when every linked test case "
            "has a latest execution result of <i>passed</i> and zero unresolved "
            "linked defects exist.",
            small_style,
        )
    )
    doc.build(story)
    return buf.getvalue()
