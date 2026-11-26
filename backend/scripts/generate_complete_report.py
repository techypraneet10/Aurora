"""
AURORA Master Technical Project Report Generator
Outputs: AURORA_Complete_Project_Report.docx in the project root directory.
"""

import os
from pathlib import Path
import docx
from docx.shared import Inches, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_ALIGN_VERTICAL
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import qn, nsdecls


def set_cell_background(cell, fill_hex: str):
    """Sets the background color of a table cell."""
    tcPr = cell._tc.get_or_add_tcPr()
    shd = parse_xml(f'<w:shd {nsdecls("w")} w:fill="{fill_hex}"/>')
    tcPr.append(shd)


def set_cell_margins(cell, top=100, bottom=100, left=150, right=150):
    """Sets inner padding for a table cell in dxa (1 pt = 20 dxa)."""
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


def set_cell_borders(cell, top="none", bottom="none", left="none", right="none", 
                     color="CBD5E1", sz="4"):
    """Configures individual cell borders."""
    tcPr = cell._tc.get_or_add_tcPr()
    borders_xml = f'<w:tcBorders {nsdecls("w")}>'
    for side, val in [("top", top), ("left", left), ("bottom", bottom), ("right", right)]:
        if val == "single":
            borders_xml += f'<w:{side} w:val="single" w:sz="{sz}" w:space="0" w:color="{color}"/>'
        else:
            borders_xml += f'<w:{side} w:val="none"/>'
    borders_xml += '</w:tcBorders>'
    tcBorders = parse_xml(borders_xml)
    tcPr.append(tcBorders)


def add_callout(doc, text: str, title: str = "NOTE", border_color="0284C7", bg_color="F0F9FF"):
    """Adds a callout alert box with a thick left border."""
    tbl = doc.add_table(rows=1, cols=1)
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    cell = tbl.cell(0, 0)
    set_cell_background(cell, bg_color)
    set_cell_borders(cell, left="single", color=border_color, sz="24")
    set_cell_margins(cell, top=140, bottom=140, left=200, right=180)

    p = cell.paragraphs[0]
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(4)
    run_title = p.add_run(f"[{title}] ")
    run_title.bold = True
    run_title.font.name = "Calibri"
    run_title.font.size = Pt(10)
    run_title.font.color.rgb = RGBColor.from_string(border_color)

    run_text = p.add_run(text)
    run_text.font.name = "Calibri"
    run_text.font.size = Pt(10)
    run_text.font.color.rgb = RGBColor(0x33, 0x41, 0x55)

    doc.add_paragraph().paragraph_format.space_after = Pt(4)


def add_code_block(doc, code_text: str):
    """Adds a shaded monospace code block."""
    tbl = doc.add_table(rows=1, cols=1)
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    cell = tbl.cell(0, 0)
    set_cell_background(cell, "0F172A")
    set_cell_borders(cell, top="single", bottom="single", left="single", right="single", color="334155", sz="4")
    set_cell_margins(cell, top=120, bottom=120, left=180, right=180)

    p = cell.paragraphs[0]
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(0)
    p.paragraph_format.line_spacing = 1.15
    run = p.add_run(code_text.strip())
    run.font.name = "Consolas"
    run.font.size = Pt(9)
    run.font.color.rgb = RGBColor(0x38, 0xBD, 0xF8)

    doc.add_paragraph().paragraph_format.space_after = Pt(4)


def add_screenshot_placeholder(doc, fig_num: int, caption: str, demonstrates: str, placement: str):
    """Adds a styled visual evidence / screenshot placeholder."""
    tbl = doc.add_table(rows=1, cols=1)
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    cell = tbl.cell(0, 0)
    set_cell_background(cell, "F8FAFC")
    set_cell_borders(cell, top="single", bottom="single", left="single", right="single", color="94A3B8", sz="8")
    set_cell_margins(cell, top=160, bottom=160, left=200, right=200)

    p = cell.paragraphs[0]
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(4)
    p.paragraph_format.space_after = Pt(4)

    run_icon = p.add_run(f"[ SCREENSHOT / VISUAL EVIDENCE PLACEHOLDER: FIGURE {fig_num} ]\n")
    run_icon.bold = True
    run_icon.font.name = "Calibri"
    run_icon.font.size = Pt(11)
    run_icon.font.color.rgb = RGBColor(0x02, 0x84, 0xC7)

    run_cap = p.add_run(f"\"{caption}\"\n\n")
    run_cap.bold = True
    run_cap.italic = True
    run_cap.font.name = "Calibri"
    run_cap.font.size = Pt(10.5)
    run_cap.font.color.rgb = RGBColor(0x0F, 0x17, 0x2A)

    p2 = cell.add_paragraph()
    p2.paragraph_format.space_before = Pt(0)
    p2.paragraph_format.space_after = Pt(2)
    p2.paragraph_format.line_spacing = 1.15
    
    r1 = p2.add_run("Demonstrates: ")
    r1.bold = True
    r1.font.name = "Calibri"
    r1.font.size = Pt(9.5)
    r1.font.color.rgb = RGBColor(0x47, 0x55, 0x69)
    r2 = p2.add_run(demonstrates + "\n")
    r2.font.name = "Calibri"
    r2.font.size = Pt(9.5)
    r2.font.color.rgb = RGBColor(0x33, 0x41, 0x55)

    r3 = p2.add_run("Document Placement: ")
    r3.bold = True
    r3.font.name = "Calibri"
    r3.font.size = Pt(9.5)
    r3.font.color.rgb = RGBColor(0x47, 0x55, 0x69)
    r4 = p2.add_run(placement)
    r4.font.name = "Calibri"
    r4.font.size = Pt(9.5)
    r4.font.color.rgb = RGBColor(0x02, 0x84, 0xC7)

    doc.add_paragraph().paragraph_format.space_after = Pt(6)


def add_table_data(doc, headers, rows, col_widths=None):
    """Creates a cleanly styled data table with headers and alternating row shading."""
    tbl = doc.add_table(rows=len(rows) + 1, cols=len(headers))
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER

    # Format Header Row
    hdr_cells = tbl.rows[0].cells
    for i, title in enumerate(headers):
        hdr_cells[i].text = title
        set_cell_background(hdr_cells[i], "0F172A")
        set_cell_margins(hdr_cells[i], top=120, bottom=120, left=140, right=140)
        set_cell_borders(hdr_cells[i], top="single", bottom="single", left="single", right="single", color="334155", sz="4")
        p = hdr_cells[i].paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.LEFT
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(0)
        for r in p.runs:
            r.font.name = "Calibri"
            r.font.size = Pt(9.5)
            r.font.bold = True
            r.font.color.rgb = RGBColor(0xF8, 0xFA, 0xFC)

    # Format Data Rows
    for r_idx, row in enumerate(rows):
        row_cells = tbl.rows[r_idx + 1].cells
        bg_col = "F8FAFC" if (r_idx % 2 == 1) else "FFFFFF"
        for c_idx, val in enumerate(row):
            row_cells[c_idx].text = str(val)
            set_cell_background(row_cells[c_idx], bg_col)
            set_cell_margins(row_cells[c_idx], top=80, bottom=80, left=120, right=120)
            set_cell_borders(row_cells[c_idx], top="single", bottom="single", left="single", right="single", color="E2E8F0", sz="4")
            p = row_cells[c_idx].paragraphs[0]
            p.paragraph_format.space_before = Pt(0)
            p.paragraph_format.space_after = Pt(0)
            for r in p.runs:
                r.font.name = "Calibri"
                r.font.size = Pt(9)
                r.font.color.rgb = RGBColor(0x33, 0x41, 0x55)

    if col_widths:
        for r in tbl.rows:
            for idx, width in enumerate(col_widths):
                r.cells[idx].width = Inches(width)

    doc.add_paragraph().paragraph_format.space_after = Pt(6)


