import csv
import io
from datetime import datetime
from typing import Any, Dict, List, Optional
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import HRFlowable, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from app.utils.logger import logger


class ReportExportService:
    """
    Generates downloadable CSV data files and PDF executive business intelligence reports.
    """

    @classmethod
    def generate_csv(cls, records: List[Dict[str, Any]], columns: List[str]) -> bytes:
        """
        Exports query records to a standard UTF-8 encoded CSV byte buffer.
        """
        output = io.StringIO()
        if not columns and records:
            columns = list(records[0].keys())

        writer = csv.DictWriter(output, fieldnames=columns, extrasaction="ignore")
        writer.writeheader()
        for row in records:
            writer.writerow(row)

        return output.getvalue().encode("utf-8")

    @classmethod
    def generate_pdf_report(cls, data: Dict[str, Any]) -> bytes:
        """
        Generates a styled, publication-ready PDF report using ReportLab.
        """
        buffer = io.BytesIO()
        doc = SimpleDocTemplate(
            buffer,
            pagesize=letter,
            rightMargin=40,
            leftMargin=40,
            topMargin=40,
            bottomMargin=40,
        )

        styles = getSampleStyleSheet()

        # Custom professional styles
        title_style = ParagraphStyle(
            "DocTitle",
            parent=styles["Heading1"],
            fontSize=22,
            leading=26,
            textColor=colors.HexColor("#0f172a"),
            fontName="Helvetica-Bold",
        )

        subtitle_style = ParagraphStyle(
            "DocSubtitle",
            parent=styles["Normal"],
            fontSize=10,
            leading=14,
            textColor=colors.HexColor("#64748b"),
        )

        heading_style = ParagraphStyle(
            "SectionHeading",
            parent=styles["Heading2"],
            fontSize=13,
            leading=17,
            textColor=colors.HexColor("#1e293b"),
            fontName="Helvetica-Bold",
            spaceBefore=12,
            spaceAfter=6,
        )

        body_style = ParagraphStyle(
            "Body",
            parent=styles["Normal"],
            fontSize=9.5,
            leading=13.5,
            textColor=colors.HexColor("#334155"),
        )

        direct_answer_style = ParagraphStyle(
            "DirectAnswer",
            parent=styles["Normal"],
            fontSize=11,
            leading=15,
            textColor=colors.HexColor("#0284c7"),
            fontName="Helvetica-Bold",
        )

        code_style = ParagraphStyle(
            "CodeBlock",
            parent=styles["Normal"],
            fontSize=8,
            leading=11,
            fontName="Courier",
            textColor=colors.HexColor("#0f766e"),
        )

        elements = []

        # 1. Header Banner
        elements.append(Paragraph("AURORA Executive Analytics Report", title_style))
        now_str = datetime.now().strftime("%B %d, %Y - %H:%M UTC")
        elements.append(Paragraph(f"Autonomous BI & Insights Engine • Olist Brazilian E-Commerce • Generated: {now_str}", subtitle_style))
        elements.append(HRFlowable(width="100%", thickness=1.5, color=colors.HexColor("#38bdf8"), spaceBefore=8, spaceAfter=14))

        # 2. Research Question
        question = data.get("question", "Business Analysis")
        elements.append(Paragraph(f"<b>Business Inquiry:</b> {question}", body_style))
        elements.append(Spacer(1, 10))

        # 3. Direct Answer Box
        direct_answer = data.get("direct_answer", "Analysis complete.")
        box_data = [[
            Paragraph("<b>EXECUTIVE SUMMARY & DIRECT ANSWER:</b>", ParagraphStyle("H", parent=body_style, textColor=colors.HexColor("#0369a1"), fontName="Helvetica-Bold")),
        ], [
            Paragraph(direct_answer, direct_answer_style),
        ]]
        answer_table = Table(box_data, colWidths=[532])
        answer_table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#f0f9ff")),
            ("BOX", (0, 0), (-1, -1), 1, colors.HexColor("#bae6fd")),
            ("PADDING", (0, 0), (-1, -1), 10),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ]))
        elements.append(answer_table)
        elements.append(Spacer(1, 14))

        # 4. Key Empirical Insights
        key_insights = data.get("key_insights", [])
        if key_insights:
            elements.append(Paragraph("Key Empirical Insights", heading_style))
            for ins in key_insights:
                bullet_text = f"• {ins}"
                elements.append(Paragraph(bullet_text, body_style))
                elements.append(Spacer(1, 4))
            elements.append(Spacer(1, 8))

        # 5. Strategic Business Implications
        implications = data.get("business_implications", [])
        if implications:
            elements.append(Paragraph("Strategic Business Implications", heading_style))
            for imp in implications:
                bullet_text = f"▸ <b>Action Item:</b> {imp}"
                elements.append(Paragraph(bullet_text, body_style))
                elements.append(Spacer(1, 4))
            elements.append(Spacer(1, 8))

        # 6. Trends & Anomalies
        trends = data.get("trends_and_patterns")
        anomalies = data.get("anomalies", [])
        if trends or anomalies:
            elements.append(Paragraph("Observed Trajectory & Statistical Anomalies", heading_style))
            if trends:
                elements.append(Paragraph(f"<b>Trajectory:</b> {trends}", body_style))
                elements.append(Spacer(1, 4))
            for anom in anomalies:
                desc = anom if isinstance(anom, str) else anom.get("description", str(anom))
                elements.append(Paragraph(f"⚠ <b>Anomaly Flag:</b> {desc}", body_style))
                elements.append(Spacer(1, 3))
            elements.append(Spacer(1, 8))

        # 7. Executed SQLite Query
        sql_query = data.get("generated_sql", "")
        if sql_query:
            elements.append(Paragraph("Executed SQL Statement (SQLGlot Verified)", heading_style))
            sql_data = [[Paragraph(sql_query.replace("\n", "<br/>"), code_style)]]
            sql_table = Table(sql_data, colWidths=[532])
            sql_table.setStyle(TableStyle([
                ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#f8fafc")),
                ("BOX", (0, 0), (-1, -1), 1, colors.HexColor("#e2e8f0")),
                ("PADDING", (0, 0), (-1, -1), 8),
            ]))
            elements.append(sql_table)
            elements.append(Spacer(1, 12))

        # 8. Sample Results Table
        records = data.get("records", [])
        columns_list = data.get("columns", [])
        if records and columns_list:
            elements.append(Paragraph("Tabular Results Sample (First 10 Records)", heading_style))
            top_records = records[:10]
            display_cols = columns_list[:5]  # Limit to 5 columns for PDF width

            table_rows = [display_cols]
            for row in top_records:
                row_vals = []
                for col in display_cols:
                    val = row.get(col, "")
                    if isinstance(val, float):
                        row_vals.append(f"{val:,.2f}")
                    else:
                        row_vals.append(str(val)[:28])
                table_rows.append(row_vals)

            col_width = 532 / len(display_cols)
            res_table = Table(table_rows, colWidths=[col_width] * len(display_cols))
            res_table.setStyle(TableStyle([
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0f172a")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 7.5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#cbd5e1")),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f8fafc")]),
            ]))
            elements.append(res_table)
            elements.append(Spacer(1, 14))

        # 9. Follow-Up Questions
        suggested = data.get("suggested_questions", [])
        if suggested:
            elements.append(Paragraph("Recommended Follow-Up Inquiries", heading_style))
            for q in suggested:
                elements.append(Paragraph(f"• {q}", body_style))
                elements.append(Spacer(1, 3))

        # Build PDF
        doc.build(elements)
        buffer.seek(0)
        return buffer.getvalue()


report_export_service = ReportExportService()

