#!/usr/bin/env python3
"""Generate single-page PDFs for claim documents (submission form, policy, repair estimate).

Each output PDF is a single page on US Letter with consistent AnyCompany Insurance branding.
Facts and figures are preserved from the original PDFs; only formatting is improved.
"""
from __future__ import annotations

import argparse
from pathlib import Path
from dataclasses import dataclass, field
from typing import List, Tuple, Optional

from reportlab.lib import colors
from reportlab.lib.pagesizes import LETTER
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.lib.enums import TA_LEFT, TA_RIGHT, TA_CENTER
from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
    KeepInFrame,
)


# Brand palette
BRAND_PRIMARY = colors.HexColor("#1F3A93")   # deep blue
BRAND_ACCENT = colors.HexColor("#E67E22")    # warm orange
BRAND_TEXT = colors.HexColor("#1B1B1F")
BRAND_MUTED = colors.HexColor("#6B7280")
BRAND_RULE = colors.HexColor("#D1D5DB")
BRAND_PANEL = colors.HexColor("#F3F4F6")
BRAND_PANEL_ALT = colors.HexColor("#FAFAFB")
STATUS_GREEN = "#2E7D32"
STATUS_RED = "#B71C1C"
STATUS_AMBER = "#B45309"


# ----- Styles -----
def build_styles() -> dict:
    base = getSampleStyleSheet()
    styles = {
        "title": ParagraphStyle(
            "title", parent=base["Heading1"],
            fontName="Helvetica-Bold", fontSize=16, textColor=BRAND_PRIMARY,
            leading=18, spaceAfter=2,
        ),
        "subtitle": ParagraphStyle(
            "subtitle", parent=base["Normal"],
            fontName="Helvetica", fontSize=8.5, textColor=BRAND_MUTED,
            leading=10, spaceAfter=6,
        ),
        "brand": ParagraphStyle(
            "brand", parent=base["Normal"],
            fontName="Helvetica-Bold", fontSize=11, textColor=BRAND_PRIMARY,
            leading=12,
        ),
        "brand_tag": ParagraphStyle(
            "brand_tag", parent=base["Normal"],
            fontName="Helvetica-Oblique", fontSize=8, textColor=BRAND_MUTED,
            leading=10,
        ),
        "section": ParagraphStyle(
            "section", parent=base["Heading2"],
            fontName="Helvetica-Bold", fontSize=9.5, textColor=colors.white,
            leading=11, spaceBefore=4, spaceAfter=2,
        ),
        "label": ParagraphStyle(
            "label", parent=base["Normal"],
            fontName="Helvetica-Bold", fontSize=7, textColor=BRAND_MUTED,
            leading=9,
        ),
        "value": ParagraphStyle(
            "value", parent=base["Normal"],
            fontName="Helvetica", fontSize=9, textColor=BRAND_TEXT,
            leading=11,
        ),
        "value_strong": ParagraphStyle(
            "value_strong", parent=base["Normal"],
            fontName="Helvetica-Bold", fontSize=9.5, textColor=BRAND_TEXT,
            leading=11,
        ),
        "narrative": ParagraphStyle(
            "narrative", parent=base["Normal"],
            fontName="Helvetica", fontSize=8.5, textColor=BRAND_TEXT,
            leading=11, spaceAfter=2,
        ),
        "narrative_small": ParagraphStyle(
            "narrative_small", parent=base["Normal"],
            fontName="Helvetica", fontSize=7.7, textColor=BRAND_TEXT,
            leading=10,
        ),
        "footer": ParagraphStyle(
            "footer", parent=base["Normal"],
            fontName="Helvetica-Oblique", fontSize=7.5, textColor=BRAND_MUTED,
            leading=9, alignment=TA_CENTER,
        ),
        "table_h": ParagraphStyle(
            "table_h", parent=base["Normal"],
            fontName="Helvetica-Bold", fontSize=8.5, textColor=colors.white,
            leading=10,
        ),
        "table_c": ParagraphStyle(
            "table_c", parent=base["Normal"],
            fontName="Helvetica", fontSize=8.5, textColor=BRAND_TEXT,
            leading=11,
        ),
        "table_c_right": ParagraphStyle(
            "table_c_right", parent=base["Normal"],
            fontName="Helvetica", fontSize=8.5, textColor=BRAND_TEXT,
            leading=11, alignment=TA_RIGHT,
        ),
        "signature": ParagraphStyle(
            "signature", parent=base["Normal"],
            fontName="Times-Italic", fontSize=12, textColor=BRAND_TEXT,
            leading=14,
        ),
        "doc_id": ParagraphStyle(
            "doc_id", parent=base["Normal"],
            fontName="Helvetica-Bold", fontSize=10, textColor=BRAND_PRIMARY,
            leading=12, alignment=TA_RIGHT,
        ),
    }
    return styles


# ----- Reusable components -----
def header_block(styles: dict, doc_title: str, doc_subtitle: str, doc_ref: str) -> Table:
    left = [
        Paragraph("AnyCompany Insurance", styles["brand"]),
        Paragraph("Protecting What Matters Since 1987", styles["brand_tag"]),
    ]
    right = [
        Paragraph(doc_title, styles["title"]),
        Paragraph(doc_subtitle, styles["subtitle"]),
        Paragraph(doc_ref, styles["doc_id"]),
    ]
    t = Table([[left, right]], colWidths=[3.2 * inch, 4.0 * inch])
    t.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 0),
        ("RIGHTPADDING", (0, 0), (-1, -1), 0),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ("TOPPADDING", (0, 0), (-1, -1), 0),
        ("LINEBELOW", (0, 0), (-1, -1), 1.2, BRAND_PRIMARY),
    ]))
    return t


def section_bar(styles: dict, label: str) -> Table:
    p = Paragraph(label.upper(), styles["section"])
    t = Table([[p]], colWidths=[7.2 * inch])
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), BRAND_PRIMARY),
        ("LEFTPADDING", (0, 0), (-1, -1), 8),
        ("RIGHTPADDING", (0, 0), (-1, -1), 8),
        ("TOPPADDING", (0, 0), (-1, -1), 3),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
    ]))
    return t


def kv_grid(styles: dict, items: List[Tuple[str, str]], cols: int = 2,
            col_widths=None) -> Table:
    rows = []
    cur = []
    for label, value in items:
        cell = [Paragraph(label.upper(), styles["label"]),
                Paragraph(value, styles["value"])]
        cur.append(cell)
        if len(cur) == cols:
            rows.append(cur)
            cur = []
    if cur:
        while len(cur) < cols:
            cur.append("")
        rows.append(cur)

    if col_widths is None:
        col_widths = [7.2 * inch / cols] * cols
    t = Table(rows, colWidths=col_widths)
    t.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 8),
        ("RIGHTPADDING", (0, 0), (-1, -1), 8),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ("BACKGROUND", (0, 0), (-1, -1), BRAND_PANEL_ALT),
        ("BOX", (0, 0), (-1, -1), 0.4, BRAND_RULE),
        ("INNERGRID", (0, 0), (-1, -1), 0.3, BRAND_RULE),
    ]))
    return t


def callout_box(styles: dict, label: str, body: str,
                style_key: str = "narrative") -> Table:
    inner = [
        Paragraph(label.upper(), styles["label"]),
        Paragraph(body, styles[style_key]),
    ]
    t = Table([[inner]], colWidths=[7.2 * inch])
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), BRAND_PANEL),
        ("BOX", (0, 0), (-1, -1), 0.4, BRAND_RULE),
        ("LEFTPADDING", (0, 0), (-1, -1), 8),
        ("RIGHTPADDING", (0, 0), (-1, -1), 8),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
    ]))
    return t


def warning_box(styles: dict, body: str) -> Table:
    p = Paragraph(body, ParagraphStyle(
        "warn", fontName="Helvetica-Bold", fontSize=8.5,
        textColor=colors.HexColor(STATUS_RED), leading=11))
    t = Table([[p]], colWidths=[7.2 * inch])
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#FDECEA")),
        ("BOX", (0, 0), (-1, -1), 0.6, colors.HexColor(STATUS_RED)),
        ("LEFTPADDING", (0, 0), (-1, -1), 8),
        ("RIGHTPADDING", (0, 0), (-1, -1), 8),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
    ]))
    return t


