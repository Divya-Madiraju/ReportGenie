"""Production multi-format report exporters (PDF, Excel, CSV, HTML, JSON, DOCX)."""

from __future__ import annotations

import csv
import io
import json
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List
from xml.sax.saxutils import escape as xml_escape

import xlsxwriter
from jinja2 import Environment, FileSystemLoader, select_autoescape
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter, landscape
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

TEMPLATES_DIR = Path(__file__).resolve().parents[2] / "templates"


def export_report(
    report_name: str,
    description: str,
    columns: List[str],
    rows: List[Dict[str, Any]],
    kpis: List[Dict[str, Any]],
    summary_text: str,
    output_format: str,
    output_path: Path,
) -> Path:
    fmt = output_format.lower().strip()
    output_path.parent.mkdir(parents=True, exist_ok=True)
    if fmt == "csv":
        _export_csv(columns, rows, output_path)
    elif fmt == "json":
        _export_json(report_name, description, columns, rows, kpis, summary_text, output_path)
    elif fmt in {"xlsx", "excel"}:
        _export_excel(report_name, description, columns, rows, kpis, summary_text, output_path)
    elif fmt == "html":
        _export_html(report_name, description, columns, rows, kpis, summary_text, output_path)
    elif fmt == "pdf":
        _export_pdf(report_name, description, columns, rows, kpis, summary_text, output_path)
    elif fmt == "docx":
        _export_docx(report_name, description, columns, rows, kpis, summary_text, output_path)
    else:
        raise ValueError(f"Unsupported export format: '{output_format}'")
    return output_path


def _export_csv(columns: List[str], rows: List[Dict[str, Any]], path: Path) -> None:
    with path.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=columns, extrasaction="ignore")
        writer.writeheader()
        for r in rows:
            writer.writerow({c: r.get(c, "") for c in columns})


def _export_json(
    name: str, desc: str, columns: List[str], rows: List[Dict[str, Any]], kpis: List[Dict[str, Any]], summary: str, path: Path
) -> None:
    payload = {
        "report_name": name,
        "description": desc,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "summary": summary,
        "kpis": kpis,
        "columns": columns,
        "row_count": len(rows),
        "rows": rows,
    }
    path.write_text(json.dumps(payload, indent=2, default=str), encoding="utf-8")


def _export_excel(
    name: str, desc: str, columns: List[str], rows: List[Dict[str, Any]], kpis: List[Dict[str, Any]], summary: str, path: Path
) -> None:
    wb = xlsxwriter.Workbook(str(path))
    title_fmt = wb.add_format({"bold": True, "font_size": 15, "font_color": "#0f172a"})
    sub_fmt = wb.add_format({"italic": True, "font_color": "#475569", "font_size": 10})
    hdr_fmt = wb.add_format({"bold": True, "bg_color": "#1e293b", "font_color": "#ffffff", "border": 1, "align": "left"})
    kpi_lbl = wb.add_format({"bold": True, "bg_color": "#f1f5f9", "border": 1, "font_color": "#334155"})
    kpi_val = wb.add_format({"bold": True, "font_size": 12, "border": 1, "font_color": "#0f172a"})
    cell_fmt = wb.add_format({"border": 1, "font_color": "#1e293b"})

    ws_sum = wb.add_worksheet("Executive Summary")
    ws_sum.set_column("A:A", 28)
    ws_sum.set_column("B:B", 42)
    ws_sum.write(0, 0, f"ReportGenie — {name}", title_fmt)
    ws_sum.write(1, 0, desc or f"Generated {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}", sub_fmt)
    ws_sum.write(3, 0, "Executive Summary", wb.add_format({"bold": True, "font_size": 11}))
    ws_sum.write(4, 0, summary or "No summary generated.")
    r_idx = 6
    if kpis:
        ws_sum.write(r_idx, 0, "KPI Metric", hdr_fmt)
        ws_sum.write(r_idx, 1, "Value", hdr_fmt)
        for k in kpis:
            r_idx += 1
            ws_sum.write(r_idx, 0, str(k.get("label", "")), kpi_lbl)
            ws_sum.write(r_idx, 1, str(k.get("value", "")), kpi_val)

    ws = wb.add_worksheet("Data")
    for c_idx, col in enumerate(columns):
        ws.write(0, c_idx, col, hdr_fmt)
        ws.set_column(c_idx, c_idx, max(14, min(32, len(col) + 6)))
    for r_idx, row in enumerate(rows[:10000], start=1):
        for c_idx, col in enumerate(columns):
            val = row.get(col, "")
            if isinstance(val, (int, float)) and not isinstance(val, bool):
                ws.write_number(r_idx, c_idx, val, cell_fmt)
            else:
                ws.write(r_idx, c_idx, "" if val is None else str(val), cell_fmt)
    if columns and rows:
        ws.autofilter(0, 0, min(len(rows), 10000), len(columns) - 1)
    wb.close()


