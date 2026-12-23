"""Professional PDF (ReportLab) and CSV report exporters from real database snapshots."""

from __future__ import annotations

import csv
import io
from typing import Any
from xml.sax.saxutils import escape as _xml_escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle


def _pdf_text(value: object, limit: int = 200) -> str:
    """Escape untrusted text for ReportLab XML Paragraph parsing."""
    return _xml_escape(str(value if value is not None else "")[:limit])


def _csv_safe(value: object) -> str:
    text = str(value if value is not None else "")
    if text and text[0] in {"=", "+", "-", "@", "\t", "\r"}:
        return f"'{text}"
    return text


def export_report_csv(snapshot: dict[str, Any]) -> bytes:
    """Export project info, execution KPIs, detailed results, failed tests & defect summary."""
    buf = io.StringIO()
    writer = csv.writer(buf)

    writer.writerow(["TestFlow QA Report"])
    writer.writerow(["Report Code", _csv_safe(snapshot.get("report_code", ""))])
    writer.writerow(["Title", _csv_safe(snapshot.get("title", ""))])
    writer.writerow(["Project", _csv_safe(snapshot.get("project_name", ""))])
    writer.writerow(["Project Key", _csv_safe(snapshot.get("project_key", ""))])
    writer.writerow(["Base URL", _csv_safe(snapshot.get("base_url", ""))])
    writer.writerow(["Generated At (UTC)", _csv_safe(snapshot.get("generated_at", ""))])
    writer.writerow([])

    writer.writerow(["Execution Summary"])
    writer.writerow(["Metric", "Value"])
    summary = snapshot.get("summary", {})
    for label, key in [
        ("Total Test Cases", "total_test_cases"),
        ("Total Test Executions", "total_test_executions"),
        ("Passed", "passed_tests"),
        ("Failed", "failed_tests"),
        ("Errors", "error_tests"),
        ("Skipped", "skipped_tests"),
        ("Pass Percentage (%)", "test_pass_percentage"),
        ("Average Duration (ms)", "average_execution_duration_ms"),
        ("Open Defects", "open_defects"),
    ]:
        val = summary.get(key)
        writer.writerow([label, "N/A" if val is None else _csv_safe(val)])
    writer.writerow([])
    rtm = snapshot.get("requirements_traceability")
    if isinstance(rtm, dict):
        writer.writerow(["Requirements Traceability Summary"])
        writer.writerow(["Metric", "Value"])
        writer.writerow(["Active Requirements (Denominator)", rtm.get("total_requirements", 0)])
        writer.writerow(["Deprecated (Excluded)", rtm.get("deprecated_requirements", 0)])
        writer.writerow(
            [
                "Test-Design Coverage (%)",
                "N/A"
                if rtm.get("req_test_design_coverage_pct") is None
                else rtm.get("req_test_design_coverage_pct"),
            ]
        )
        writer.writerow(
            [
                "Execution Coverage (%)",
                "N/A"
                if rtm.get("req_execution_coverage_pct") is None
                else rtm.get("req_execution_coverage_pct"),
            ]
        )
        writer.writerow(
            [
                "Verification Coverage (%)",
                "N/A"
                if rtm.get("req_verification_coverage_pct") is None
                else rtm.get("req_verification_coverage_pct"),
            ]
        )
        writer.writerow(["Untested Requirements", rtm.get("untested_requirements_count", 0)])
        writer.writerow(["Failing Requirements", rtm.get("failing_requirements_count", 0)])
        writer.writerow(
            [
                "Requirements w/ Unresolved Defects",
                rtm.get("unresolved_defect_requirements_count", 0),
            ]
        )
        writer.writerow([])

    writer.writerow(["Defect Summary by Severity"])
    writer.writerow(["Severity", "Count"])
    for item in snapshot.get("defects_by_severity", []):
        writer.writerow([_csv_safe(item.get("severity")), item.get("count", 0)])
    writer.writerow([])

    if snapshot.get("browser_comparison"):
        writer.writerow(["Browser comparison"])
        writer.writerow(
            ["Browser", "Passed", "Failed", "Errors", "Skipped", "Pass %", "Mean duration (ms)"]
        )
        for b in snapshot["browser_comparison"]:
            writer.writerow(
                [
                    _csv_safe(b[k])
                    for k in (
                        "browser",
                        "passed",
                        "failed",
                        "error",
                        "skipped",
                        "pass_pct",
                        "avg_duration_ms",
                    )
                ]
            )
        writer.writerow([])
    writer.writerow(["Detailed Test Results"])
    writer.writerow(
        [
            "Run",
            "Case Code",
            "Case Title",
            "Category",
            "Browser",
            "Status",
            "Duration (ms)",
            "Error",
        ]
    )
    for res in snapshot.get("results", []):
        writer.writerow(
            [
                _csv_safe(res.get("run_name")),
                _csv_safe(res.get("test_case_code")),
                _csv_safe(res.get("test_case_title")),
                _csv_safe(res.get("category")),
                _csv_safe(res.get("browser")),
                _csv_safe(res.get("status")),
                res.get("duration_ms", 0),
                _csv_safe(res.get("error_message") or ""),
            ]
        )
    writer.writerow([])

    writer.writerow(["Failed / Errored Test Cases"])
    writer.writerow(["Case Code", "Case Title", "Browser", "Status", "Error Message"])
    for res in snapshot.get("failed_results", []):
        writer.writerow(
            [
                _csv_safe(res.get("test_case_code")),
                _csv_safe(res.get("test_case_title")),
                _csv_safe(res.get("browser")),
                _csv_safe(res.get("status")),
                _csv_safe(res.get("error_message") or ""),
            ]
        )

    return buf.getvalue().encode("utf-8")