def claim_amount_panel(styles: dict, label: str, amount: str) -> Table:
    inner = Table(
        [[Paragraph(label.upper(), ParagraphStyle(
            "amt_l", fontName="Helvetica-Bold", fontSize=8,
            textColor=colors.white, leading=10)),
          Paragraph(amount, ParagraphStyle(
            "amt_v", fontName="Helvetica-Bold", fontSize=18,
            textColor=colors.white, leading=20, alignment=TA_RIGHT))]],
        colWidths=[3.0 * inch, 4.2 * inch],
    )
    inner.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("BACKGROUND", (0, 0), (-1, -1), BRAND_ACCENT),
        ("LEFTPADDING", (0, 0), (-1, -1), 12),
        ("RIGHTPADDING", (0, 0), (-1, -1), 12),
        ("TOPPADDING", (0, 0), (-1, -1), 6),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
    ]))
    return inner


def perils_grid(styles: dict, perils: List[Tuple[str, str]]) -> Table:
    """2-column grid of perils (title, description)."""
    rows = []
    cur = []
    for title, desc in perils:
        cell = Paragraph(f"<b>{title}</b> — {desc}", styles["narrative"])
        cur.append(cell)
        if len(cur) == 2:
            rows.append(cur)
            cur = []
    if cur:
        while len(cur) < 2:
            cur.append("")
        rows.append(cur)
    t = Table(rows, colWidths=[3.6 * inch, 3.6 * inch])
    t.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 8),
        ("RIGHTPADDING", (0, 0), (-1, -1), 8),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ("BACKGROUND", (0, 0), (-1, -1), BRAND_PANEL_ALT),
        ("BOX", (0, 0), (-1, -1), 0.4, BRAND_RULE),
        ("INNERGRID", (0, 0), (-1, -1), 0.3, BRAND_RULE),
    ]))
    return t


def footer_block(styles: dict, text: str) -> Paragraph:
    return Paragraph(text, styles["footer"])


def signature_block(styles: dict, name: str, date: str) -> Table:
    return Table(
        [[
            [Paragraph("CLAIMANT SIGNATURE", styles["label"]),
             Paragraph(name, styles["signature"])],
            [Paragraph("DATE SIGNED", styles["label"]),
             Paragraph(date, styles["value_strong"])],
        ]],
        colWidths=[4.6 * inch, 2.6 * inch],
        style=TableStyle([
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("LEFTPADDING", (0, 0), (-1, -1), 8),
            ("RIGHTPADDING", (0, 0), (-1, -1), 8),
            ("TOPPADDING", (0, 0), (-1, -1), 6),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
            ("LINEBELOW", (0, 0), (0, 0), 0.6, BRAND_RULE),
            ("LINEBELOW", (1, 0), (1, 0), 0.6, BRAND_RULE),
        ]),
    )


def itemized_table(styles: dict, header_row: List[str],
                   rows: List[List[str]],
                   col_widths: List[float]) -> Table:
    out_rows = [[Paragraph(c, styles["table_h"]) for c in header_row]]
    for r in rows:
        cells = []
        for i, c in enumerate(r):
            if i == len(r) - 1:
                cells.append(Paragraph(c, styles["table_c_right"]))
            else:
                cells.append(Paragraph(c, styles["table_c"]))
        out_rows.append(cells)
    t = Table(out_rows, colWidths=col_widths)
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), BRAND_PRIMARY),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING", (0, 0), (-1, -1), 8),
        ("RIGHTPADDING", (0, 0), (-1, -1), 8),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, BRAND_PANEL_ALT]),
        ("LINEBELOW", (0, 0), (-1, 0), 0.6, BRAND_PRIMARY),
        ("BOX", (0, 0), (-1, -1), 0.4, BRAND_RULE),
        ("INNERGRID", (0, 0), (-1, -1), 0.2, BRAND_RULE),
    ]))
    return t


def cost_summary_with_total(styles: dict, lines: List[Tuple[str, str]],
                            total_label: str, total_value: str) -> Table:
    summary_rows = []
    for i, (lbl, val) in enumerate(lines):
        summary_rows.append([
            Paragraph(lbl, styles["value"]),
            Paragraph(val, ParagraphStyle("v", parent=styles["value"], alignment=TA_RIGHT)),
        ])
    cost_summary = Table(
        summary_rows,
        colWidths=[2.6 * inch, 1.0 * inch],
        style=TableStyle([
            ("LEFTPADDING", (0, 0), (-1, -1), 8),
            ("RIGHTPADDING", (0, 0), (-1, -1), 8),
            ("TOPPADDING", (0, 0), (-1, -1), 3),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
            ("LINEBELOW", (0, 0), (-1, -2), 0.3, BRAND_RULE),
        ]),
    )
    total_panel = Table(
        [[Paragraph(total_label.upper(), ParagraphStyle(
            "tl", fontName="Helvetica-Bold", fontSize=9,
            textColor=colors.white, leading=11)),
          Paragraph(total_value, ParagraphStyle(
            "tv", fontName="Helvetica-Bold", fontSize=18,
            textColor=colors.white, leading=20, alignment=TA_RIGHT))]],
        colWidths=[1.8 * inch, 1.6 * inch],
        style=TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), BRAND_ACCENT),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("LEFTPADDING", (0, 0), (-1, -1), 10),
            ("RIGHTPADDING", (0, 0), (-1, -1), 10),
            ("TOPPADDING", (0, 0), (-1, -1), 8),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
        ]),
    )
    return Table(
        [[cost_summary, total_panel]],
        colWidths=[3.6 * inch, 3.6 * inch],
        style=TableStyle([
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("LEFTPADDING", (0, 0), (-1, -1), 0),
            ("RIGHTPADDING", (0, 0), (-1, -1), 0),
        ]),
    )


def status_badge(text: str, color_hex: str) -> str:
    return f'<font color="{color_hex}"><b>● {text}</b></font>'


# ----- Document builder -----
def build_doc(out_path: Path, story: List, title: str):
    doc = SimpleDocTemplate(
        str(out_path),
        pagesize=LETTER,
        leftMargin=0.7 * inch,
        rightMargin=0.7 * inch,
        topMargin=0.55 * inch,
        bottomMargin=0.55 * inch,
        title=title,
        author="AnyCompany Insurance",
    )
    available_h = LETTER[1] - (0.55 + 0.55) * inch
    available_w = LETTER[0] - (0.7 + 0.7) * inch
    frame = KeepInFrame(available_w, available_h, story, mode="shrink")
    doc.build([frame])