def _export_html(
    name: str, desc: str, columns: List[str], rows: List[Dict[str, Any]], kpis: List[Dict[str, Any]], summary: str, path: Path
) -> None:
    env = Environment(loader=FileSystemLoader(str(TEMPLATES_DIR)), autoescape=select_autoescape(["html", "xml"]))
    tpl = env.get_template("report.html")
    html = tpl.render(
        report_name=name,
        description=desc,
        generated_at=datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
        summary=summary,
        kpis=kpis,
        columns=columns,
        rows=rows[:500],
        total_rows=len(rows),
    )
    path.write_text(html, encoding="utf-8")


def _export_pdf(
    name: str, desc: str, columns: List[str], rows: List[Dict[str, Any]], kpis: List[Dict[str, Any]], summary: str, path: Path
) -> None:
    page_size = landscape(letter) if len(columns) > 6 else letter
    doc = SimpleDocTemplate(str(path), pagesize=page_size, leftMargin=0.5 * inch, rightMargin=0.5 * inch, topMargin=0.55 * inch, bottomMargin=0.5 * inch)
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle("RGTitle", parent=styles["Title"], fontSize=18, textColor=colors.HexColor("#0f172a"), alignment=0, spaceAfter=4)
    sub_style = ParagraphStyle("RGSub", parent=styles["Normal"], fontSize=9, textColor=colors.HexColor("#475569"), spaceAfter=12)
    body_style = ParagraphStyle("RGBody", parent=styles["Normal"], fontSize=9.5, leading=13, textColor=colors.HexColor("#1e293b"), spaceAfter=10)
    section_style = ParagraphStyle("RGSec", parent=styles["Heading2"], fontSize=12, textColor=colors.HexColor("#1e3a8a"), spaceBefore=8, spaceAfter=6)

    story: List[Any] = [
        Paragraph(f"ReportGenie — {xml_escape(name)}", title_style),
        Paragraph(f"{xml_escape(desc or 'Automated Enterprise Report')} | Generated {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')} | {len(rows)} records", sub_style),
    ]
    if summary:
        story.append(Paragraph("Executive Summary", section_style))
        story.append(Paragraph(xml_escape(summary), body_style))

    if kpis:
        story.append(Paragraph("Key Performance Indicators", section_style))
        kpi_data = [[Paragraph(f"<b>{xml_escape(str(k.get('label', '')))}</b>", body_style) for k in kpis[:5]], [str(k.get("value", "")) for k in kpis[:5]]]
        kpi_tbl = Table(kpi_data, repeatRows=1)
        kpi_tbl.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#f1f5f9")),
            ("TEXTCOLOR", (0, 1), (-1, 1), colors.HexColor("#0f172a")),
            ("FONTNAME", (0, 1), (-1, 1), "Helvetica-Bold"),
            ("FONTSIZE", (0, 1), (-1, 1), 11),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#cbd5e1")),
            ("PADDING", (0, 0), (-1, -1), 7),
        ]))
        story.append(kpi_tbl)
        story.append(Spacer(1, 12))

    if columns:
        story.append(Paragraph("Report Data Table", section_style))
        visible_cols = columns[:10]
        table_data: List[List[str]] = [[c for c in visible_cols]]
        for r in rows[:150]:
            table_data.append([str(r.get(c, ""))[:42] for c in visible_cols])
        tbl = Table(table_data, repeatRows=1)
        tbl.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1e293b")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, -1), 7.5),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f8fafc")]),
            ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#cbd5e1")),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("PADDING", (0, 0), (-1, -1), 4),
        ]))
        story.append(tbl)
        if len(rows) > 150:
            story.append(Spacer(1, 6))
            story.append(Paragraph(f"Showing first 150 of {len(rows)} rows. Export CSV or Excel for the complete dataset.", sub_style))

    doc.build(story)