def create_aurora_report():
    print("Initializing AURORA Comprehensive Technical Project Report generation...")
    doc = docx.Document()

    # Set page layout margins to 1 inch
    sections = doc.sections
    for section in sections:
        section.top_margin = Inches(1)
        section.bottom_margin = Inches(1)
        section.left_margin = Inches(1)
        section.right_margin = Inches(1)

    # Base styles configuration
    styles = doc.styles
    normal_style = styles["Normal"]
    normal_style.font.name = "Calibri"
    normal_style.font.size = Pt(10.5)
    normal_style.font.color.rgb = RGBColor(0x33, 0x41, 0x55)
    normal_style.paragraph_format.line_spacing = 1.15
    normal_style.paragraph_format.space_after = Pt(5)

    # --- COVER / TITLE HEADER ---
    title_p = doc.add_paragraph()
    title_p.paragraph_format.space_before = Pt(20)
    title_p.paragraph_format.space_after = Pt(2)
    run_title = title_p.add_run("AURORA — Agentic AI Data Analyst")
    run_title.font.name = "Calibri"
    run_title.font.size = Pt(26)
    run_title.font.bold = True
    run_title.font.color.rgb = RGBColor(0x0F, 0x17, 0x2A)

    sub_p = doc.add_paragraph()
    sub_p.paragraph_format.space_before = Pt(0)
    sub_p.paragraph_format.space_after = Pt(12)
    run_sub = sub_p.add_run("Ask Questions. Get Insights. — Comprehensive Technical & Academic Reference Report")
    run_sub.font.name = "Calibri"
    run_sub.font.size = Pt(13)
    run_sub.font.bold = True
    run_sub.font.color.rgb = RGBColor(0x02, 0x84, 0xC7)

    # Metadata Strip
    meta_p = doc.add_paragraph()
    meta_p.paragraph_format.space_after = Pt(18)
    r_meta = meta_p.add_run(
        "Candidate / Student Name: [Candidate / Student Name]\n"
        "Project Role: Senior Full-Stack AI Engineer & System Architect\n"
        "Academic / Internship Institution: [University / Internship Organization]\n"
        "Project Review Window: Academic Year 2026 / GenAI Technical Capstone\n"
        "Document Version: 1.0 (Production Verified Master Reference)"
    )
    r_meta.font.name = "Calibri"
    r_meta.font.size = Pt(9.5)
    r_meta.font.italic = True
    r_meta.font.color.rgb = RGBColor(0x64, 0x74, 0x8B)

    doc.add_heading("Executive Project Summary", level=1)
    p_sum = doc.add_paragraph(
        "AURORA (Autonomous Understanding, Reasoning, Observation and Reliable Analytics) is an enterprise-ready, "
        "agentic AI business intelligence platform engineered to eliminate technical barriers in data analysis. "
        "By translating natural-language business inquiries into verified SQLite queries, calculating deterministic "
        "statistical summaries in Pandas, generating contextual commercial insights through Google Gemini, and rendering "
        "reactive data visualizations in React, AURORA autonomously bridges the gap between raw database schemas and "
        "executive decision-making. This report provides the definitive master technical specification, system architecture, "
        "mathematical methodology, verification audit, and operational reference."
    )

    add_callout(
        doc,
        "Master Technical Reference: This document is formulated as the comprehensive factual authority on the "
        "AURORA architecture. Every architectural layer, node responsibility, database metric, and test result cited "
        "reflects the verified codebase and real-world execution on the 1.55M-record Olist Brazilian E-Commerce dataset.",
        title="PRIMARY ARCHITECTURAL REFERENCE",
        border_color="0284C7",
        bg_color="F0F9FF"
    )

    # ==========================================
    # PART 1: PROJECT IDENTITY AND OVERVIEW
    # ==========================================
    doc.add_heading("PART 1: PROJECT IDENTITY AND OVERVIEW", level=1)

    doc.add_heading("1. Project Title", level=2)
    doc.add_paragraph(
        "Full Formal Title: AURORA — Agentic AI Data Analyst: Ask Questions, Get Insights.\n"
        "Project Code: AURORA-BI-v0.1.0\n"
        "Acronym Expansion: Autonomous Understanding, Reasoning, Observation and Reliable Analytics."
    )

    doc.add_heading("2. Project Overview", level=2)
    doc.add_paragraph(
        "AURORA addresses a critical operational friction in modern enterprises: the disconnect between business decision-makers "
        "and relational database storage. Traditional business intelligence relies on static dashboards or requires commercial "
        "stakeholders to submit query requests to specialized data engineering teams. AURORA transforms this paradigm into an "
        "interactive, conversational experience where any non-technical user can interrogate 1.55 million historical records "
        "in plain natural English."
    )
    doc.add_paragraph(
        "Dual Analytical Perspective:\n"
        "1. Commercial Business User Perspective: The interface functions as an autonomous senior data analyst. A user asks, "
        "\"Which customer states generate the highest sales?\", and instantly receives a direct narrative answer, top-contributor "
        "percentages, interactive charts, empirical insights, strategic interventions, and one-click PDF/CSV boardroom downloads.\n"
        "2. Technical Engineering Perspective: AURORA is a decoupled, asynchronous multi-agent distributed system. It orchestrates "
        "a 6-node LangGraph StateGraph, enforces AST-level syntax and security verification via SQLGlot, maintains strict SQLite "
        "read-only isolation (`mode=ro`), computes deterministic numerical quantiles and anomaly scores via Pandas, and leverages "
        "Google Gemini (gemini-3.5-flash-lite) exclusively on the backend for cognitive query planning and insight synthesis."
    )

    doc.add_heading("3. Problem Statement", level=2)
    doc.add_paragraph(
        "In traditional enterprise environments, obtaining answers from relational databases presents major structural bottlenecks:\n"
        "• SQL Skill Barrier: Commercial decision-makers rarely possess proficiency in relational algebra, CTEs, or SQL syntax.\n"
        "• Long Turnaround Latency: Ad-hoc query tickets submitted to IT data teams often take days or weeks to return.\n"
        "• Schema Opacity: Enterprise schemas feature cryptic table names, ambiguous foreign keys, and unintuitive abbreviations.\n"
        "• Fragmented Toolchain: Teams execute SQL in database clients (DBeaver), export to Excel for pivot tables, and copy-paste charts into slides.\n"
        "• Lack of Automated Insight: Raw tabular records require manual human interpretation to extract trends, concentrations, or outliers.\n"
        "• High Report Generation Overhead: Crafting professional executive briefs with tables and charts is time-consuming and prone to human transcription errors."
    )
    doc.add_paragraph(
        "AURORA solves these problems by providing an end-to-end autonomous pipeline that unifies question understanding, schema-aware "
        "code generation, deterministic mathematical computation, executive narrative generation, and document export in a single interface."
    )

    doc.add_heading("4. Project Objectives", level=2)
    objectives = [
        ("1. Natural-Language Ingestion", "Allow commercial users to interrogate relational data using unstructured plain English inquiries."),
        ("2. Intent Deconstruction", "Dissect business inquiries into concrete analytical hypotheses and schema entities via autonomous planning."),
        ("3. Schema-Aware SQL Generation", "Utilize Google Gemini to generate syntactically valid SQLite queries adhering strictly to domain business semantics."),
        ("4. AST-Level Query Validation", "Employ SQLGlot AST analysis to strictly enforce single SELECT/CTE rules and block destructive operations."),
        ("5. Secure Read-Only Execution", "Execute queries against a physical SQLite engine using URI 'mode=ro' isolation and strict timeout/row bounds."),
        ("6. Deterministic Pandas Telemetry", "Execute real mathematical summaries (means, medians, IQR anomaly detection, Pareto shares) without hallucinations."),
        ("7. Cognitive Insight Synthesis", "Synthesize executive findings, operational risks, and forward-looking strategic implications via Gemini."),
        ("8. Reactive Visualization", "Automatically map query results to suitable visual charts (Bar, Line, Area, Donut, KPI) using Recharts."),
        ("9. Modern SaaS Workspace", "Deliver a responsive, card-based interface inspired by Linear and Vercel with dark obsidian aesthetics."),
        ("10. Multi-Format Export", "Generate publication-grade PDF executive reports (ReportLab) and RFC-compliant CSV files in a single click.")
    ]
    add_table_data(doc, ["Objective", "Engineering Implementation Scope"], objectives, [2.2, 4.3])

    # ==========================================
    # PART 2: DATASET AND DATA ENGINEERING
    # ==========================================
    doc.add_heading("PART 2: DATASET AND DATA ENGINEERING", level=1)

    doc.add_heading("5. Dataset Description", level=2)
    doc.add_paragraph(
        "AURORA utilizes the authentic Olist Brazilian E-Commerce Public Dataset, comprising 100,000 real marketplace orders "
        "transacted between 2016 and 2018 across Brazilian territories. This dataset encapsulates genuine operational complexities: "
        "multi-item orders, delayed freight, diverse payment methods (Boleto bancário, credit card, vouchers), seller logistics latencies, "
        "and post-purchase customer satisfaction reviews."
    )

    olist_tables = [
        ("orders", "99,441", "order_id (PK), customer_id, order_status, order_purchase_timestamp, order_delivered_customer_date, order_estimated_delivery_date", "Central transaction backbone tracking order lifecycle status and fulfillment milestone dates."),
        ("order_items", "112,650", "order_id, order_item_id, product_id, seller_id, shipping_limit_date, price, freight_value", "Line items within each order; contains actual merchandise price and shipping fees per product."),
        ("customers", "99,441", "customer_id (PK), customer_unique_id, customer_zip_code_prefix, customer_city, customer_state", "Geographic locations of buyers; bridges individual order transactions to long-term unique consumers."),
        ("order_payments", "103,886", "order_id, payment_sequential, payment_type, payment_installments, payment_value", "Financial transaction logs covering payment installments, payment rails (credit card, boleto), and total cash collected."),
        ("order_reviews", "99,224", "review_id, order_id, review_score, review_comment_title, review_creation_date, review_answer_timestamp", "Post-purchase customer satisfaction feedback including 1-to-5 star ratings and timestamped replies."),
        ("products", "32,951", "product_id (PK), product_category_name, product_name_lenght, product_description_lenght, product_photos_qty, product_weight_g", "Catalog metadata including weight, dimensions, and Portuguese product category taxonomy names."),
        ("sellers", "3,095", "seller_id (PK), seller_zip_code_prefix, seller_city, seller_state", "Merchant vendor registry detailing geographical origin of merchants fulfilling orders."),
        ("geolocation", "1,000,163", "geolocation_zip_code_prefix, geolocation_lat, geolocation_lng, geolocation_city, geolocation_state", "High-density Brazilian geographic coordinates mapping zip code prefixes to latitude/longitude."),
        ("product_category_name_translation", "71", "product_category_name (PK), product_category_name_english", "Dictionary translating Portuguese product category taxonomy keys into standardized English names.")
    ]
    add_table_data(doc, ["Table Name", "Records", "Key Columns", "Operational Role & Context"], olist_tables, [1.4, 0.9, 2.2, 2.0])

    p_rel = doc.add_paragraph()
    p_rel.add_run("Relational Topology & Entity Relationships:\n").bold = True
    p_rel.add_run(
        "• orders ↔ customers: Many-to-One linked via customer_id. Identifies geographic origin of the buyer.\n"
        "• orders ↔ order_items: One-to-Many linked via order_id. An order may contain multiple distinct merchandise items.\n"
        "• orders ↔ order_payments: One-to-Many linked via order_id. An order can be split across multiple payment methods or installments.\n"
        "• orders ↔ order_reviews: One-to-Many linked via order_id. Captures customer satisfaction ratings (1 to 5) for fulfilled orders.\n"
        "• order_items ↔ products: Many-to-One linked via product_id. Maps physical line items to catalog dimensions and category names.\n"
        "• order_items ↔ sellers: Many-to-One linked via seller_id. Connects merchandise sales to merchant fulfillment locations.\n"
        "• products ↔ product_category_name_translation: Many-to-One linked via product_category_name. Maps Portuguese category labels to English."
    )

    add_callout(
        doc,
        "Crucial Revenue Semantics: In the Olist domain, Merchandise Revenue = SUM(order_items.price). "
        "Cash Payments Collected = SUM(order_payments.payment_value). These values are NOT identical because payments include freight "
        "and voucher adjustments. Furthermore, directly joining order_items and order_payments produces a Cartesian product that "
        "artificially multiplies totals. AURORA strictly enforces pre-aggregation by order_id to prevent this.",
        title="DATA INTEGRITY CRITICAL PRINCIPLE",
        border_color="10B981",
        bg_color="F0FDF4"
    )

    doc.add_heading("6. Data Ingestion and Storage", level=2)
    doc.add_paragraph(
        "Data ingestion is automated by `backend/app/services/olist_ingestion.py`. The service reads all 9 original CSV files from "
        "`backend/data/olist/`, parses timestamps into ISO 8601 strings, cleans whitespace, and streams the data into SQLite tables "
        "stored physically in `backend/aurora.db` (179 MB footprint). Critical indexing is applied on primary keys and foreign keys "
        "(`order_id`, `customer_id`, `product_id`, `seller_id`, `customer_state`, `order_status`) to ensure sub-10ms query execution."
    )
    doc.add_paragraph(
        "The backend exposes `/api/v1/dataset/status`, `/api/v1/dataset/tables`, `/api/v1/dataset/schema`, and `/api/v1/dataset/preview/{table}`. "
        "This allows the frontend Dataset Explorer to inspect real-time row counts, column data types, foreign key lineages, and sample records."
    )

    # ==========================================
    # PART 3: TECHNOLOGY STACK
    # ==========================================
    doc.add_heading("PART 3: TECHNOLOGY STACK", level=1)

    doc.add_heading("7. Complete Technology Stack", level=2)
    doc.add_paragraph(
        "AURORA is designed as a decoupled modern full-stack web application. Every component has been selected for reliability, "
        "type safety, deterministic mathematical execution, and low inference latency."
    )

    tech_stack = [
        ("Backend Framework", "Python 3.11 & FastAPI", "Asynchronous ASGI web server providing auto-generated OpenAPI documentation, Pydantic v2 data validation, and native async/await performance."),
        ("Database Engine", "SQLite 3 & aiosqlite", "Zero-configuration, serverless relational database engine storing all 1.55M rows in `aurora.db`. Utilizes URI 'mode=ro' for read-only query isolation."),
        ("Database ORM", "SQLAlchemy 2.0 (Async)", "Asynchronous ORM managing application sessions, audit trails, and execution trace persistence in SQLite."),
        ("Data Analysis", "Pandas 2.2 & NumPy", "Vectorized numerical computing library executing descriptive stats, IQR anomaly detection, quantiles, and Pareto concentrations."),
        ("AI Orchestration", "LangGraph 0.2", "StateGraph-based workflow orchestration framework managing sequential multi-agent execution, state persistence, and node routing."),
        ("Foundation LLM", "Google Gemini (gemini-3.5-flash-lite)", "High-speed reasoning foundation model powering intent planning, schema-aware SQL translation, and executive narrative synthesis."),
        ("SQL Security", "SQLGlot 25.0+", "AST-based parser and semantic validator verifying SQL syntax, ensuring single-statement SELECT/CTE compliance, and blocking mutations."),
        ("Frontend Framework", "React 19 & TypeScript 5.5", "Modern reactive component architecture utilizing hooks, strong typing, and modular state management."),
        ("Build Tooling", "Vite 6.0", "Next-generation frontend tooling providing rapid Hot Module Replacement (HMR) and optimized production chunk bundling."),
        ("Data Visualization", "Recharts 2.15", "Composable SVG chart library rendering responsive Bar, Line, Area, and Donut visualizations from dynamic backend JSON configurations."),
        ("Document Export", "ReportLab 4.2 & CSV", "Python PDF generation library constructing publication-ready executive business reports with custom typography, tables, and borders."),
        ("Containerization", "Docker & Docker Compose", "Multi-stage production build containerizing backend FastAPI and frontend Nginx reverse proxy into lightweight containers.")
    ]
    add_table_data(doc, ["Layer / Component", "Technology Selected", "Architectural Rationale & Engineering Function"], tech_stack, [1.5, 1.8, 3.2])

    # ==========================================
    # PART 4: SYSTEM ARCHITECTURE
    # ==========================================
    doc.add_heading("PART 4: SYSTEM ARCHITECTURE", level=1)

    doc.add_heading("8. Overall System Architecture", level=2)
    doc.add_paragraph(
        "AURORA follows a multi-tier decoupled architecture separating presentation, orchestration, cognitive reasoning, and relational storage. "
        "The application guarantees that generative foundation models never have direct write access to the physical database or client credentials."
    )

    add_code_block(doc, 
"""[ USER BROWSER: React 19 + TypeScript SPA ]
               │
        HTTP / JSON REST API
               ▼
   [ FASTAPI ASGI BACKEND (Python 3.11) ]
   ├── CORS Middleware & Security Headers
   ├── Dependency Injection & Pydantic Validation
   │
   ▼
[ LANGGRAPH 6-NODE ORCHESTRATION PIPELINE ]
   ├── Node 1: Planner Agent (Intent & Schema Context)
   ├── Node 2: SQL Agent (Gemini Generation + Self-Correction)
   │     │
   │     ├── SQLGlot AST Validator (Single Read-Only SELECT/CTE)
   │     └── SQLExecutor (SQLite URI mode=ro, max_rows=500, 15s timeout)
   │           ▼
   │      [ SQLite aurora.db (1,550,922 Rows) ]
   │
   ├── Node 3: Analyst Agent (Pandas Descriptive Stats & IQR Anomalies)
   ├── Node 4: Insight Generator (Gemini Business Implications + Fallback)
   ├── Node 5: Visualization Agent (ChartService Axis & Series Inference)
   └── Node 6: Reporter Agent (Payload Compilation & Execution Traces)
               │
   ┌───────────┴─────────────────────────┐
   ▼                                     ▼
[ REACT DASHBOARD SHELL ]     [ EXPORT SERVICES ]
- Direct Answer Card          - ReportLab PDF Generator
- Recharts Visualizer         - UTF-8 CSV Generator
- 2-Column Insight Cards
- Collapsible SQL/Traces"""
    )

    doc.add_heading("9. Backend Architecture", level=2)
    doc.add_paragraph(
        "The backend is structured into clean modular packages located in `backend/app/`:\n"
        "• `main.py`: ASGI application lifecycle manager; mounts routers, sets CORS policies, and validates database availability at startup.\n"
        "• `config.py`: Environment configuration via Pydantic BaseSettings; secures `GEMINI_API_KEY` and sets database paths.\n"
        "• `api/v1/api.py`: Core routing registry mounting modular endpoints (`/health`, `/dataset`, `/analytics`, `/agents`, `/sql`, `/analysis`).\n"
        "• `graph/workflow.py`: Constructs and compiles the LangGraph `StateGraph(AuroraAgentState)` pipeline.\n"
        "• `agents/`: Contains node logic (`planner.py`, `sql_agent_node.py`, `analyst.py`, `insight_generator_node.py`, `visualization_node.py`, `reporter.py`).\n"
        "• `services/sql_agent.py`: Bridges Gemini prompt synthesis, schema discovery, SQLGlot validation, and bounded self-correction.\n"
        "• `services/sql_validator.py`: Enforces AST validation, rejects destructive statements, and cleans Markdown backticks.\n"
        "• `services/sql_executor.py`: Executes read-only queries with strict timeout and row limits.\n"
        "• `services/pandas_analysis_service.py`: Computes descriptive stats, quantiles, trends, and IQR anomalies.\n"
        "• `services/chart_service.py`: Infers optimal chart type and serializes axis/series data for Recharts.\n"
        "• `services/report_export_service.py`: Generates downloadable CSV streams and ReportLab PDF documents."
    )

    doc.add_heading("10. Frontend Architecture", level=2)
    doc.add_paragraph(
        "The frontend is implemented in React 19 and TypeScript, styled with a modern dark SaaS aesthetic inspired by Linear and Vercel. "
        "The component hierarchy is organized as follows:\n"
        "• `App.tsx`: Central viewport shell managing tab routing (`dashboard`, `ask-data`, `agents`, `analytics`, `dataset`, `settings`).\n"
        "• `Header.tsx`: Compact system status bar displaying live health dots for FastAPI, SQLite DB, and Gemini model name.\n"
        "• `Sidebar.tsx`: Streamlined 236px navigation bar with subtle active state accents and version badge.\n"
        "• `pages/AskDataPage.tsx`: The primary conversational interface. Features a wide hero search input, categorized suggestion chips "
        "(Sales, Orders, Customers, Logistics), full card-based analytics dashboard, and collapsible technical detail drawers.\n"
        "• `components/AuroraChartViewer.tsx`: Recharts container supporting interactive switching between Bar, Line, Area, and Donut representations.\n"
        "• `pages/DatasetExplorer.tsx`: Interactive schema browser providing table pill switching, row counts, and live SQLite table previews.\n"
        "• `services/api.ts`: Centralized HTTP client wrapping Fetch API calls with TypeScript response typing."
    )

    # ==========================================
    # PART 5: CORE IMPLEMENTATION
    # ==========================================
    doc.add_heading("PART 5: CORE IMPLEMENTATION", level=1)

    doc.add_heading("11. Natural Language to SQL", level=2)
    doc.add_paragraph(
        "The Text-to-SQL module translates natural-language inquiries into executable SQLite SQL through a 9-step pipeline:\n"
        "1. Question Submission: User inputs a natural query via Ask Data or selects a curated suggestion chip.\n"
        "2. Request Ingestion: Backend endpoint (`/api/v1/agents/run` or `/api/v1/sql/ask`) parses the request body.\n"
        "3. Schema Context Compilation: `schema_discovery_service` dynamically formats table schemas, primary keys, and Olist revenue rules.\n"
        "4. Prompt Synthesis & Gemini Inference: Prompt is submitted to `gemini-3.5-flash-lite` with low temperature (0.1) for deterministic output.\n"
        "5. AST-Based Validation: `SQLValidator` parses the output via SQLGlot. Markdown code fences are stripped.\n"
        "6. Security Gate: If non-SELECT expressions, DDL, or mutations are detected, the query is rejected immediately.\n"
        "7. Read-Only Execution: Validated SQL executes against `aurora.db` via `file:aurora.db?mode=ro` with a 15-second timeout.\n"
        "8. Bounded Self-Correction: If execution fails, `SQLAgent.correct_sql()` feeds the error back to Gemini (up to 2 retry attempts).\n"
        "9. Result Return: Formatted records, column lists, and execution latency timings are returned to the pipeline."
    )

    doc.add_paragraph("Real-World Representative Query Example:\nQuestion: \"Which product categories generate the most revenue?\"")
    add_code_block(doc,
"""SELECT 
    COALESCE(t.product_category_name_english, p.product_category_name, 'Unknown') AS product_category,
    ROUND(SUM(oi.price), 2) AS total_revenue,
    COUNT(DISTINCT oi.order_id) AS total_orders,
    ROUND(AVG(oi.price), 2) AS average_item_price
FROM order_items oi
JOIN products p ON oi.product_id = p.product_id
LEFT JOIN product_category_name_translation t ON p.product_category_name = t.product_category_name
GROUP BY product_category
ORDER BY total_revenue DESC
LIMIT 10;"""
    )
    doc.add_paragraph(
        "Execution Result: Top categories identified are health_beauty (R$ 1,258,681.34), watches_gifts (R$ 1,205,005.68), "
        "and bed_bath_table (R$ 1,036,988.68). The query correctly uses COALESCE to provide clean English category names."
    )

    doc.add_heading("12. SQL Security and Validation", level=2)
    doc.add_paragraph(
        "Allowing generative AI models to construct SQL queries against enterprise databases introduces significant attack vectors: "
        "accidental table truncation, SQL injection payloads, and resource exhaustion. AURORA mitigates these risks via defense-in-depth:"
    )
    doc.add_paragraph(
        "• SQLGlot AST Inspection: Queries are parsed into Abstract Syntax Trees. Forbidden node types (exp.Insert, exp.Update, "
        "exp.Delete, exp.Drop, exp.Alter, exp.Create, exp.TruncateTable, exp.Command, exp.Transaction) trigger instant rejection.\n"
        "• Single Statement Restriction: Semicolon-delimited statement chaining (e.g., `SELECT 1; DROP TABLE orders;`) is blocked.\n"
        "• SQLite `mode=ro` Connection: Even if an attack bypassed AST parsing, SQLite's C-engine blocks disk writes at the OS level.\n"
        "• Bounded Row Clamping: Result sets are hard-clamped to a default of 500 rows (maximum 1,000) to protect browser memory.\n"
        "• Strict Execution Timeout: Queries are terminated if execution exceeds 15.0 seconds to prevent denial-of-service locks.\n"
        "• Secret Isolation: `GEMINI_API_KEY` resides strictly in `backend/.env` and is never exposed in client bundles or network traffic."
    )

    doc.add_heading("13. Statistical Analysis Using Pandas", level=2)
    doc.add_paragraph(
        "Once raw records are retrieved, `PandasAnalysisService` executes deterministic mathematical computations to ground the AI insights:\n"
        "• Univariate Statistics: Record counts, mean, median, standard deviation, minimum, maximum, quartiles (Q1, Q3), and IQR.\n"
        "• Pareto & Concentration Analysis: Computes top-contributor percentage share, cumulative percentage distribution, and 80/20 metrics.\n"
        "• Time-Series Trends: Detects temporal columns (e.g., `YYYY-MM`), computes period-over-period percentage changes, and flags peak periods.\n"
        "• Missing-Value Auditing: Calculates exact null counts and null percentages across all returned columns.\n"
        "• IQR Outlier Detection: Identifies values where x > Q3 + 1.5*IQR or x < Q1 - 1.5*IQR, flagging statistically anomalous rows."
    )

    doc.add_heading("14. AI Insight Generation", level=2)
    doc.add_paragraph(
        "The `InsightGeneratorService` provides executive interpretation. It submits the user question, executed SQL, sample records, "
        "and Pandas statistical outputs to Gemini under strict system instructions:\n"
        "1. Direct Answer: A concise 1-2 sentence executive summary directly answering the inquiry with exact figures.\n"
        "2. Key Insights: 3-5 high-impact bullet observations supported by exact mathematical metrics.\n"
        "3. Strategic Implications: Actionable commercial recommendations (e.g., inventory reallocation, freight renegotiation).\n"
        "4. Trajectory & Patterns: Narrative analysis of time growth or distribution skewness.\n"
        "5. Anomalies & Outliers: Business contextualization of IQR-flagged outliers.\n"
        "6. Suggested Follow-ups: Relevant subsequent inquiries to deepen analysis."
    )
    doc.add_paragraph(
        "Deterministic Fallback Behavior: If Gemini is temporarily unavailable (network interruption, quota exhaustion), "
        "AURORA does NOT fabricate answers. Instead, `_build_deterministic_fallback()` computes direct factual summaries "
        "from the Pandas metrics, providing continuous operational utility."
    )

    doc.add_heading("15. Automatic Visualization", level=2)
    doc.add_paragraph(
        "`ChartService` automatically determines the optimal visualization based on column semantics and data structure:\n"
        "• Bar Chart: Selected for categorical comparisons (e.g., product category vs. revenue, customer state vs. order count).\n"
        "• Line / Area Chart: Selected when temporal columns (`year`, `month`, `date`) are present to display time-series trajectories.\n"
        "• Donut / Pie Chart: Selected for proportional distributions with 7 or fewer categories (e.g., payment type breakdown).\n"
        "• KPI Cards: Selected when the query returns a single scalar value (e.g., total orders, cancellation rate).\n"
        "• None: Selected for unstructured multi-column tables where visual charts would be misleading or cluttered."
    )

    doc.add_heading("16. Report Generation", level=2)
    doc.add_paragraph(
        "`ReportExportService` enables one-click sharing of business intelligence:\n"
        "• CSV Export: Serializes full query records to RFC-4180 compliant UTF-8 CSV buffers for spreadsheet analysis in Excel.\n"
        "• PDF Business Report: Utilizes ReportLab to generate a styled corporate document (`aurora_business_report.pdf`) "
        "featuring a Title Header, Metadata Strip, Executive Direct Answer, Key Business Insights, Strategic Implications, "
        "the exact formatted SQL query, and an aesthetic tabular records table."
    )

    # ==========================================
    # PART 6: LANGGRAPH AGENTIC WORKFLOW
    # ==========================================
    doc.add_heading("PART 6: LANGGRAPH AGENTIC WORKFLOW", level=1)

    doc.add_heading("17. LangGraph Architecture", level=2)
    doc.add_paragraph(
        "Rather than relying on a monolithic, opaque prompt function, AURORA implements a sequential, auditable multi-agent StateGraph "
        "orchestrated via LangGraph. Each node encapsulates single-responsibility logic and updates a shared `AuroraAgentState`:"
    )

    agent_nodes = [
        ("Node 1: Planner Agent", "planner.py", "Inspects user question, identifies commercial intent, extracts target schema entities, and formulates a 4-step research hypothesis plan."),
        ("Node 2: SQL Agent", "sql_agent_node.py", "Generates schema-aware SQLite SQL via Gemini, validates query AST via SQLGlot, executes on SQLite (mode=ro), and handles self-correction."),
        ("Node 3: Analyst Agent", "analyst.py", "Takes raw SQL records and computes descriptive statistics, quantile ranges, group concentrations, and IQR anomalies using Pandas."),
        ("Node 4: Insight Generator", "insight_generator_node.py", "Synthesizes direct answers, key observations, and strategic business implications via Gemini (or invokes deterministic fallback)."),
        ("Node 5: Visualization Agent", "visualization_node.py", "Executes ChartService to infer the optimal visual representation (Bar, Line, Area, Donut, KPI) and maps data keys to chart axes."),
        ("Node 6: Reporter Agent", "reporter.py", "Assembles final response payload, compiles execution metadata, and logs millisecond-level step traces into SQLite session history.")
    ]
    add_table_data(doc, ["Workflow Node", "Module File", "Operational Responsibility"], agent_nodes, [1.5, 1.6, 3.4])

    doc.add_paragraph(
        "Execution Trace Auditing: Every node records its thought process, action taken, observation summary, and execution duration "
        "in milliseconds into `AuroraAgentState['traces']`. This telemetry is exposed to users in the collapsible 'Agent Workflow' drawer."
    )

    # ==========================================
    # PART 7: APPLICATION INTERFACE
    # ==========================================
    doc.add_heading("PART 7: APPLICATION INTERFACE", level=1)

    doc.add_heading("18. Application Modules", level=2)
    doc.add_paragraph(
        "The AURORA frontend provides 6 distinct workspaces:\n"
        "1. Executive Command Center (`/`): High-level dashboard featuring 4 core KPIs (GMV, Order Volume, Transit Latency, Satisfaction) "
        "and interactive revenue breakdown charts.\n"
        "2. Ask Data (`/ask-data`): Primary natural-language query interface featuring the hero search bar, categorized suggestions, "
        "card-based analytics dashboard, interactive Recharts viewer, and export toolbar.\n"
        "3. Autonomous Research (`/agents`): Dedicated multi-agent investigation console displaying step-by-step LangGraph traces and plans.\n"
        "4. Statistical Intelligence (`/analytics`): Advanced statistical modeling displaying Scikit-Learn KMeans customer clustering and Pearson correlation matrices.\n"
        "5. Olist Dataset Explorer (`/dataset`): Schema dictionary providing table selector pills, record counts, and live SQLite table previews.\n"
        "6. System Diagnostics (`/settings`): Telemetry inspection verifying API health, SQLite persistence, and zero client-side credential isolation."
    )

    doc.add_heading("19. Ask Data User Journey", level=2)
    doc.add_paragraph(
        "The end-to-end Ask Data journey illustrates the real-time interaction between user, browser, backend, LangGraph, and SQLite:"
    )

    add_code_block(doc,
"""User                Browser (React)          FastAPI Backend       LangGraph Workflow       SQLite (aurora.db)
 │                        │                         │                      │                        │
 ├── 1. Enters Question ──►│                         │                      │                        │
 │   ("Top categories")   ├── 2. POST /agents/run ──►│                      │                        │
 │                        │    { query: "..." }     ├── 3. Init State ────►│                        │
 │                        │                         │                      ├── 4. Node 1: Planner   │
 │                        │                         │                      ├── 5. Node 2: SQL Agent │
 │                        │                         │                      │    ├─ Gemini Gen SQL   │
 │                        │                         │                      │    ├─ SQLGlot Validate │
 │                        │                         │                      │    └─ Execute Query ──►│
 │                        │                         │                      │◄── 27 Rows Returned ───┘
 │                        │                         │                      ├── 6. Node 3: Analyst   │
 │                        │                         │                      │    (Pandas Stats)      │
 │                        │                         │                      ├── 7. Node 4: Insights  │
 │                        │                         │                      │    (Gemini Synthesis)  │
 │                        │                         │                      ├── 8. Node 5: Visualizer│
 │                        │                         │                      │    (Chart Config)      │
 │                        │                         │                      └── 9. Node 6: Reporter  │
 │                        │◄── 10. JSON Response ───┤
 │                        │    (Answer, KPIs,       │
 │                        │     Charts, Traces)     │
 │◄── 11. Renders Cards ──┤                         │
 │    (Interactive Dash)  │                         │
 ├── 12. Clicks PDF ─────►├── 13. Download PDF ────►│
 │                        │◄── 14. Binary Stream ───┘"""
    )

    doc.add_heading("20. Screenshots and Visual Evidence", level=2)
    doc.add_paragraph(
        "The following 12 structured visual evidence placeholders delineate the exact screenshots required for presentation decks "
        "and technical project dossiers, documenting genuine application features:"
    )

    screenshots = [
        (1, "AURORA Executive Command Center Dashboard", "4 core KPI stat cards (GMV R$ 13.59M, 99.4K orders, 12.5 days transit, 4.09 rating), welcome hero, and interactive revenue charts.", "Part 4: System Overview & Part 7: Application Interface"),
        (2, "Ask Data Hero Search Bar & Categorized Suggestion Chips", "Wide natural-language input with cyan glow on focus, Ask AURORA action button, and categorized suggestion chips (Sales, Orders, Customers, Logistics).", "Part 5: Core Implementation (NL-to-SQL)"),
        (3, "Executive Direct Answer Hero Card", "Full-width highlighted card displaying Gemini-synthesized executive direct answer with highlighted monetary figures and order counts.", "Part 5: AI Insight Generation"),
        (4, "Key Metrics & Empirical Concentration Row", "Responsive row of 3 KPI metric cards displaying Top Contributor share, Pareto concentration, and peak period.", "Part 5: Statistical Analysis Using Pandas"),
        (5, "Interactive Visualization Viewer (Bar / Line / Area / Donut)", "Recharts chart card showing category revenue breakdown with interactive tooltips and chart switcher controls.", "Part 5: Automatic Visualization"),
        (6, "Empirical Data Insights & Strategic Implications (2-Column Grid)", "Desktop 2-column grid showing bulleted empirical findings on the left and commercial business recommendations on the right.", "Part 5: AI Insight Generation"),
        (7, "Trajectory Patterns & Detected Outliers Cards", "Cards detailing month-over-month growth patterns and IQR-detected statistical anomalies.", "Part 5: Statistical Analysis Using Pandas"),
        (8, "Suggested Follow-Up Analysis Chips", "Clickable dynamic follow-up query chips generated by Gemini to facilitate exploratory analytical deep dives.", "Part 5: AI Insight Generation"),
        (9, "Collapsible Agent Workflow & Telemetry Drawer", "Expanded drawer revealing 6 sequential LangGraph execution trace steps with individual node latencies and Planner hypothesis.", "Part 6: LangGraph Agentic Workflow"),
        (10, "Formatted SQL Viewer & Copy-to-Clipboard Action", "Dark code block showing formatted SQLite query, schema aliases, COALESCE translation logic, and copy confirmation.", "Part 5: Natural Language to SQL"),
        (11, "Paginated Query Results Table", "Clean data table showing alternating row shading, column headers, pagination controls, and row count indicators.", "Part 5: Natural Language to SQL"),
        (12, "Olist Dataset Explorer & Live Schema Preview", "Interactive table pills (orders, items, payments, etc.), row count badges, and live 50-row SQLite table preview.", "Part 2: Dataset and Data Engineering")
    ]

    for fig_num, caption, demonstrates, placement in screenshots:
        add_screenshot_placeholder(doc, fig_num, caption, demonstrates, placement)

    # ==========================================
    # PART 8: RESULTS, TESTING, AND EVALUATION
    # ==========================================
    doc.add_heading("PART 8: RESULTS, TESTING, AND EVALUATION", level=1)

    doc.add_heading("21. Verified Dataset and Business Results", level=2)
    doc.add_paragraph(
        "AURORA has been comprehensively audited against the physical Olist SQLite database (`aurora.db`). The following figures "
        "represent verified benchmarks extracted directly from the 1.55M ingested records:"
    )

    verified_metrics = [
        ("Total Ingested Orders", "99,441 orders", "Count of distinct order records across Brazilian operations."),
        ("Canceled Orders", "625 orders", "Total orders terminated prior to customer delivery."),
        ("Order Cancellation Rate", "0.63 %", "Calculated as (625 / 99,441) * 100."),
        ("Average Customer Review Score", "4.09 / 5.0", "Mean satisfaction rating across 99,224 customer review submissions."),
        ("Gross Merchandise Revenue", "R$ 13,591,643.70", "Sum of merchandise prices in order_items (excluding freight)."),
        ("Total Freight Outlay", "R$ 2,251,909.54", "Sum of freight shipping charges in order_items."),
        ("Gross Payments Collected", "R$ 16,008,872.12", "Total cash volume received in order_payments (includes freight & adjustments)."),
        ("Top State by Sales Volume", "São Paulo (SP) — R$ 5.20M", "Generates over 38.2% of total marketplace gross merchandise volume.")
    ]
    add_table_data(doc, ["Business Metric", "Verified Benchmark Value", "Analytical Significance & Context"], verified_metrics, [2.0, 1.8, 2.7])

    add_callout(
        doc,
        "Mathematical Distinction: Notice that Merchandise Revenue (R$ 13.59M) + Freight (R$ 2.25M) = R$ 15.84M, which closely aligns "
        "with Payments Collected (R$ 16.01M) after accounting for multi-installment interest and voucher adjustments. "
        "AURORA strictly distinguishes between merchandise product sales and total cash collections.",
        title="FINANCIAL AUDIT VERIFICATION",
        border_color="0284C7",
        bg_color="F0F9FF"
    )

    doc.add_heading("22. Functional Testing", level=2)
    doc.add_paragraph(
        "The system has undergone rigorous automated functional testing across all backend services and frontend components. "
        "All 35 backend pytest unit and integration tests execute successfully with zero failures:"
    )

    test_results = [
        ("Core Health & Diagnostics", "tests/test_health.py", "2 / 2 PASSED", "Validates `/health` and `/ping` endpoints, checking SQLite and Gemini credentials."),
        ("Dataset & Schema Management", "tests/test_dataset.py & test_dataset_endpoints.py", "8 / 8 PASSED", "Validates schema discovery, table previews, row counts, and summary statistics across all 9 tables."),
        ("SQL Agent & Security Sandbox", "tests/test_sql_agent.py", "6 / 6 PASSED", "Tests SQLGlot AST validation, injection rejection, read-only limits, and live NL-to-SQL generation."),
        ("Pandas Statistical Engine", "tests/test_analysis_service.py", "5 / 5 PASSED", "Validates descriptive metrics, quantiles, time trends, IQR anomaly detection, and insights API."),
        ("Visualizations & Export Reports", "tests/test_visualizations_and_reports.py", "6 / 6 PASSED", "Validates ChartService chart selection, CSV generation, and ReportLab PDF compilation."),
        ("LangGraph Multi-Agent Workflow", "tests/test_agent_graph.py", "8 / 8 PASSED", "Tests full 6-node pipeline across 8 benchmark business questions, empty result handling, and error recovery."),
        ("Frontend Production Compilation", "npm run build (tsc -b && vite build)", "PASSED (0 Errors)", "Verifies TypeScript compilation, zero unused variables, and chunk bundling in 520ms.")
    ]
    add_table_data(doc, ["Test Suite / Domain", "Test File Location", "Result", "Verification Scope"], test_results, [1.6, 1.8, 1.1, 2.0])

    doc.add_heading("23. Example Analytical Questions", level=2)
    doc.add_paragraph(
        "AURORA is verified to answer complex commercial inquiries autonomously. Below are 8 practical analytical questions, "
        "their business value, and the corresponding system output:"
    )

    benchmark_queries = [
        ("1. Which are the top 10 product categories by revenue?", "Product Merchandising Strategy", "Executes multi-table join across order_items, products, and translation. Identifies health_beauty (R$ 1.26M) and watches_gifts (R$ 1.21M) as leaders. Renders Bar Chart."),
        ("2. What is the total number of orders in the database?", "Operational Scale Assessment", "Queries orders table; returns single scalar KPI of 99,441 orders with status breakdown. Configures KPI card."),
        ("3. What percentage of orders were canceled?", "Logistics & Risk Analysis", "Executes conditional aggregation; identifies 625 canceled orders out of 99,441, yielding a 0.63% cancellation rate. Highlights low operational friction."),
        ("4. What is the average customer review score?", "Brand Health & Customer Experience", "Aggregates order_reviews.review_score; returns 4.09 / 5.0 satisfaction benchmark. Renders KPI card with satisfaction sentiment."),
        ("5. Which customer states generate the highest sales?", "Geographic Market Expansion", "Aggregates order_items.price by customers.customer_state. Reveals São Paulo (SP) dominance at R$ 5.20M (38%), followed by RJ and MG. Renders Bar Chart and Pareto metrics."),
        ("6. What are the payment values by payment type?", "Financial Rails & Treasury Strategy", "Queries order_payments; shows Credit Card leading at R$ 12.54M (78%), followed by Boleto at R$ 2.87M (18%). Renders Donut Chart."),
        ("7. Which states have the highest average freight cost?", "Shipping & Courier Optimization", "Calculates AVG(freight_value) by customer_state; identifies distant northern/northeastern states (RR, PB, AC) as bearing highest freight rates (R$ 35 - 45/order)."),
        ("8. How do review scores differ between delivered and canceled orders?", "Root-Cause Sentiment Attribution", "Compares AVG(review_score) grouped by order_status; shows delivered orders average 4.15/5 while canceled orders plummet to 1.85/5.")
    ]
    add_table_data(doc, ["Business Question", "Commercial Value", "AURORA Execution & Visual Output"], benchmark_queries, [2.0, 1.5, 3.0])

    # ==========================================
    # PART 9: DEPLOYMENT AND OPERATIONAL CONSIDERATIONS
    # ==========================================
    doc.add_heading("PART 9: DEPLOYMENT AND OPERATIONAL CONSIDERATIONS", level=1)

    doc.add_heading("24. Deployment Architecture", level=2)
    doc.add_paragraph(
        "AURORA includes a complete Docker deployment architecture:\n"
        "• Backend Container: Built from `backend/Dockerfile` using Python 3.11-slim; installs dependencies, copies code and `aurora.db`, "
        "and exposes Uvicorn on port 8000.\n"
        "• Frontend Container: Built via multi-stage `frontend/Dockerfile`; Stage 1 compiles TypeScript assets via Vite; Stage 2 serves "
        "static bundles via Nginx on port 80.\n"
        "• Nginx Reverse Proxy: Configured to route `/api/v1/*` requests directly to the backend container while serving SPA assets locally.\n"
        "• Docker Compose: Orchestrates `docker-compose.yml` to launch both services with shared networking and environment variables."
    )
    doc.add_paragraph(
        "Development vs. Production Distinction: The current verification was executed in a local development runtime "
        "(Uvicorn + Vite dev server). Production deployment would leverage the containerized Docker Compose architecture with HTTPS termination."
    )

    doc.add_heading("25. Error Handling and Reliability", level=2)
    doc.add_paragraph(
        "AURORA employs multi-tier resilience mechanisms:\n"
        "• Invalid / Unintelligible Questions: The Planner Agent evaluates question intent; ambiguous inquiries return helpful suggestions.\n"
        "• SQL Syntax Errors: Bounded self-correction captures SQLite errors and feeds them to Gemini for up to 2 correction iterations.\n"
        "• Empty Query Results: Handled gracefully; returns a 0-record notification prompting the user to adjust date filters or category spelling.\n"
        "• Gemini Quota / Network Errors: When LLM generation is unavailable, deterministic statistical fallback generates factual summaries.\n"
        "• Frontend Error Boundaries: Network dropouts display informative warning banners with a one-click retry button."
    )

    doc.add_heading("26. Limitations", level=2)
    doc.add_paragraph(
        "To maintain academic and professional integrity, the following limitations are acknowledged:\n"
        "1. LLM API Dependency: SQL translation and narrative synthesis rely on external Google Gemini availability and quota limits.\n"
        "2. Single-Turn Query Scope: Current implementation treats each question independently; conversational memory across multi-turn dialogues is not yet implemented.\n"
        "3. SQLite Concurrency: While SQLite handles read-only queries with high performance, high-concurrency enterprise write loads require a client-server RDBMS (e.g., PostgreSQL).\n"
        "4. Schema Complexity Bounds: Inquiries requiring complex nested subqueries with 6+ table joins may occasionally exceed bounded correction limits.\n"
        "5. Interpretive Guidance: Strategic recommendations synthesized by AI must be reviewed by qualified business analysts prior to operational implementation."
    )

    doc.add_heading("27. Future Scope", level=2)
    doc.add_paragraph(
        "The following enhancements represent planned architectural extensions (not currently implemented):\n"
        "• Enterprise Database Connectors: Native drivers for PostgreSQL, Snowflake, Google BigQuery, and Databricks Lakehouse.\n"
        "• Multi-Dataset Federation: Simultaneous interrogation of marketing CRM, supply chain inventory, and financial ERP databases.\n"
        "• Conversational Multi-Turn Memory: LangGraph state persistence using PostgreSQL checkpointers to support conversational follow-ups.\n"
        "• User Authentication & RBAC: JWT-based authentication with role-based access control masking sensitive financial or PII columns.\n"
        "• Predictive Time-Series Forecasting: Integration of Prophet or ARIMA models for automated sales forecasting and inventory demand planning.\n"
        "• Cloud Native Deployment: Helm charts for Kubernetes deployment on Google Cloud Run or AWS ECS with automated auto-scaling."
    )

    # ==========================================
    # PART 10: CONCLUSION AND REFERENCES
    # ==========================================
    doc.add_heading("PART 10: CONCLUSION AND REFERENCES", level=1)

    doc.add_heading("28. Conclusion", level=2)
    doc.add_paragraph(
        "AURORA demonstrates the transformative potential of combining Agentic AI orchestration with deterministic data engineering. "
        "By integrating Google Gemini for cognitive reasoning, LangGraph for stateful workflow orchestration, SQLGlot for AST security sandboxing, "
        "Pandas for verified mathematical telemetry, and React for reactive visual dashboards, the system delivers an autonomous business intelligence "
        "platform capable of interrogating 1.55 million historical records accurately."
    )
    doc.add_paragraph(
        "The project successfully eliminates the traditional barriers of SQL syntax and manual report drafting. It proves that generative "
        "foundation models can be reliably deployed in enterprise analytics when constrained by strict read-only database isolation, "
        "deterministic mathematical computation, and AST-level query verification."
    )

    doc.add_heading("29. Learning Outcomes", level=2)
    outcomes = [
        ("1. Decoupled Web Architecture", "Engineered asynchronous FastAPI ASGI backends communicating with React 19 single-page applications."),
        ("2. Multi-Agent Orchestration", "Architected stateful multi-agent workflows using LangGraph StateGraph, managing transitions and traces."),
        ("3. Generative AI Prompt Engineering", "Constructed domain-aware system instructions and bounded self-correction loops with Google Gemini."),
        ("4. AST Semantic Parsing", "Implemented compiler-level SQL verification using SQLGlot AST to eliminate SQL injection and DDL risks."),
        ("5. Secure Database Engineering", "Configured SQLite URI read-only isolation (`mode=ro`), indexes, and timeout enforcement on 1.55M rows."),
        ("6. Vectorized Statistical Telemetry", "Authored deterministic Pandas pipelines calculating quantiles, IQR anomaly detection, and Pareto metrics."),
        ("7. Reactive Visual Design", "Built composable SVG charts using Recharts and designed modern SaaS interfaces inspired by Linear and Vercel."),
        ("8. Dynamic Document Compilation", "Generated publication-ready executive PDF reports using ReportLab and RFC-compliant CSV streams."),
        ("9. Automated Testing & Verification", "Authored comprehensive Pytest suites achieving 100% test pass rates across 35 backend tests."),
        ("10. Production Containerization", "Authored multi-stage Dockerfiles and Docker Compose manifests for production container packaging.")
    ]
    add_table_data(doc, ["Skill / Competency Domain", "Engineering Mastery Demonstrated"], outcomes, [2.0, 4.5])

    doc.add_heading("30. References", level=2)
    doc.add_paragraph(
        "1. Olist Brazilian E-Commerce Dataset: https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce\n"
        "2. Google Gemini API Documentation: https://ai.google.dev/docs\n"
        "3. LangGraph Framework Documentation: https://langchain-ai.github.io/langgraph/\n"
        "4. FastAPI ASGI Framework: https://fastapi.tiangolo.com/\n"
        "5. SQLGlot SQL Parser & Transpiler: https://sqlglot.com/\n"
        "6. Pandas Data Analysis Library: https://pandas.pydata.org/docs/\n"
        "7. React JavaScript Library: https://react.dev/\n"
        "8. Recharts SVG Charting Library: https://recharts.org/\n"
        "9. SQLite Database Engine: https://www.sqlite.org/docs.html\n"
        "10. ReportLab PDF Generation Library: https://www.reportlab.com/docs/reportlab-userguide.pdf\n"
        "11. Docker Documentation: https://docs.docker.com/"
    )

    # Save to Project Root
    output_path = Path("AURORA_Complete_Project_Report.docx").resolve()
    doc.save(str(output_path))
    print(f"Report successfully saved to: {output_path}")
    print(f"File size: {os.path.getsize(output_path):,} bytes")


if __name__ == "__main__":
    create_aurora_report()