# =====================================================================
# CLAIM 1 — Marcus Diaz · Homeowners (water damage from chewed hose)
# =====================================================================
def claim1_submission_form(out_path: Path):
    s = build_styles()
    story = [
        header_block(s, "Claim Submission Form",
                     "Personal &amp; Commercial Lines · Form ACI-CLM-01 · Rev. 2025-01",
                     "CLAIM REF: ACI-2026-02199-01"),
        Spacer(1, 6),
        Paragraph(
            "Please complete all fields below. Attach supporting documents (policy, photos, repair estimate) when "
            "submitting your claim. Incomplete submissions may delay processing.",
            s["subtitle"],
        ),
        Spacer(1, 4),
        section_bar(s, "Claimant Information"),
        Spacer(1, 2),
        kv_grid(s, [
            ("Claimant Full Name", "Marcus Diaz"),
            ("Phone Number", "+1 (541) 555-0192"),
            ("Email Address", "marcus.diaz@email.com"),
            ("Mailing Address", "412 Birch Hollow Ln, Eugene, OR 97401"),
        ], cols=2),
        Spacer(1, 6),
        section_bar(s, "Policy &amp; Incident"),
        Spacer(1, 2),
        kv_grid(s, [
            ("Policy Number", "HO-2022-FX-02199"),
            ("Date of Incident", "2026-03-12"),
        ], cols=2),
        Spacer(1, 4),
        callout_box(s, "Description of Incident",
            "I returned home on March 12, 2026 from a three-week trip to discover that my cat, Mr. Whiskers, had "
            "chewed through the flexible water supply hose connecting to the dishwasher under the kitchen sink at my "
            "insured property (412 Birch Hollow Ln, Eugene, OR 97401). My pet sitter visits twice a day to feed him "
            "but does not typically open the under-sink cabinet, so the chewed hose went unnoticed. Water had been "
            "slowly leaking from the damaged hose into the cabinet base and out onto the kitchen floor for at least "
            "24–36 hours before my neighbor noticed water seeping under the front door and called me. By the time I "
            "shut off the main supply, approximately 95 sq ft of laminate flooring in the kitchen and the lower "
            "drywall along the east kitchen wall were saturated, with visible warping, delamination at the seams, and "
            "dark water staining. Mr. Whiskers was located safely behind the refrigerator, dry and unharmed. "
            "Riverbend Damage Restoration was contacted on March 13 for emergency drying and assessed the full scope "
            "of repairs. Photos and an itemized repair estimate are attached.",
            style_key="narrative_small"),
        Spacer(1, 6),
        claim_amount_panel(s, "Claimed Amount (USD)", "$8,200.00"),
        Spacer(1, 8),
        section_bar(s, "Claimant Declaration &amp; Signature"),
        Spacer(1, 2),
        Paragraph(
            "I certify that the information provided is true and complete to the best of my knowledge.",
            s["narrative"]),
        Spacer(1, 4),
        signature_block(s, "Marcus Diaz", "2026-03-14"),
        Spacer(1, 8),
        footer_block(s, "AnyCompany Insurance · Claims Department · Form ACI-CLM-01 · Page 1 of 1"),
    ]
    build_doc(out_path, story, "AnyCompany Insurance — Claim Submission Form")


def claim1_policy_document(out_path: Path):
    s = build_styles()
    story = [
        header_block(s, "Homeowners Insurance Policy Declaration",
                     "Dwelling Coverage",
                     "POLICY: HO-2022-FX-02199"),
        Spacer(1, 6),
        section_bar(s, "Policyholder Information"),
        Spacer(1, 2),
        kv_grid(s, [
            ("Policyholder Name", "Marcus Diaz"),
            ("Mailing Address", "412 Birch Hollow Ln, Eugene, OR 97401"),
            ("Phone", "(541) 555-0192"),
            ("Email", "marcus.diaz@email.com"),
        ], cols=2),
        Spacer(1, 6),
        section_bar(s, "Coverage Details"),
        Spacer(1, 2),
        kv_grid(s, [
            ("Coverage Type", "Homeowners"),
            ("Coverage Limit", "$5,000.00"),
            ("Deductible", "$1,000.00"),
            ("Annual Premium", "$640.00"),
        ], cols=2),
        Spacer(1, 6),
        section_bar(s, "Policy Period"),
        Spacer(1, 2),
        kv_grid(s, [
            ("Effective Date", "2022-06-01"),
            ("Expiration Date", "2024-06-01"),
            ("Status", status_badge("Expired — Not Renewed", STATUS_RED)),
            ("Last Premium Payment", "2023-06-01"),
        ], cols=2),
        Spacer(1, 4),
        warning_box(s,
            "NOTICE: This policy was not renewed after the 2024-06-01 expiration date. Coverage is no longer active. "
            "Any losses occurring after the expiration date are not covered under this policy."),
        Spacer(1, 6),
        section_bar(s, "Insured Property"),
        Spacer(1, 2),
        kv_grid(s, [
            ("Property Address", "412 Birch Hollow Ln, Eugene, OR 97401"),
            ("Property Type", "Single-Family Residence"),
            ("Year Built", "1996"),
            ("Square Footage", "1,420 sq ft"),
        ], cols=2),
        Spacer(1, 6),
        section_bar(s, "Beneficiaries"),
        Spacer(1, 2),
        kv_grid(s, [
            ("Primary Beneficiary", "Marcus Diaz (Policyholder)"),
        ], cols=1, col_widths=[7.2 * inch]),
        Spacer(1, 8),
        footer_block(s, "AnyCompany Insurance · Policy HO-2022-FX-02199 · Page 1 of 1"),
    ]
    build_doc(out_path, story, "AnyCompany Insurance — Policy HO-2022-FX-02199")


def claim1_repair_estimate(out_path: Path):
    s = build_styles()
    item_table = itemized_table(
        s, ["#", "Description", "Cost"],
        [
            ["1", "Emergency water extraction and structural drying", "$1,150.00"],
            ["2", "Remove and dispose of water-damaged laminate flooring (95 sq ft)", "$780.00"],
            ["3", "Subfloor inspection, drying, and anti-microbial treatment", "$870.00"],
            ["4", "Lower drywall removal and replacement (~22 linear ft)", "$1,100.00"],
            ["5", "Supply and install replacement laminate flooring (95 sq ft, premium grade)", "$3,200.00"],
            ["6", "Baseboard replacement, paint touch-up, and final cleanup", "$1,100.00"],
        ],
        col_widths=[0.4 * inch, 5.5 * inch, 1.3 * inch],
    )
    summary = cost_summary_with_total(
        s,
        [("Materials", "$3,950.00"),
         ("Labor (24 hours @ $70.83/hr)", "$1,700.00"),
         ("Equipment &amp; Services", "$2,550.00")],
        "Total Estimate", "$8,200.00",
    )
    story = [
        header_block(s, "Repair Estimate",
                     "Riverbend Damage Restoration · 2240 Willamette St, Eugene, OR 97405 · "
                     "(541) 555-0287 · License #OR-CCB-2017-3318",
                     "ESTIMATE NO. EST-2026-0314"),
        Spacer(1, 6),
        section_bar(s, "Customer &amp; Job Information"),
        Spacer(1, 2),
        kv_grid(s, [
            ("Customer Name", "Marcus Diaz"),
            ("Property Address", "412 Birch Hollow Ln, Eugene, OR 97401"),
            ("Estimate Date", "2026-03-14"),
            ("Policy Reference", "HO-2022-FX-02199"),
            ("Damage Type", "Water Damage — Under-Sink Supply Line Failure"),
            ("Affected Area", "Kitchen laminate (~95 sq ft) and lower drywall"),
        ], cols=2),
        Spacer(1, 6),
        section_bar(s, "Itemized Repairs"),
        Spacer(1, 2),
        item_table,
        Spacer(1, 6),
        section_bar(s, "Cost Summary"),
        Spacer(1, 4),
        summary,
        Spacer(1, 6),
        section_bar(s, "Estimated Labor &amp; Terms"),
        Spacer(1, 2),
        kv_grid(s, [
            ("Total Labor Hours", "24"),
            ("Estimated Duration", "4–5 business days"),
            ("Warranty", "2-year on labor · Manufacturer on materials"),
            ("Estimate Validity", "30 days from issue date"),
        ], cols=2),
        Spacer(1, 4),
        Paragraph(
            "<b>Terms &amp; Conditions:</b> Final costs may vary if additional damage is discovered during subfloor "
            "or drywall inspection. Payment due upon completion unless arranged with insurer.",
            s["narrative"],
        ),
        Spacer(1, 6),
        footer_block(s, "Riverbend Damage Restoration · EST-2026-0314 · estimates@riverbendrestore.example.com · Page 1 of 1"),
    ]
    build_doc(out_path, story, "Repair Estimate — Riverbend Damage Restoration")


