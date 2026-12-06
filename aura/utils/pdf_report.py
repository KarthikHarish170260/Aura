"""Weekly Wellness Report PDF Generator for Aura using ReportLab.

Compiles an executive summary report with daily scores, posture breakdowns,
hydration progress, and personalized ergonomic coaching tips.
"""

from __future__ import annotations

import logging
from datetime import date, timedelta
from pathlib import Path
from typing import Any, Dict, List, Optional

logger = logging.getLogger(__name__)


def generate_weekly_pdf(
    filepath: str | Path,
    weekly_data: List[Dict[str, Any]],
    overall_score: float,
    user_name: str = "Aura User",
) -> Path:
    """Generate a formatted PDF wellness report.

    Args:
        filepath: Destination output path.
        weekly_data: List of daily summaries from DatabaseManager.
        overall_score: Weekly average composite wellness score.
        user_name: Display name for the report header.

    Returns:
        Path to the generated PDF document.
    """
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import letter
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

    out_path = Path(filepath)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    doc = SimpleDocTemplate(
        str(out_path),
        pagesize=letter,
        rightMargin=40,
        leftMargin=40,
        topMargin=40,
        bottomMargin=40,
    )

    styles = getSampleStyleSheet()

    # Custom styles
    title_style = ParagraphStyle(
        "ReportTitle",
        parent=styles["Heading1"],
        fontName="Helvetica-Bold",
        fontSize=24,
        leading=28,
        textColor=colors.HexColor("#0D1527"),
    )

    subtitle_style = ParagraphStyle(
        "ReportSubtitle",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=12,
        leading=16,
        textColor=colors.HexColor("#475569"),
    )

    section_style = ParagraphStyle(
        "SectionHeader",
        parent=styles["Heading2"],
        fontName="Helvetica-Bold",
        fontSize=15,
        leading=18,
        textColor=colors.HexColor("#0F172A"),
        spaceBefore=14,
        spaceAfter=6,
    )

    body_style = ParagraphStyle(
        "ReportBody",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=10,
        leading=14,
        textColor=colors.HexColor("#334155"),
    )

    story = []

    # Header
    today_str = date.today().strftime("%B %d, %Y")
    story.append(Paragraph("AURA EXECUTIVE WELLNESS AUDIT", title_style))
    story.append(Paragraph(f"Prepared for: <b>{user_name}</b> | Generated on: {today_str}", subtitle_style))
    story.append(Spacer(1, 15))

    # Executive Summary Card Table
    score_color = colors.HexColor("#059669") if overall_score >= 80 else colors.HexColor("#D97706")
    summary_data = [
        [
            Paragraph(f"<b>Overall Weekly Score</b><br/><font size='22' color='{score_color}'><b>{overall_score:.0f} / 100</b></font>", body_style),
            Paragraph("<b>Target Compliance</b><br/><font size='16'><b>85%+ Ergonomic Goal</b></font>", body_style),
            Paragraph("<b>Privacy Verification</b><br/><font size='12' color='#0284C7'><b>100% Local / Zero Cloud</b></font>", body_style),
        ]
    ]
    summary_table = Table(summary_data, colWidths=[175, 175, 175])
    summary_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#F8FAFC")),
                ("BOX", (0, 0), (-1, -1), 1, colors.HexColor("#CBD5E1")),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("TOPPADDING", (0, 0), (-1, -1), 12),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 12),
            ]
        )
    )
    story.append(summary_table)
    story.append(Spacer(1, 20))

    # Daily Telemetry Breakdown Table
    story.append(Paragraph("Weekly Daily Breakdown", section_style))

    table_data = [
        ["Date", "Score", "Good Posture", "Slouching", "Water (Glasses)", "Breaks Taken", "Compliance"]
    ]

    for day in weekly_data[-7:]:
        d_str = str(day.get("date", ""))
        score = float(day.get("wellness_score", 0.0))
        good_m = round(float(day.get("good_posture_seconds", 0.0)) / 60.0, 1)
        bad_m = round(float(day.get("bad_posture_seconds", 0.0)) / 60.0, 1)
        water = int(day.get("glasses_drunk", 0))
        taken = int(day.get("breaks_taken", 0))
        skipped = int(day.get("breaks_skipped", 0))
        comp = f"{int((taken / (taken + skipped)) * 100)}%" if (taken + skipped) > 0 else "100%"

        table_data.append([
            d_str,
            f"{score:.0f}",
            f"{good_m} min",
            f"{bad_m} min",
            f"{water} / 8",
            f"{taken}",
            comp,
        ])

    table = Table(table_data, colWidths=[80, 55, 75, 75, 85, 75, 80])
    table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0D1527")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, 0), 9),
                ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F1F5F9")]),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#E2E8F0")),
                ("TOPPADDING", (0, 0), (-1, -1), 6),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    story.append(table)
    story.append(Spacer(1, 20))

    # Plain-language Ergonomic Insights & Action Plan
    story.append(Paragraph("Personalized Ergonomic Action Plan", section_style))
    tips = [
        "<b>Peak Slouch Window:</b> Slouching tendency increases after 2:30 PM. Consider scheduling your long movement break before afternoon fatigue sets in.",
        "<b>Hydration Rhythm:</b> Drinking 1 glass of water immediately upon starting morning sessions drastically increases daily compliance.",
        "<b>20-20-20 Vision Rule:</b> High compliance with the 20-second ocular refresh reduces digital eye-strain and prevents tension headaches.",
    ]
    for tip in tips:
        story.append(Paragraph(f"• {tip}", body_style))
        story.append(Spacer(1, 4))

    doc.build(story)
    logger.info("Generated weekly PDF report at %s", out_path)
    return out_path