def export_report_pdf(snapshot: dict[str, Any]) -> bytes:
    """Render a clean, printable A4 PDF QA report using ReportLab."""
    buf = io.BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=A4,
        leftMargin=16 * mm,
        rightMargin=16 * mm,
        topMargin=16 * mm,
        bottomMargin=16 * mm,
        title=str(snapshot.get("title", "TestFlow QA Report")),
    )
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "TFTitle",
        parent=styles["Heading1"],
        fontSize=16,
        spaceAfter=4,
        textColor=colors.HexColor("#111827"),
    )
    h2_style = ParagraphStyle(
        "TFH2",
        parent=styles["Heading2"],
        fontSize=11,
        spaceBefore=12,
        spaceAfter=5,
        textColor=colors.HexColor("#18181A"),
    )
    small_style = ParagraphStyle(
        "TFSmall",
        parent=styles["Normal"],
        fontSize=8.5,
        textColor=colors.HexColor("#4B5563"),
    )
    cell_style = ParagraphStyle("TFCell", parent=styles["Normal"], fontSize=7.5, leading=9.5)

    story: list[Any] = [
        Paragraph(
            f"TestFlow QA Report — {_pdf_text(snapshot.get('report_code', ''), 60)}", title_style
        ),
        Paragraph(
            f"<b>{_pdf_text(snapshot.get('title', 'Execution Report'), 160)}</b> | "
            f"Project: {_pdf_text(snapshot.get('project_name', ''), 120)} "
            f"({_pdf_text(snapshot.get('project_key', ''), 20)}) | "
            f"Target: {_pdf_text(snapshot.get('base_url', ''), 200)}<br/>"
            f"Generated At (UTC): {_pdf_text(snapshot.get('generated_at', ''), 40)}",
            small_style,
        ),
        Spacer(1, 8),
    ]

    summary = snapshot.get("summary", {})
    pass_pct = summary.get("test_pass_percentage")
    pass_str = f"{pass_pct}%" if pass_pct is not None else "N/A (0 executed)"

    story.append(Paragraph("1. Execution Summary", h2_style))
    kpi_data = [
        ["Metric", "Value", "Metric", "Value"],
        [
            "Total Test Cases",
            str(summary.get("total_test_cases", 0)),
            "Total Executions",
            str(summary.get("total_test_executions", 0)),
        ],
        [
            "Passed Tests",
            str(summary.get("passed_tests", 0)),
            "Failed / Error Tests",
            f"{summary.get('failed_tests', 0)} / {summary.get('error_tests', 0)}",
        ],
        [
            "Skipped Tests",
            str(summary.get("skipped_tests", 0)),
            "Pass Percentage",
            pass_str,
        ],
        [
            "Avg Duration (ms)",
            str(summary.get("average_execution_duration_ms", 0)),
            "Open Defects",
            str(summary.get("open_defects", 0)),
        ],
    ]
    kpi_table = Table(kpi_data, colWidths=[45 * mm, 44 * mm, 45 * mm, 44 * mm])
    kpi_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#18181A")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 8.5),
                ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#D1D5DB")),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F9FAFB")]),
                ("PADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    story.append(kpi_table)

    rtm = snapshot.get("requirements_traceability")
    if isinstance(rtm, dict) and rtm.get("total_requirements", 0) > 0:
        story.append(Paragraph("1b. Requirements Traceability Coverage", h2_style))

        def _fp(val: object) -> str:
            return f"{val}%" if val is not None else "N/A"

        rtm_rows = [
            [
                "Active Reqs",
                "Test-Design %",
                "Execution %",
                "Verification %",
                "Untested",
                "Failing",
            ],
            [
                str(rtm.get("total_requirements", 0)),
                _fp(rtm.get("req_test_design_coverage_pct")),
                _fp(rtm.get("req_execution_coverage_pct")),
                _fp(rtm.get("req_verification_coverage_pct")),
                str(rtm.get("untested_requirements_count", 0)),
                str(rtm.get("failing_requirements_count", 0)),
            ],
        ]
        rtm_tbl = Table(rtm_rows, colWidths=[29.6 * mm] * 6)
        rtm_tbl.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#27272A")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("FONTSIZE", (0, 0), (-1, -1), 7.8),
                    ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                    ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#D1D5DB")),
                    ("PADDING", (0, 0), (-1, -1), 4),
                ]
            )
        )
        story.append(rtm_tbl)

    # Defect Summary
    if snapshot.get("browser_comparison"):
        story.append(Paragraph("Browser comparison", h2_style))
        for b in snapshot["browser_comparison"]:
            pct = str(b["pass_pct"]) + "%" if b["pass_pct"] is not None else "N/A"
            story.append(
                Paragraph(
                    _pdf_text(
                        f"{b['browser']} - {b['passed']} passed, {b['failed']} failed, "
                        f"{b['error']} errors, {b['skipped']} skipped | Pass {pct} "
                        f"| Mean {b['avg_duration_ms']} ms"
                    ),
                    small_style,
                )
            )
    story.append(Paragraph("2. Defect Summary", h2_style))
    sev_rows = [["Severity", "Count"]]
    for item in snapshot.get("defects_by_severity", []):
        sev_rows.append([str(item.get("severity", "")).title(), str(item.get("count", 0))])
    sev_table = Table(sev_rows, colWidths=[60 * mm, 30 * mm])
    sev_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#27272A")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTSIZE", (0, 0), (-1, -1), 8),
                ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#D1D5DB")),
                ("PADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    story.append(sev_table)

    # Failed Test Cases
    failed_list = snapshot.get("failed_results", [])
    story.append(Paragraph(f"3. Failed & Errored Test Cases ({len(failed_list)})", h2_style))
    if not failed_list:
        story.append(
            Paragraph("No failed or errored test cases in the selected scope.", small_style)
        )
    else:
        fail_rows = [["Code", "Test Case", "Status", "Error Summary"]]
        for r in failed_list[:40]:
            fail_rows.append(
                [
                    Paragraph(_pdf_text(r.get("test_case_code", "—"), 40), cell_style),
                    Paragraph(_pdf_text(r.get("test_case_title", "—"), 80), cell_style),
                    Paragraph(
                        _pdf_text(f"{r.get('browser') or ''} {r.get('status', '')}", 30), cell_style
                    ),
                    Paragraph(_pdf_text(r.get("error_message") or "—", 180), cell_style),
                ]
            )
        fail_table = Table(fail_rows, colWidths=[26 * mm, 48 * mm, 20 * mm, 84 * mm])
        fail_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#991B1B")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("FONTSIZE", (0, 0), (-1, -1), 7.5),
                    ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#D1D5DB")),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("PADDING", (0, 0), (-1, -1), 3.5),
                ]
            )
        )
        story.append(fail_table)

    # Detailed Test Results
    results_list = snapshot.get("results", [])
    story.append(Paragraph(f"4. Detailed Test Results ({len(results_list)})", h2_style))
    if not results_list:
        story.append(
            Paragraph("No test executions recorded for the selected filters.", small_style)
        )
    else:
        det_rows = [["Code", "Test Case", "Category", "Status", "Duration"]]
        for r in results_list[:80]:
            det_rows.append(
                [
                    Paragraph(_pdf_text(r.get("test_case_code", "—"), 40), cell_style),
                    Paragraph(_pdf_text(r.get("test_case_title", "—"), 70), cell_style),
                    Paragraph(_pdf_text(r.get("category", "—"), 30), cell_style),
                    Paragraph(
                        _pdf_text(f"{r.get('browser') or ''} {r.get('status', '')}", 30), cell_style
                    ),
                    Paragraph(_pdf_text(f"{r.get('duration_ms', 0)} ms", 24), cell_style),
                ]
            )
        det_table = Table(det_rows, colWidths=[28 * mm, 76 * mm, 26 * mm, 24 * mm, 24 * mm])
        det_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#18181A")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("FONTSIZE", (0, 0), (-1, -1), 7.5),
                    ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#D1D5DB")),
                    (
                        "ROWBACKGROUNDS",
                        (0, 1),
                        (-1, -1),
                        [colors.white, colors.HexColor("#F9FAFB")],
                    ),
                    ("PADDING", (0, 0), (-1, -1), 3.5),
                ]
            )
        )
        story.append(det_table)

    story.append(Spacer(1, 10))
    story.append(
        Paragraph(
            "<b>Metric Integrity Notice:</b> Pass % = passed / (passed + failed + error) × 100. "
            "No code coverage or requirements coverage score is fabricated; metrics reflect "
            "live TestFlow database records only.",
            small_style,
        )
    )

    doc.build(story)
    return buf.getvalue()