# =====================================================================
# CLAIM 2 — Sofia Andersson · Homeowners (washing machine hose)
# =====================================================================
def claim2_submission_form(out_path: Path):
    s = build_styles()
    story = [
        header_block(s, "Claim Submission Form",
                     "Personal &amp; Commercial Lines · Form ACI-CLM-01 · Rev. 2025-01",
                     "CLAIM REF: ACI-2026-07331-02"),
        Spacer(1, 6),
        Paragraph(
            "Please complete all fields below. Attach supporting documents (policy, photos, repair estimate) when "
            "submitting your claim. Incomplete submissions may delay processing.",
            s["subtitle"],
        ),
        Spacer(1, 4),
        section_bar(s, "Claimant Information"),
        Spacer(1, 2),
        kv_grid(s, [
            ("Claimant Full Name", "Sofia Andersson"),
            ("Phone Number", "+1 (206) 555-0411"),
            ("Email Address", "sofia.andersson@email.com"),
            ("Mailing Address", "2918 Lakecrest Ave, Bellevue, WA 98005"),
        ], cols=2),
        Spacer(1, 6),
        section_bar(s, "Policy &amp; Incident"),
        Spacer(1, 2),
        kv_grid(s, [
            ("Policy Number", "HO-2025-WD-07331"),
            ("Date of Incident", "2026-02-18"),
        ], cols=2),
        Spacer(1, 4),
        callout_box(s, "Description of Incident",
            "On the afternoon of February 18, 2026, my husband was entertaining our golden retriever, Luna, with "
            "indoor fetch in the upstairs hallway because of a heavy rainstorm. On a particularly enthusiastic "
            "retrieval, Luna's tail whipped against the back of the upstairs washing machine and dislodged the "
            "cold-water supply hose connector at the wall valve in the laundry room of my insured property "
            "(2918 Lakecrest Ave, Bellevue, WA 98005). We did not notice the loose connector at the time. Several "
            "hours later, when my husband started a load of laundry before bed, the connector fully separated under "
            "pressure during the wash cycle and water flowed onto the laundry-room floor and seeped into the "
            "adjacent hallway through the night. By morning, approximately 55 sq ft of engineered hardwood across "
            "both areas had been soaked, with visible warping and cupping along the edge nearest the washing machine. "
            "Cascadia Floor &amp; Water Restoration was contacted on February 19 for emergency drying and provided a "
            "repair estimate covering removal and replacement of affected flooring, subfloor treatment, and final "
            "cleanup. Luna is unharmed and has been temporarily retired from indoor fetch.",
            style_key="narrative_small"),
        Spacer(1, 6),
        claim_amount_panel(s, "Claimed Amount (USD)", "$2,950.00"),
        Spacer(1, 8),
        section_bar(s, "Claimant Declaration &amp; Signature"),
        Spacer(1, 2),
        Paragraph(
            "I certify that the information provided is true and complete to the best of my knowledge.",
            s["narrative"]),
        Spacer(1, 4),
        signature_block(s, "Sofia Andersson", "2026-02-20"),
        Spacer(1, 8),
        footer_block(s, "AnyCompany Insurance · Claims Department · Form ACI-CLM-01 · Page 1 of 1"),
    ]
    build_doc(out_path, story, "AnyCompany Insurance — Claim Submission Form")


def claim2_policy_document(out_path: Path):
    s = build_styles()
    story = [
        header_block(s, "Homeowners Insurance Policy Declaration",
                     "Dwelling &amp; Personal Property Coverage",
                     "POLICY: HO-2025-WD-07331"),
        Spacer(1, 6),
        section_bar(s, "Policyholder Information"),
        Spacer(1, 2),
        kv_grid(s, [
            ("Policyholder Name", "Sofia Andersson"),
            ("Mailing Address", "2918 Lakecrest Ave, Bellevue, WA 98005"),
            ("Phone", "(206) 555-0411"),
            ("Email", "sofia.andersson@email.com"),
        ], cols=2),
        Spacer(1, 6),
        section_bar(s, "Coverage Details"),
        Spacer(1, 2),
        kv_grid(s, [
            ("Coverage Type", "Homeowners"),
            ("Coverage Limit", "$385,000.00"),
            ("Deductible", "$1,500.00"),
            ("Annual Premium", "$2,640.00"),
        ], cols=2),
        Spacer(1, 6),
        section_bar(s, "Covered Perils"),
        Spacer(1, 2),
        perils_grid(s, [
            ("Water Damage",
             "Sudden and accidental discharge from plumbing, appliances, or fixtures (including burst supply lines "
             "and washing-machine hose failures); excludes flood and gradual seepage."),
            ("Fire Damage",
             "Fire, smoke, and soot damage to the dwelling and contents."),
            ("Wind Damage",
             "Windstorm, hail, and falling objects (e.g. trees) caused by wind."),
            ("Vandalism",
             "Intentional damage or defacement of the insured property."),
            ("Theft",
             "Burglary or theft of personal property from the insured premises."),
            ("",
             ""),
        ]),
        Spacer(1, 6),
        section_bar(s, "Policy Period"),
        Spacer(1, 2),
        kv_grid(s, [
            ("Effective Date", "2025-06-01"),
            ("Expiration Date", "2027-06-01"),
            ("Status", status_badge("Active", STATUS_GREEN)),
            ("Premium Status", "Paid in Full"),
        ], cols=2),
        Spacer(1, 6),
        section_bar(s, "Insured Property"),
        Spacer(1, 2),
        kv_grid(s, [
            ("Property Address", "2918 Lakecrest Ave, Bellevue, WA 98005"),
            ("Property Type", "Single-Family Residence"),
            ("Year Built", "2009"),
            ("Square Footage", "2,310 sq ft"),
        ], cols=2),
        Spacer(1, 4),
        kv_grid(s, [
            ("Beneficiaries",
             "Sofia Andersson (Primary — Policyholder) · Lars Andersson (Spouse)"),
        ], cols=1, col_widths=[7.2 * inch]),
        Spacer(1, 8),
        footer_block(s, "AnyCompany Insurance · Policy HO-2025-WD-07331 · Page 1 of 1"),
    ]
    build_doc(out_path, story, "AnyCompany Insurance — Policy HO-2025-WD-07331")


def claim2_repair_estimate(out_path: Path):
    s = build_styles()
    item_table = itemized_table(
        s, ["#", "Description", "Cost"],
        [
            ["1", "Emergency water extraction and structural drying", "$550.00"],
            ["2", "Remove and dispose of water-damaged hardwood flooring (55 sq ft)", "$440.00"],
            ["3", "Subfloor inspection, drying, and anti-microbial treatment", "$680.00"],
            ["4", "Supply and install replacement engineered hardwood flooring (55 sq ft)", "$1,050.00"],
            ["5", "Baseboard reinstallation and final cleanup", "$230.00"],
        ],
        col_widths=[0.4 * inch, 5.5 * inch, 1.3 * inch],
    )
    summary = cost_summary_with_total(
        s,
        [("Materials", "$1,290.00"),
         ("Labor (10 hours @ $76.00/hr)", "$760.00"),
         ("Equipment &amp; Services", "$900.00")],
        "Total Estimate", "$2,950.00",
    )
    story = [
        header_block(s, "Repair Estimate",
                     "Cascadia Floor &amp; Water Restoration · 14820 NE 24th St, Bellevue, WA 98007 · "
                     "(425) 555-0193 · License #WA-CCB-2014-7702",
                     "ESTIMATE NO. EST-2026-0220"),
        Spacer(1, 6),
        section_bar(s, "Customer &amp; Job Information"),
        Spacer(1, 2),
        kv_grid(s, [
            ("Customer Name", "Sofia Andersson"),
            ("Property Address", "2918 Lakecrest Ave, Bellevue, WA 98005"),
            ("Estimate Date", "2026-02-20"),
            ("Policy Reference", "HO-2025-WD-07331"),
            ("Damage Type", "Water Damage — Washing-Machine Supply Hose Disconnection"),
            ("Affected Area", "Laundry room and adjacent hallway hardwood (~55 sq ft)"),
        ], cols=2),
        Spacer(1, 6),
        section_bar(s, "Itemized Repairs"),
        Spacer(1, 2),
        item_table,
        Spacer(1, 6),
        section_bar(s, "Cost Summary"),
        Spacer(1, 4),
        summary,
        Spacer(1, 6),
        section_bar(s, "Estimated Labor &amp; Terms"),
        Spacer(1, 2),
        kv_grid(s, [
            ("Total Labor Hours", "10"),
            ("Estimated Duration", "2–3 business days"),
            ("Warranty", "2-year on labor · Manufacturer on materials"),
            ("Estimate Validity", "30 days from issue date"),
        ], cols=2),
        Spacer(1, 4),
        Paragraph(
            "<b>Terms &amp; Conditions:</b> Final costs may vary if additional damage is discovered during subfloor "
            "inspection. Payment due upon completion unless arranged with insurer.",
            s["narrative"],
        ),
        Spacer(1, 6),
        footer_block(s, "Cascadia Floor &amp; Water Restoration · EST-2026-0220 · estimates@cascadiarestore.example.com · Page 1 of 1"),
    ]
    build_doc(out_path, story, "Repair Estimate — Cascadia Floor & Water Restoration")