def _export_docx(
    name: str, desc: str, columns: List[str], rows: List[Dict[str, Any]], kpis: List[Dict[str, Any]], summary: str, path: Path
) -> None:
    """Zero-dependency valid OOXML (.docx) generator using stdlib zipfile."""

    def p_xml(text: str, bold: bool = False, size: int = 22) -> str:
        rpr = f'<w:rPr><w:sz w:val="{size}"/>' + ("<w:b/>" if bold else "") + "</w:rPr>"
        return f"<w:p><w:r>{rpr}<w:t xml:space=\"preserve\">{xml_escape(text)}</w:t></w:r></w:p>"

    parts: List[str] = [
        p_xml(f"ReportGenie — {name}", bold=True, size=34),
        p_xml(desc or f"Generated {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}", size=20),
    ]
    if summary:
        parts.append(p_xml("Executive Summary", bold=True, size=26))
        parts.append(p_xml(summary, size=21))
    if kpis:
        parts.append(p_xml("Key Performance Indicators", bold=True, size=26))
        for k in kpis:
            parts.append(p_xml(f"{k.get('label', '')}: {k.get('value', '')}", size=21))

    if columns:
        parts.append(p_xml(f"Data Preview ({min(len(rows), 50)} of {len(rows)} rows)", bold=True, size=26))
        vis = columns[:8]
        header_cells = "".join(f"<w:tc><w:p><w:r><w:rPr><w:b/><w:sz w:val=\"18\"/></w:rPr><w:t>{xml_escape(c)}</w:t></w:r></w:p></w:tc>" for c in vis)
        body_rows = []
        for r in rows[:50]:
            tds = "".join(f"<w:tc><w:p><w:r><w:rPr><w:sz w:val=\"17\"/></w:rPr><w:t>{xml_escape(str(r.get(c, ''))[:30])}</w:t></w:r></w:p></w:tc>" for c in vis)
            body_rows.append(f"<w:tr>{tds}</w:tr>")
        parts.append(f"<w:tbl><w:tblPr><w:tblBorders><w:top w:val=\"single\" w:sz=\"4\"/><w:left w:val=\"single\" w:sz=\"4\"/><w:bottom w:val=\"single\" w:sz=\"4\"/><w:right w:val=\"single\" w:sz=\"4\"/><w:insideH w:val=\"single\" w:sz=\"4\"/><w:insideV w:val=\"single\" w:sz=\"4\"/></w:tblBorders></w:tblPr><w:tr>{header_cells}</w:tr>{''.join(body_rows)}</w:tbl>")

    document_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
        f"<w:body>{''.join(parts)}<w:sectPr/></w:body></w:document>"
    )
    content_types = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        '<Default Extension="xml" ContentType="application/xml"/>'
        '<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
        "</Types>"
    )
    rels = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>'
        "</Relationships>"
    )
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", content_types)
        zf.writestr("_rels/.rels", rels)
        zf.writestr("word/document.xml", document_xml)
    path.write_bytes(buf.getvalue())
