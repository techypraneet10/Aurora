"""
AURORA Document Exporter
Generates professional .docx and .pdf documents from AURORA_SYSTEM_DOCUMENTATION.md
"""

import os
import re
from docx import Document
from docx.shared import Inches, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_ALIGN_VERTICAL
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn

from reportlab.lib.pagesizes import letter
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak, Preformatted, KeepTogether
)
from reportlab.pdfgen import canvas

def set_cell_background(cell, hex_color):
    tcPr = cell._tc.get_or_add_tcPr()
    shd = parse_xml(f'<w:shd {nsdecls("w")} w:fill="{hex_color}"/>')
    tcPr.append(shd)

def set_cell_margins(cell, top=100, bottom=100, left=150, right=150):
    tcPr = cell._tc.get_or_add_tcPr()
    tcMar = parse_xml(
        f'<w:tcMar {nsdecls("w")}>'
        f'<w:top w:w="{top}" w:type="dxa"/>'
        f'<w:bottom w:w="{bottom}" w:type="dxa"/>'
        f'<w:left w:w="{left}" w:type="dxa"/>'
        f'<w:right w:w="{right}" w:type="dxa"/>'
        f'</w:tcMar>'
    )
    tcPr.append(tcMar)

def generate_docx(md_path, docx_path):
    doc = Document()
    
    # Page Margins
    sections = doc.sections
    for s in sections:
        s.top_margin = Inches(0.8)
        s.bottom_margin = Inches(0.8)
        s.left_margin = Inches(0.8)
        s.right_margin = Inches(0.8)
        
    with open(md_path, 'r', encoding='utf-8') as f:
        content = f.read()
        
    # Title & Header
    title_p = doc.add_paragraph()
    title_run = title_p.add_run("AURORA: Automated Universal Reasoning & Orchestration for Relational Analytics")
    title_run.font.size = Pt(22)
    title_run.font.bold = True
    title_run.font.color.rgb = RGBColor(15, 23, 42) # Slate 900
    title_p.paragraph_format.space_after = Pt(4)
    
    sub_p = doc.add_paragraph()
    sub_run = sub_p.add_run("Comprehensive System Architecture, Technical Deep-Dive & Engineering Guide")
    sub_run.font.size = Pt(13)
    sub_run.font.italic = True
    sub_run.font.color.rgb = RGBColor(37, 99, 235) # Blue 600
    sub_p.paragraph_format.space_after = Pt(18)

    # Parse markdown line by line
    lines = content.split('\n')
    i = 0
    in_code_block = False
    code_buffer = []
    in_table = False
    table_rows = []
    
    while i < len(lines):
        line = lines[i]
        
        # Skip top markdown header if redundant
        if i < 4 and (line.startswith("# AURORA") or line.startswith("**Comprehensive")):
            i += 1
            continue
            
        # Code block handling
        if line.strip().startswith('```'):
            if in_code_block:
                # Flush code block
                code_text = '\n'.join(code_buffer)
                p = doc.add_paragraph()
                p.paragraph_format.left_indent = Inches(0.2)
                p.paragraph_format.right_indent = Inches(0.2)
                p.paragraph_format.space_before = Pt(4)
                p.paragraph_format.space_after = Pt(8)
                run = p.add_run(code_text)
                run.font.name = 'Consolas'
                run.font.size = Pt(8.5)
                run.font.color.rgb = RGBColor(30, 41, 59)
                code_buffer = []
                in_code_block = False
            else:
                in_code_block = True
                code_buffer = []
            i += 1
            continue
            
        if in_code_block:
            code_buffer.append(line)
            i += 1
            continue
            
        # Table handling
        if '|' in line and not line.strip().startswith('```'):
            parts = [c.strip() for c in line.split('|')[1:-1]]
            if len(parts) > 0 and all(set(c).issubset({'-', ':', ' '}) for c in parts):
                # Separator line, ignore
                i += 1
                continue
            if len(parts) > 0:
                table_rows.append(parts)
                in_table = True
                i += 1
                continue
        elif in_table:
            # End of table, render it
            if table_rows:
                num_cols = max(len(r) for r in table_rows)
                t = doc.add_table(rows=len(table_rows), cols=num_cols)
                t.alignment = WD_TABLE_ALIGNMENT.CENTER
                for r_idx, row_data in enumerate(table_rows):
                    for c_idx, cell_value in enumerate(row_data):
                        if c_idx < num_cols:
                            cell = t.cell(r_idx, c_idx)
                            # Clean markdown bold/italics
                            clean_val = cell_value.replace('**', '').replace('*', '').replace('<br>', '\n')
                            cell.text = clean_val
                            p = cell.paragraphs[0]
                            p.paragraph_format.space_before = Pt(2)
                            p.paragraph_format.space_after = Pt(2)
                            run = p.runs[0] if p.runs else p.add_run(clean_val)
                            run.font.name = 'Segoe UI'
                            run.font.size = Pt(9)
                            if r_idx == 0:
                                run.font.bold = True
                                run.font.color.rgb = RGBColor(255, 255, 255)
                                set_cell_background(cell, "1E293B") # Dark Slate
                            else:
                                if r_idx % 2 == 1:
                                    set_cell_background(cell, "F8FAFC")
                                else:
                                    set_cell_background(cell, "FFFFFF")
                            set_cell_margins(cell, top=60, bottom=60, left=100, right=100)
                doc.add_paragraph().paragraph_format.space_after = Pt(8)
            table_rows = []
            in_table = False

        # Headings
        if line.startswith('## '):
            h = doc.add_paragraph()
            h.paragraph_format.space_before = Pt(14)
            h.paragraph_format.space_after = Pt(4)
            h.paragraph_format.keep_with_next = True
            run = h.add_run(line[3:].strip())
            run.font.size = Pt(15)
            run.font.bold = True
            run.font.color.rgb = RGBColor(15, 23, 42)
        elif line.startswith('### '):
            h = doc.add_paragraph()
            h.paragraph_format.space_before = Pt(10)
            h.paragraph_format.space_after = Pt(3)
            h.paragraph_format.keep_with_next = True
            run = h.add_run(line[4:].strip())
            run.font.size = Pt(12)
            run.font.bold = True
            run.font.color.rgb = RGBColor(37, 99, 235)
        elif line.startswith('#### '):
            h = doc.add_paragraph()
            h.paragraph_format.space_before = Pt(8)
            h.paragraph_format.space_after = Pt(2)
            h.paragraph_format.keep_with_next = True
            run = h.add_run(line[5:].strip())
            run.font.size = Pt(10.5)
            run.font.bold = True
            run.font.color.rgb = RGBColor(51, 65, 85)
        elif line.startswith('---'):
            # Horizontal rule / spacer
            p = doc.add_paragraph()
            p.paragraph_format.space_after = Pt(6)
        elif line.strip().startswith('* ') or line.strip().startswith('- '):
            p = doc.add_paragraph(style='List Bullet')
            p.paragraph_format.space_before = Pt(1)
            p.paragraph_format.space_after = Pt(2)
            bullet_text = line.strip()[2:]
            # Format simple bold inside bullet
            parts = re.split(r'(\*\*.*?\*\*)', bullet_text)
            for part in parts:
                if part.startswith('**') and part.endswith('**'):
                    r = p.add_run(part[2:-2])
                    r.font.bold = True
                    r.font.color.rgb = RGBColor(15, 23, 42)
                else:
                    r = p.add_run(part)
                    r.font.color.rgb = RGBColor(51, 65, 85)
                r.font.size = Pt(10)
        elif re.match(r'^\d+\.\s', line.strip()):
            p = doc.add_paragraph(style='List Number')
            p.paragraph_format.space_before = Pt(1)
            p.paragraph_format.space_after = Pt(2)
            num_text = re.sub(r'^\d+\.\s', '', line.strip())
            parts = re.split(r'(\*\*.*?\*\*)', num_text)
            for part in parts:
                if part.startswith('**') and part.endswith('**'):
                    r = p.add_run(part[2:-2])
                    r.font.bold = True
                    r.font.color.rgb = RGBColor(15, 23, 42)
                else:
                    r = p.add_run(part)
                    r.font.color.rgb = RGBColor(51, 65, 85)
                r.font.size = Pt(10)
        elif line.strip():
            p = doc.add_paragraph()
            p.paragraph_format.space_before = Pt(2)
            p.paragraph_format.space_after = Pt(4)
            parts = re.split(r'(\*\*.*?\*\*)', line)
            for part in parts:
                if part.startswith('**') and part.endswith('**'):
                    r = p.add_run(part[2:-2])
                    r.font.bold = True
                    r.font.color.rgb = RGBColor(15, 23, 42)
                else:
                    r = p.add_run(part)
                    r.font.color.rgb = RGBColor(51, 65, 85)
                r.font.size = Pt(10)
        i += 1

    doc.save(docx_path)
    print(f"Generated DOCX: {docx_path}")