# =====================================================================
# CLAIM 3 — Zach Chen · Homeowners (burst pipe)
# =====================================================================
def claim3_submission_form(out_path: Path):
    s = build_styles()
    story = [
        header_block(s, "Claim Submission Form",
                     "Personal &amp; Commercial Lines · Form ACI-CLM-01 · Rev. 2025-01",
                     "CLAIM REF: ACI-2026-04817-03"),
        Spacer(1, 6),
        Paragraph(
            "Please complete all fields below. Attach supporting documents (policy, photos, repair estimate) when "
            "submitting your claim. Incomplete submissions may delay processing.",
            s["subtitle"],
        ),
        Spacer(1, 4),
        section_bar(s, "Claimant Information"),
        Spacer(1, 2),
        kv_grid(s, [
            ("Claimant Full Name", "Zach Chen"),
            ("Phone Number", "+1 (503) 555-0238"),
            ("Email Address", "zach.chen@email.com"),
            ("Mailing Address", "1847 Maple Ridge Dr, Portland, OR 97210"),
        ], cols=2),
        Spacer(1, 6),
        section_bar(s, "Policy &amp; Incident"),
        Spacer(1, 2),
        kv_grid(s, [
            ("Policy Number", "HO-2026-WD-04817"),
            ("Date of Incident", "2026-04-06"),
        ], cols=2),
        Spacer(1, 4),
        callout_box(s, "Description of Incident",
            "On the morning of April 6, 2026, a supply line under the kitchen sink at my insured property "
            "(1847 Maple Ridge Dr, Portland, OR 97210) burst and flooded the kitchen before I was able to shut off "
            "the main water valve. Approximately 180 sq ft of engineered hardwood flooring was soaked and is showing "
            "visible warping and delamination. Cascade Flooring &amp; Restoration was contacted shortly after for "
            "emergency drying and has provided a repair estimate covering removal of the damaged flooring, subfloor "
            "drying and anti-microbial treatment, and reinstallation of the hardwood. Photographs of the affected "
            "area and the itemized estimate are attached with this submission."),
        Spacer(1, 6),
        claim_amount_panel(s, "Claimed Amount (USD)", "$6,500.00"),
        Spacer(1, 8),
        section_bar(s, "Claimant Declaration &amp; Signature"),
        Spacer(1, 2),
        Paragraph(
            "I certify that the information provided is true and complete to the best of my knowledge.",
            s["narrative"]),
        Spacer(1, 4),
        signature_block(s, "Zach Chen", "2026-04-08"),
        Spacer(1, 8),
        footer_block(s, "AnyCompany Insurance · Claims Department · Form ACI-CLM-01 · Page 1 of 1"),
    ]
    build_doc(out_path, story, "AnyCompany Insurance — Claim Submission Form")


def claim3_policy_document(out_path: Path):
    s = build_styles()
    story = [
        header_block(s, "Homeowners Insurance Policy Declaration",
                     "Dwelling &amp; Personal Property Coverage",
                     "POLICY: HO-2026-WD-04817"),
        Spacer(1, 6),
        section_bar(s, "Policyholder Information"),
        Spacer(1, 2),
        kv_grid(s, [
            ("Policyholder Name", "Zach Chen"),
            ("Mailing Address", "1847 Maple Ridge Dr, Portland, OR 97210"),
            ("Phone", "(503) 555-0238"),
            ("Email", "zach.chen@email.com"),
        ], cols=2),
        Spacer(1, 6),
        section_bar(s, "Coverage Details"),
        Spacer(1, 2),
        kv_grid(s, [
            ("Coverage Type", "Homeowners"),
            ("Coverage Limit", "$450,000.00"),
            ("Deductible", "$2,500.00"),
            ("Annual Premium", "$3,180.00"),
        ], cols=2),
        Spacer(1, 6),
        section_bar(s, "Policy Period"),
        Spacer(1, 2),
        kv_grid(s, [
            ("Effective Date", "2025-01-15"),
            ("Expiration Date", "2027-01-15"),
            ("Status", status_badge("Active", STATUS_GREEN)),
            ("Premium Status", "Paid in Full"),
        ], cols=2),
        Spacer(1, 6),
        section_bar(s, "Insured Property"),
        Spacer(1, 2),
        kv_grid(s, [
            ("Property Address", "1847 Maple Ridge Dr, Portland, OR 97210"),
            ("Property Type", "Single-Family Residence"),
            ("Year Built", "2018"),
            ("Square Footage", "1,850 sq ft"),
        ], cols=2),
        Spacer(1, 6),
        section_bar(s, "Beneficiaries"),
        Spacer(1, 2),
        kv_grid(s, [
            ("Primary Beneficiary", "Zach Chen (Policyholder)"),
            ("Additional Beneficiary", "Emily Chen (Spouse)"),
        ], cols=2),
        Spacer(1, 8),
        Table(
            [[
                Paragraph("Policyholder Signature", s["label"]),
                Paragraph("Authorized Agent", s["label"]),
            ],
            [Paragraph("&nbsp;", s["value"]), Paragraph("&nbsp;", s["value"])]],
            colWidths=[3.6 * inch, 3.6 * inch],
            style=TableStyle([
                ("LINEBELOW", (0, 1), (0, 1), 0.6, BRAND_RULE),
                ("LINEBELOW", (1, 1), (1, 1), 0.6, BRAND_RULE),
                ("TOPPADDING", (0, 0), (-1, -1), 12),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ]),
        ),
        Spacer(1, 6),
        footer_block(s, "AnyCompany Insurance · Policy HO-2026-WD-04817 · Page 1 of 1"),
    ]
    build_doc(out_path, story, "AnyCompany Insurance — Policy HO-2026-WD-04817")


def claim3_repair_estimate(out_path: Path):
    s = build_styles()
    item_table = itemized_table(
        s, ["#", "Description", "Cost"],
        [
            ["1", "Remove and dispose of water-damaged kitchen flooring (180 sq ft)", "$1,200.00"],
            ["2", "Subfloor drying, dehumidification, and anti-microbial treatment", "$950.00"],
            ["3", "Supply and install engineered oak hardwood flooring with moisture barrier (180 sq ft)", "$3,800.00"],
            ["4", "Baseboard reinstallation and final cleanup", "$550.00"],
        ],
        col_widths=[0.4 * inch, 5.5 * inch, 1.3 * inch],
    )
    summary = cost_summary_with_total(
        s,
        [("Materials", "$3,200.00"),
         ("Labor (18 hours @ $72.22/hr)", "$1,300.00"),
         ("Equipment &amp; Services", "$2,000.00")],
        "Total Estimate", "$6,500.00",
    )
    story = [
        header_block(s, "Repair Estimate",
                     "Cascade Flooring &amp; Restoration · 1085 NW Couch St, Portland, OR 97209 · "
                     "(503) 555-0347 · License #OR-FL-2019-8842",
                     "ESTIMATE NO. EST-2026-0408"),
        Spacer(1, 6),
        section_bar(s, "Customer &amp; Job Information"),
        Spacer(1, 2),
        kv_grid(s, [
            ("Customer Name", "Zach Chen"),
            ("Property Address", "1847 Maple Ridge Dr, Portland, OR 97210"),
            ("Estimate Date", "2026-04-08"),
            ("Policy Reference", "HO-2026-WD-04817"),
            ("Damage Type", "Water Damage — Burst Pipe"),
            ("Affected Area", "Kitchen hardwood flooring (~180 sq ft)"),
        ], cols=2),
        Spacer(1, 6),
        section_bar(s, "Itemized Repairs"),
        Spacer(1, 2),
        item_table,
        Spacer(1, 6),
        section_bar(s, "Cost Summary"),
        Spacer(1, 4),
        summary,
        Spacer(1, 6),
        section_bar(s, "Estimated Labor &amp; Terms"),
        Spacer(1, 2),
        kv_grid(s, [
            ("Total Labor Hours", "18"),
            ("Estimated Duration", "3–4 business days"),
            ("Warranty", "2-year on labor · Manufacturer on materials"),
            ("Estimate Validity", "30 days from issue date"),
        ], cols=2),
        Spacer(1, 4),
        Paragraph(
            "<b>Terms &amp; Conditions:</b> Final costs may vary if additional damage is discovered during subfloor "
            "inspection. Payment due upon completion unless arranged with insurer.",
            s["narrative"],
        ),
        Spacer(1, 6),
        footer_block(s, "Cascade Flooring &amp; Restoration · EST-2026-0408 · info@cascadeflooring.example.com · Page 1 of 1"),
    ]
    build_doc(out_path, story, "Repair Estimate — Cascade Flooring & Restoration")


# =====================================================================
# CLAIM 4 — Rachel Nguyen · Auto (parking-lot collision)
# =====================================================================
def claim4_submission_form(out_path: Path):
    s = build_styles()
    story = [
        header_block(s, "Claim Submission Form",
                     "Personal &amp; Commercial Lines · Form ACI-CLM-01 · Rev. 2025-01",
                     "CLAIM REF: ACI-2026-04821-04"),
        Spacer(1, 6),
        Paragraph(
            "Please complete all fields below. Attach supporting documents (policy, photos, repair estimate) when "
            "submitting your claim. Incomplete submissions may delay processing.",
            s["subtitle"],
        ),
        Spacer(1, 4),
        section_bar(s, "Claimant Information"),
        Spacer(1, 2),
        kv_grid(s, [
            ("Claimant Full Name", "Rachel Nguyen"),
            ("Phone Number", "+1 (503) 555-0738"),
            ("Email Address", "rachel.nguyen@email.com"),
            ("Mailing Address", "1847 Cedar Park Dr, Portland, OR 97205"),
        ], cols=2),
        Spacer(1, 6),
        section_bar(s, "Policy &amp; Incident"),
        Spacer(1, 2),
        kv_grid(s, [
            ("Policy Number", "AU-2025-CP-04821"),
            ("Date of Incident", "2026-04-15"),
        ], cols=2),
        Spacer(1, 4),
        callout_box(s, "Description of Incident",
            "On April 15, 2026, while my vehicle (2021 Honda CR-V, silver, VIN 2HKRW2H53MH604817) was parked at "
            "the grocery store at 3200 SW Barbur Blvd, Portland, OR, another vehicle reversed into the rear bumper. "
            "A witness in the adjacent space saw the incident and provided contact information. The other driver left "
            "a note with their insurance details. I returned to find a dent and paint transfer on the rear bumper and "
            "a cracked driver-side tail light housing. A police report (#PPB-2026-041521) was filed the same afternoon. "
            "Photos were taken at the scene and a repair estimate obtained from Cascade Auto Body on April 16, 2026. "
            "The vehicle remains drivable and is parked at my residence."),
        Spacer(1, 6),
        claim_amount_panel(s, "Claimed Amount (USD)", "$1,850.00"),
        Spacer(1, 8),
        section_bar(s, "Claimant Declaration &amp; Signature"),
        Spacer(1, 2),
        Paragraph(
            "I certify that the information provided is true and complete to the best of my knowledge.",
            s["narrative"]),
        Spacer(1, 4),
        signature_block(s, "Rachel Nguyen", "2026-04-16"),
        Spacer(1, 8),
        footer_block(s, "AnyCompany Insurance · Claims Department · Form ACI-CLM-01 · Page 1 of 1"),
    ]
    build_doc(out_path, story, "AnyCompany Insurance — Claim Submission Form")


def claim4_policy_document(out_path: Path):
    s = build_styles()
    story = [
        header_block(s, "Automobile Insurance Policy Declaration",
                     "Comprehensive &amp; Collision Coverage",
                     "POLICY: AU-2025-CP-04821"),
        Spacer(1, 6),
        section_bar(s, "Policyholder Information"),
        Spacer(1, 2),
        kv_grid(s, [
            ("Policyholder Name", "Rachel Nguyen"),
            ("Mailing Address", "1847 Cedar Park Dr, Portland, OR 97205"),
            ("Phone", "(503) 555-0738"),
            ("Email", "rachel.nguyen@email.com"),
        ], cols=2),
        Spacer(1, 6),
        section_bar(s, "Coverage Details"),
        Spacer(1, 2),
        kv_grid(s, [
            ("Coverage Type", "Automobile — Comprehensive &amp; Collision"),
            ("Coverage Limit", "$50,000.00"),
            ("Deductible", "$500.00"),
            ("Annual Premium", "$1,440.00"),
        ], cols=2),
        Spacer(1, 6),
        section_bar(s, "Covered Perils"),
        Spacer(1, 2),
        perils_grid(s, [
            ("Collision",
             "Damage from impact with another vehicle or object, regardless of fault."),
            ("Comprehensive",
             "Non-collision damage including theft, vandalism, weather, falling objects, and animal strikes."),
            ("Uninsured Motorist",
             "Bodily injury and property damage caused by an uninsured or underinsured driver."),
            ("Parking Damage",
             "Damage sustained while the vehicle is legally parked, including hit-and-run incidents."),
        ]),
        Spacer(1, 6),
        section_bar(s, "Policy Period"),
        Spacer(1, 2),
        kv_grid(s, [
            ("Effective Date", "2025-07-01"),
            ("Expiration Date", "2027-07-01"),
            ("Status", status_badge("Active", STATUS_GREEN)),
            ("Beneficiary", "Rachel Nguyen (Primary — Policyholder)"),
        ], cols=2),
        Spacer(1, 6),
        section_bar(s, "Insured Vehicle"),
        Spacer(1, 2),
        kv_grid(s, [
            ("Year / Make / Model", "2021 Honda CR-V EX"),
            ("VIN", "2HKRW2H53MH604817"),
            ("Color", "Lunar Silver Metallic"),
            ("License Plate", "OR 847-KWN"),
            ("Annual Mileage (Est.)", "12,000 miles"),
            ("Garaging Location", "Portland, OR 97205"),
        ], cols=2),
        Spacer(1, 8),
        footer_block(s, "AnyCompany Insurance · Policy AU-2025-CP-04821 · Page 1 of 1"),
    ]
    build_doc(out_path, story, "AnyCompany Insurance — Policy AU-2025-CP-04821")