class NumberedCanvas(canvas.Canvas):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._saved_page_states = []

    def showPage(self):
        self._saved_page_states.append(dict(self.__dict__))
        self._startPage()

    def save(self):
        num_pages = len(self._saved_page_states)
        for state in self._saved_page_states:
            self.__dict__.update(state)
            self.draw_page_number(num_pages)
            super().showPage()
        super().save()

    def draw_page_number(self, page_count):
        self.saveState()
        self.setFont("Helvetica", 8)
        self.setFillColor(colors.HexColor("#64748B"))
        # Header line
        self.drawString(54, 750, "AURORA — Automated Universal Reasoning & Orchestration for Relational Analytics")
        self.setStrokeColor(colors.HexColor("#E2E8F0"))
        self.setLineWidth(0.5)
        self.line(54, 742, 558, 742)
        # Footer
        self.line(54, 48, 558, 48)
        page_str = f"Page {self._pageNumber} of {page_count}"
        self.drawRightString(558, 36, page_str)
        self.drawString(54, 36, "Confidential — Architecture & Technical Specifications")
        self.restoreState()

def generate_pdf(md_path, pdf_path):
    doc = SimpleDocTemplate(
        pdf_path,
        pagesize=letter,
        leftMargin=54,
        rightMargin=54,
        topMargin=64,
        bottomMargin=58
    )
    
    styles = getSampleStyleSheet()
    
    # Custom styles
    title_style = ParagraphStyle(
        'DocTitle',
        parent=styles['Normal'],
        fontName='Helvetica-Bold',
        fontSize=20,
        leading=24,
        textColor=colors.HexColor('#0F172A'),
        spaceAfter=6
    )
    subtitle_style = ParagraphStyle(
        'DocSubtitle',
        parent=styles['Normal'],
        fontName='Helvetica-Oblique',
        fontSize=11,
        leading=15,
        textColor=colors.HexColor('#2563EB'),
        spaceAfter=16
    )
    h1_style = ParagraphStyle(
        'Heading1_Custom',
        parent=styles['Normal'],
        fontName='Helvetica-Bold',
        fontSize=14,
        leading=18,
        textColor=colors.HexColor('#0F172A'),
        spaceBefore=14,
        spaceAfter=6,
        keepWithNext=True
    )
    h2_style = ParagraphStyle(
        'Heading2_Custom',
        parent=styles['Normal'],
        fontName='Helvetica-Bold',
        fontSize=11,
        leading=15,
        textColor=colors.HexColor('#2563EB'),
        spaceBefore=10,
        spaceAfter=4,
        keepWithNext=True
    )
    h3_style = ParagraphStyle(
        'Heading3_Custom',
        parent=styles['Normal'],
        fontName='Helvetica-Bold',
        fontSize=9.5,
        leading=13,
        textColor=colors.HexColor('#334155'),
        spaceBefore=8,
        spaceAfter=3,
        keepWithNext=True
    )
    body_style = ParagraphStyle(
        'Body_Custom',
        parent=styles['Normal'],
        fontName='Helvetica',
        fontSize=8.5,
        leading=12,
        textColor=colors.HexColor('#334155'),
        spaceAfter=4
    )
    code_style = ParagraphStyle(
        'Code_Custom',
        parent=styles['Normal'],
        fontName='Courier',
        fontSize=7,
        leading=8.5,
        textColor=colors.HexColor('#1E293B'),
        backColor=colors.HexColor('#F8FAFC'),
        borderColor=colors.HexColor('#E2E8F0'),
        borderWidth=0.5,
        borderPadding=4,
        spaceBefore=4,
        spaceAfter=6
    )
    
    with open(md_path, 'r', encoding='utf-8') as f:
        content = f.read()

    elements = []
    
    elements.append(Paragraph("AURORA: Automated Universal Reasoning & Orchestration", title_style))
    elements.append(Paragraph("Comprehensive System Architecture, Technical Deep-Dive & Engineering Guide", subtitle_style))
    elements.append(Spacer(1, 8))
    
    lines = content.split('\n')
    i = 0
    in_code = False
    code_lines = []
    in_table = False
    table_rows = []
    
    while i < len(lines):
        line = lines[i]
        
        if i < 4 and (line.startswith("# AURORA") or line.startswith("**Comprehensive")):
            i += 1
            continue
            
        if line.strip().startswith('```'):
            if in_code:
                code_text = '\n'.join(code_lines)
                elements.append(Preformatted(code_text, code_style))
                code_lines = []
                in_code = False
            else:
                in_code = True
                code_lines = []
            i += 1
            continue
            
        if in_code:
            code_lines.append(line)
            i += 1
            continue
            
        # Table
        if '|' in line and not line.strip().startswith('```'):
            parts = [c.strip() for c in line.split('|')[1:-1]]
            if len(parts) > 0 and all(set(c).issubset({'-', ':', ' '}) for c in parts):
                i += 1
                continue
            if len(parts) > 0:
                table_rows.append(parts)
                in_table = True
                i += 1
                continue
        elif in_table:
            if table_rows:
                # Build reportlab table
                col_count = max(len(r) for r in table_rows)
                formatted_data = []
                for r_idx, row in enumerate(table_rows):
                    row_data = []
                    for c_idx, cell in enumerate(row):
                        clean_cell = cell.replace('**', '').replace('*', '').replace('<br>', '\n')
                        p_font = 'Helvetica-Bold' if r_idx == 0 else 'Helvetica'
                        p_color = '#FFFFFF' if r_idx == 0 else '#334155'
                        p_style = ParagraphStyle(
                            f'Cell_{r_idx}_{c_idx}',
                            parent=styles['Normal'],
                            fontName=p_font,
                            fontSize=7.5,
                            leading=9.5,
                            textColor=colors.HexColor(p_color)
                        )
                        row_data.append(Paragraph(clean_cell, p_style))
                    # pad if needed
                    while len(row_data) < col_count:
                        row_data.append(Paragraph("", body_style))
                    formatted_data.append(row_data)
                    
                col_width = (doc.width) / col_count
                t = Table(formatted_data, colWidths=[col_width]*col_count)
                t.setStyle(TableStyle([
                    ('BACKGROUND', (0,0), (-1,0), colors.HexColor('#1E293B')),
                    ('TEXTCOLOR', (0,0), (-1,0), colors.white),
                    ('ALIGN', (0,0), (-1,-1), 'LEFT'),
                    ('VALIGN', (0,0), (-1,-1), 'TOP'),
                    ('BOTTOMPADDING', (0,0), (-1,-1), 4),
                    ('TOPPADDING', (0,0), (-1,-1), 4),
                    ('LEFTPADDING', (0,0), (-1,-1), 4),
                    ('RIGHTPADDING', (0,0), (-1,-1), 4),
                    ('GRID', (0,0), (-1,-1), 0.5, colors.HexColor('#E2E8F0')),
                    ('ROWBACKGROUNDS', (0,1), (-1,-1), [colors.HexColor('#FFFFFF'), colors.HexColor('#F8FAFC')]),
                ]))
                elements.append(t)
                elements.append(Spacer(1, 6))
            table_rows = []
            in_table = False

        if line.startswith('## '):
            elements.append(Paragraph(line[3:].strip(), h1_style))
        elif line.startswith('### '):
            elements.append(Paragraph(line[4:].strip(), h2_style))
        elif line.startswith('#### '):
            elements.append(Paragraph(line[5:].strip(), h3_style))
        elif line.startswith('---'):
            elements.append(Spacer(1, 6))
        elif line.strip().startswith('* ') or line.strip().startswith('- '):
            bullet_text = line.strip()[2:]
            # Clean markdown bold for reportlab <b>
            clean_text = re.sub(r'\*\*(.*?)\*\*', r'<b>\1</b>', bullet_text)
            clean_text = re.sub(r'`(.*?)`', r'<font name="Courier">\1</font>', clean_text)
            elements.append(Paragraph(f"• {clean_text}", body_style))
        elif re.match(r'^\d+\.\s', line.strip()):
            clean_text = re.sub(r'\*\*(.*?)\*\*', r'<b>\1</b>', line.strip())
            clean_text = re.sub(r'`(.*?)`', r'<font name="Courier">\1</font>', clean_text)
            elements.append(Paragraph(clean_text, body_style))
        elif line.strip():
            clean_text = re.sub(r'\*\*(.*?)\*\*', r'<b>\1</b>', line)
            clean_text = re.sub(r'`(.*?)`', r'<font name="Courier">\1</font>', clean_text)
            elements.append(Paragraph(clean_text, body_style))
            
        i += 1

    doc.build(elements, canvasmaker=NumberedCanvas)
    print(f"Generated PDF: {pdf_path}")

if __name__ == '__main__':
    root_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', '..'))
    md_file = os.path.join(root_dir, 'AURORA_SYSTEM_DOCUMENTATION.md')
    docx_file = os.path.join(root_dir, 'AURORA_SYSTEM_DOCUMENTATION.docx')
    pdf_file = os.path.join(root_dir, 'AURORA_SYSTEM_DOCUMENTATION.pdf')
    
    print(f"Reading markdown from: {md_file}")
    generate_docx(md_file, docx_file)
    generate_pdf(md_file, pdf_file)
    print("All documents generated successfully!")