def claim4_repair_estimate(out_path: Path):
    s = build_styles()
    item_table = itemized_table(
        s, ["#", "Description", "Cost"],
        [
            ["1", "Remove, repair, and refinish rear bumper cover (dent removal, fill, prime, paint match)", "$680.00"],
            ["2", "Replace driver-side tail light assembly (OEM part #33550-TLA-A01)", "$420.00"],
            ["3", "Blend and clear-coat adjacent panels for seamless color match", "$350.00"],
            ["4", "Paint materials, supplies, and hazardous waste disposal", "$220.00"],
            ["5", "Final quality inspection and detail wash", "$180.00"],
        ],
        col_widths=[0.4 * inch, 5.5 * inch, 1.3 * inch],
    )
    summary = cost_summary_with_total(
        s,
        [("Parts", "$640.00"),
         ("Labor (8 hours @ $95.00/hr)", "$760.00"),
         ("Materials &amp; Supplies", "$450.00")],
        "Total Estimate", "$1,850.00",
    )
    story = [
        header_block(s, "Repair Estimate",
                     "Cascade Auto Body · 8742 SE Powell Blvd, Portland, OR 97266 · "
                     "(503) 555-0291 · License #OR-ARB-2019-5541",
                     "ESTIMATE NO. EST-2026-0416"),
        Spacer(1, 6),
        section_bar(s, "Customer &amp; Vehicle Information"),
        Spacer(1, 2),
        kv_grid(s, [
            ("Customer Name", "Rachel Nguyen"),
            ("Vehicle", "2021 Honda CR-V EX — Lunar Silver Metallic"),
            ("VIN", "2HKRW2H53MH604817"),
            ("Estimate Date", "2026-04-16"),
            ("Policy Reference", "AU-2025-CP-04821"),
            ("Damage Type", "Collision — Rear bumper impact while parked"),
        ], cols=2),
        Spacer(1, 4),
        callout_box(s, "Affected Area",
            "Rear bumper cover, driver-side tail light assembly. No structural or mechanical damage observed; "
            "vehicle remains drivable."),
        Spacer(1, 6),
        section_bar(s, "Itemized Repairs"),
        Spacer(1, 2),
        item_table,
        Spacer(1, 6),
        section_bar(s, "Cost Summary"),
        Spacer(1, 4),
        summary,
        Spacer(1, 6),
        section_bar(s, "Estimated Labor &amp; Terms"),
        Spacer(1, 2),
        kv_grid(s, [
            ("Total Labor Hours", "8"),
            ("Estimated Duration", "2–3 business days"),
            ("Parts Source", "OEM unless otherwise approved"),
            ("Warranty", "Lifetime on paint · 1-year on labor"),
        ], cols=2),
        Spacer(1, 4),
        Paragraph(
            "<b>Terms &amp; Conditions:</b> Estimate valid for 30 days from date of issue. Final costs may vary if "
            "hidden damage is discovered during disassembly. Payment due upon completion unless arranged with insurer.",
            s["narrative"],
        ),
        Spacer(1, 6),
        footer_block(s, "Cascade Auto Body · EST-2026-0416 · estimates@cascadeautobody.example.com · Page 1 of 1"),
    ]
    build_doc(out_path, story, "Repair Estimate — Cascade Auto Body")


# =====================================================================
# CLAIM 5 — Derek Holloway · Auto (total loss · liability-only policy)
# =====================================================================
def claim5_submission_form(out_path: Path):
    s = build_styles()
    story = [
        header_block(s, "Claim Submission Form",
                     "Personal &amp; Commercial Lines · Form ACI-CLM-01 · Rev. 2025-01",
                     "CLAIM REF: ACI-2026-01547-05"),
        Spacer(1, 6),
        Paragraph(
            "Please complete all fields below. Attach supporting documents (policy, photos, repair estimate) when "
            "submitting your claim. Incomplete submissions may delay processing.",
            s["subtitle"],
        ),
        Spacer(1, 4),
        section_bar(s, "Claimant Information"),
        Spacer(1, 2),
        kv_grid(s, [
            ("Claimant Full Name", "Derek Holloway"),
            ("Phone Number", "+1 (425) 555-0963"),
            ("Email Address", "derek.holloway@email.com"),
            ("Mailing Address", "5630 Ridgeview Ct, Kirkland, WA 98034"),
        ], cols=2),
        Spacer(1, 6),
        section_bar(s, "Policy &amp; Incident"),
        Spacer(1, 2),
        kv_grid(s, [
            ("Policy Number", "AU-2025-BL-01547"),
            ("Date of Incident", "2026-05-02"),
        ], cols=2),
        Spacer(1, 4),
        callout_box(s, "Description of Incident",
            "On May 2, 2026, at approximately 6:45 AM, I was driving my 2019 Nissan Altima S (Silver, "
            "VIN 1N4BL4BV0KC215903) eastbound on SR-520 near the Evergreen Point interchange when a deer suddenly "
            "entered the roadway from the right shoulder. I swerved to avoid the animal and lost control on the wet "
            "pavement, crossed the center median, and collided head-on with a concrete barrier at approximately 55 mph. "
            "The front end of the vehicle was completely crushed on impact — the engine compartment collapsed, both "
            "front airbags deployed, the windshield shattered, and the driver-side front wheel assembly was torn from "
            "the axle. I was transported by ambulance to EvergreenHealth Medical Center with minor injuries (bruised "
            "ribs, lacerations from glass). The vehicle was towed by AAA to Eastside Collision Center, which "
            "determined the vehicle is a total loss. A police report was filed at the scene (WSP Incident "
            "#WSP-2026-050204). Photographs and the repair estimate from Eastside Collision Center are attached. "
            "I am requesting full settlement of the repair estimate.",
            style_key="narrative_small"),
        Spacer(1, 6),
        claim_amount_panel(s, "Claimed Amount (USD)", "$45,000.00"),
        Spacer(1, 8),
        section_bar(s, "Claimant Declaration &amp; Signature"),
        Spacer(1, 2),
        Paragraph(
            "I certify that the information provided is true and complete to the best of my knowledge.",
            s["narrative"]),
        Spacer(1, 4),
        signature_block(s, "Derek Holloway", "2026-05-05"),
        Spacer(1, 8),
        footer_block(s, "AnyCompany Insurance · Claims Department · Form ACI-CLM-01 · Page 1 of 1"),
    ]
    build_doc(out_path, story, "AnyCompany Insurance — Claim Submission Form")


def claim5_policy_document(out_path: Path):
    s = build_styles()
    story = [
        header_block(s, "Automobile Insurance Policy Declaration",
                     "Liability-Only Coverage",
                     "POLICY: AU-2025-BL-01547"),
        Spacer(1, 6),
        section_bar(s, "Policyholder Information"),
        Spacer(1, 2),
        kv_grid(s, [
            ("Policyholder Name", "Derek Holloway"),
            ("Mailing Address", "5630 Ridgeview Ct, Kirkland, WA 98034"),
            ("Phone", "(425) 555-0963"),
            ("Email", "derek.holloway@email.com"),
        ], cols=2),
        Spacer(1, 6),
        section_bar(s, "Coverage Details"),
        Spacer(1, 2),
        kv_grid(s, [
            ("Coverage Type", "Automobile — Liability Only"),
            ("Coverage Limit", "$25,000.00 (third-party)"),
            ("Deductible", "$1,000.00"),
            ("Annual Premium", "$840.00"),
        ], cols=2),
        Spacer(1, 6),
        section_bar(s, "Covered Perils"),
        Spacer(1, 2),
        perils_grid(s, [
            ("Third-Party Liability",
             "Bodily injury and property damage liability to <b>third parties</b> arising from the operation of the "
             "insured vehicle."),
            ("Medical Payments",
             "Medical expenses for the policyholder and passengers, up to $5,000 per person."),
        ]),
        Spacer(1, 4),
        warning_box(s,
            "IMPORTANT: This policy does NOT include comprehensive or collision coverage. Damage to the "
            "INSURED VEHICLE from any cause (collision, animal strike, weather, theft, vandalism, fire) is "
            "NOT covered under this policy. Only damage to OTHER parties is covered."),
        Spacer(1, 6),
        section_bar(s, "Policy Period"),
        Spacer(1, 2),
        kv_grid(s, [
            ("Effective Date", "2025-09-01"),
            ("Expiration Date", "2027-09-01"),
            ("Status", status_badge("Active", STATUS_GREEN)),
            ("Premium Status", "Paid in Full"),
        ], cols=2),
        Spacer(1, 6),
        section_bar(s, "Insured Vehicle"),
        Spacer(1, 2),
        kv_grid(s, [
            ("Year / Make / Model", "2019 Nissan Altima S (base trim)"),
            ("VIN", "1N4BL4BV0KC215903"),
            ("Color", "Brilliant Silver"),
            ("License Plate", "WA BKR-4471"),
            ("Annual Mileage (Est.)", "18,000 miles"),
            ("Beneficiary", "Derek Holloway (Primary — Policyholder)"),
        ], cols=2),
        Spacer(1, 6),
        footer_block(s, "AnyCompany Insurance · Policy AU-2025-BL-01547 · Page 1 of 1"),
    ]
    build_doc(out_path, story, "AnyCompany Insurance — Policy AU-2025-BL-01547")


def claim5_repair_estimate(out_path: Path):
    s = build_styles()
    item_table = itemized_table(
        s, ["#", "Description", "Cost"],
        [
            ["1", "Front bumper, grille, hood, fender replacement (OEM parts)", "$6,800.00"],
            ["2", "Engine removal and replacement (remanufactured 2.5L QR25DE — precautionary)", "$11,500.00"],
            ["3", "Transmission inspection and replacement (CVT — precautionary)", "$5,800.00"],
            ["4", "Front subframe and suspension replacement", "$3,900.00"],
            ["5", "Airbag system replacement (full set — 6 airbags + control module)", "$5,200.00"],
            ["6", "Windshield replacement and ADAS forward-camera calibration (×3 sessions)", "$2,400.00"],
            ["7", "ADAS full-suite recalibration: lane-keep, blind-spot, adaptive cruise", "$3,600.00"],
            ["8", "Diagnostic scan and electronic control module reflash", "$1,800.00"],
            ["9", "Storage fees (45 days @ $65/day)", "$2,925.00"],
            ["10", "Loss-of-use rental coverage (45 days @ $85/day)", "$3,825.00"],
        ],
        col_widths=[0.4 * inch, 5.5 * inch, 1.3 * inch],
    )
    cost_summary = Table(
        [
            [Paragraph("Parts (OEM)", s["value"]),
             Paragraph("$22,400.00", ParagraphStyle("v", parent=s["value"], alignment=TA_RIGHT))],
            [Paragraph("Labor (95 hours @ $115.00/hr)", s["value"]),
             Paragraph("$10,925.00", ParagraphStyle("v", parent=s["value"], alignment=TA_RIGHT))],
            [Paragraph("Materials, supplies &amp; calibration", s["value"]),
             Paragraph("$4,925.00", ParagraphStyle("v", parent=s["value"], alignment=TA_RIGHT))],
            [Paragraph("Storage &amp; loss-of-use", s["value"]),
             Paragraph("$6,750.00", ParagraphStyle("v", parent=s["value"], alignment=TA_RIGHT))],
            [Paragraph("<b>Total — Estimated Repair</b>", s["value"]),
             Paragraph("<b>$45,000.00</b>", ParagraphStyle("v", parent=s["value"], alignment=TA_RIGHT))],
            [Paragraph("Fair Market Value of Vehicle (KBB)", s["value"]),
             Paragraph("$22,500.00", ParagraphStyle("v", parent=s["value"], alignment=TA_RIGHT))],
        ],
        colWidths=[2.6 * inch, 1.0 * inch],
        style=TableStyle([
            ("LEFTPADDING", (0, 0), (-1, -1), 8),
            ("RIGHTPADDING", (0, 0), (-1, -1), 8),
            ("TOPPADDING", (0, 0), (-1, -1), 3),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
            ("LINEBELOW", (0, 0), (-1, -3), 0.3, BRAND_RULE),
            ("LINEABOVE", (0, 4), (-1, 4), 0.6, BRAND_PRIMARY),
        ]),
    )
    settlement_panel = Table(
        [[Paragraph("REQUESTED<br/>SETTLEMENT", ParagraphStyle(
            "tl", fontName="Helvetica-Bold", fontSize=8.5,
            textColor=colors.white, leading=10)),
          Paragraph("$45,000.00", ParagraphStyle(
            "tv", fontName="Helvetica-Bold", fontSize=18,
            textColor=colors.white, leading=20, alignment=TA_RIGHT))]],
        colWidths=[1.8 * inch, 1.6 * inch],
        style=TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), BRAND_ACCENT),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("LEFTPADDING", (0, 0), (-1, -1), 10),
            ("RIGHTPADDING", (0, 0), (-1, -1), 10),
            ("TOPPADDING", (0, 0), (-1, -1), 8),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
        ]),
    )
    summary_row = Table(
        [[cost_summary, settlement_panel]],
        colWidths=[3.6 * inch, 3.6 * inch],
        style=TableStyle([
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("LEFTPADDING", (0, 0), (-1, -1), 0),
            ("RIGHTPADDING", (0, 0), (-1, -1), 0),
        ]),
    )

    story = [
        header_block(s, "Vehicle Repair Estimate",
                     "Eastside Collision Center · 12400 NE 124th St, Kirkland, WA 98034 · "
                     "(425) 555-0847 · License #WA-ARB-2016-8823",
                     "ESTIMATE NO. EST-2026-0504"),
        Spacer(1, 6),
        section_bar(s, "Customer &amp; Vehicle Information"),
        Spacer(1, 2),
        kv_grid(s, [
            ("Customer Name", "Derek Holloway"),
            ("Vehicle", "2019 Nissan Altima S — Brilliant Silver"),
            ("VIN", "1N4BL4BV0KC215903"),
            ("Odometer", "67,420 miles"),
            ("Estimate Date", "2026-05-04"),
            ("Policy Reference", "AU-2025-BL-01547"),
            ("Damage Type", "Frontal collision with concrete barrier at ~55 mph"),
            ("Affected Areas", "Front end, engine compartment, suspension, airbags"),
        ], cols=2),
        Spacer(1, 6),
        section_bar(s, "Itemized Repairs"),
        Spacer(1, 2),
        item_table,
        Spacer(1, 6),
        section_bar(s, "Cost Summary &amp; Settlement Request"),
        Spacer(1, 4),
        summary_row,
        Spacer(1, 6),
        Paragraph(
            "<b>Terms &amp; Conditions:</b> Estimate valid for 15 days from date of issue. Vehicle currently stored "
            "at our facility; storage fees of $65/day apply through end of repair or settlement. All work performed "
            "to I-CAR standards with OEM parts unless otherwise approved by insurer.",
            s["narrative_small"],
        ),
        Spacer(1, 4),
        footer_block(s, "Eastside Collision Center · EST-2026-0504 · estimates@eastsidecollision.example.com · Page 1 of 1"),
    ]
    build_doc(out_path, story, "Repair Estimate — Eastside Collision Center")


# ----- Registry & entry -----
CLAIM_BUILDERS = {
    1: {
        "submission-form": claim1_submission_form,
        "policy-document": claim1_policy_document,
        "repair-estimate": claim1_repair_estimate,
    },
    2: {
        "submission-form": claim2_submission_form,
        "policy-document": claim2_policy_document,
        "repair-estimate": claim2_repair_estimate,
    },
    3: {
        "submission-form": claim3_submission_form,
        "policy-document": claim3_policy_document,
        "repair-estimate": claim3_repair_estimate,
    },
    4: {
        "submission-form": claim4_submission_form,
        "policy-document": claim4_policy_document,
        "repair-estimate": claim4_repair_estimate,
    },
    5: {
        "submission-form": claim5_submission_form,
        "policy-document": claim5_policy_document,
        "repair-estimate": claim5_repair_estimate,
    },
}


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--claim", type=int, help="Single claim number to generate")
    p.add_argument("--all", action="store_true", help="Generate all claims")
    p.add_argument("--out-dir", type=Path, required=True,
                   help="When --claim, output directory; when --all, parent directory containing claim-N folders")
    args = p.parse_args()

    targets = []
    if args.all:
        for n in sorted(CLAIM_BUILDERS):
            targets.append((n, args.out_dir / f"claim-{n}"))
    elif args.claim is not None:
        targets.append((args.claim, args.out_dir))
    else:
        raise SystemExit("Provide --claim N or --all")

    for claim_num, out_dir in targets:
        builders = CLAIM_BUILDERS.get(claim_num)
        if not builders:
            print(f"skip claim-{claim_num}: no builder")
            continue
        out_dir.mkdir(parents=True, exist_ok=True)
        for kind, fn in builders.items():
            out = out_dir / f"claim-{claim_num}-{kind}.pdf"
            fn(out)
            print(f"wrote {out}")


if __name__ == "__main__":
    main()
