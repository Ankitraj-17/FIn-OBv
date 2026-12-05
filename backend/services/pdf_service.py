"""Executive-grade PDF monthly financial report generator using fpdf2."""

from __future__ import annotations

from datetime import date
from pathlib import Path
from typing import Any

from fpdf import FPDF

ROOT_DIR = Path(__file__).resolve().parent.parent.parent
REPORTS_DIR = ROOT_DIR / "reports"


def _safe_text(text: Any) -> str:
    """Ensure text is Latin-1 safe for built-in PDF fonts."""
    return str(text).replace("₹", "Rs. ").encode("latin-1", "replace").decode("latin-1")


class _FinanceReportPDF(FPDF):
    def footer(self) -> None:
        self.set_y(-14)
        self.set_font("Helvetica", "I", 8)
        self.set_text_color(100, 116, 139)
        self.cell(
            0,
            8,
            _safe_text(f"Ankitraj Jha (Roll No: 150096725050)  |  AI Personal Finance Assistant  |  Page {self.page_no()}"),
            align="C",
        )


def generate_monthly_pdf(
    month: str,
    summary: dict[str, Any],
    insights: dict[str, Any],
    output_path: Path | None = None,
) -> Path:
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    target = output_path or (REPORTS_DIR / f"monthly_report_{month}.pdf")

    pdf = _FinanceReportPDF()
    pdf.set_auto_page_break(auto=True, margin=18)
    pdf.add_page()

    # RELife Obsidian Header Banner + Gold Accent Strip
    pdf.set_fill_color(17, 17, 17)
    pdf.rect(0, 0, 210, 30, style="F")
    pdf.set_fill_color(246, 195, 36)
    pdf.rect(0, 30, 210, 2.5, style="F")
    pdf.set_xy(12, 8)
    pdf.set_text_color(255, 255, 255)
    pdf.set_font("Helvetica", "B", 17)
    pdf.cell(0, 8, _safe_text(f"Monthly Personal Finance Report - {month}"), ln=True)
    pdf.set_x(12)
    pdf.set_font("Helvetica", "", 9.5)
    pdf.set_text_color(209, 213, 219)
    pdf.cell(0, 6, _safe_text(f"Student: Ankitraj Jha  |  Roll No: 150096725050  |  Generated on {date.today().isoformat()}"), ln=True)
    pdf.set_text_color(17, 24, 39)
    pdf.set_y(38)

    # 1. KPI Summary Cards (White + Obsidian + Gold matching RELife)
    pdf.set_font("Helvetica", "B", 12)
    pdf.cell(0, 8, "1. Executive Summary", ln=True)
    kpis = [
        ("Monthly Spend", f"Rs. {summary['monthly_expenses']:,.2f}"),
        ("Transactions", str(summary.get("monthly_transaction_count", summary["transaction_count"]))),
        ("Avg. Expense", f"Rs. {summary['average_expense']:,.2f}"),
        ("Top Category", f"{summary['top_category']} ({summary['top_category_pct']}%)"),
    ]
    card_w = 44
    gap = 3
    y_cards = pdf.get_y() + 1
    for i, (label, val) in enumerate(kpis):
        x = 12 + i * (card_w + gap)
        if i == 3:
            pdf.set_fill_color(246, 195, 36)
            pdf.set_draw_color(234, 179, 8)
        elif i == 0:
            pdf.set_fill_color(17, 17, 17)
            pdf.set_draw_color(17, 17, 17)
        else:
            pdf.set_fill_color(250, 250, 250)
            pdf.set_draw_color(229, 231, 235)
        pdf.rect(x, y_cards, card_w, 18, style="DF")
        pdf.set_xy(x + 3, y_cards + 3)
        pdf.set_font("Helvetica", "", 7.5)
        pdf.set_text_color(156, 163, 175) if i == 0 else (pdf.set_text_color(66, 32, 6) if i == 3 else pdf.set_text_color(107, 114, 128))
        pdf.cell(card_w - 6, 4, _safe_text(label.upper()), ln=True)
        pdf.set_x(x + 3)
        pdf.set_font("Helvetica", "B", 9.5)
        pdf.set_text_color(255, 255, 255) if i == 0 else pdf.set_text_color(17, 24, 39)
        pdf.cell(card_w - 6, 6, _safe_text(val))
    pdf.set_y(y_cards + 24)
    pdf.set_text_color(17, 24, 39)

    # 2. Category-Wise Breakdown with RELife Gold/Obsidian bars
    pdf.set_font("Helvetica", "B", 12)
    pdf.cell(0, 8, "2. Category-Wise Spending Breakdown", ln=True)
    pdf.set_fill_color(17, 17, 17)
    pdf.set_text_color(255, 255, 255)
    pdf.set_font("Helvetica", "B", 9.5)
    pdf.cell(52, 7, " Category", border=1, fill=True)
    pdf.cell(40, 7, "Amount (Rs.) ", border=1, align="R", fill=True)
    pdf.cell(28, 7, "Share (%) ", border=1, align="R", fill=True)
    pdf.cell(66, 7, " Visual Distribution", border=1, fill=True, ln=True)

    pdf.set_font("Helvetica", "", 9.5)
    pdf.set_text_color(17, 24, 39)
    for idx, item in enumerate(summary["category_breakdown"]):
        fill = idx % 2 == 1
        pdf.set_fill_color(250, 250, 250)
        pdf.cell(52, 7, _safe_text(f" {item['category']}"), border=1, fill=fill)
        pdf.cell(40, 7, _safe_text(f"{item['amount']:,.2f} "), border=1, align="R", fill=fill)
        pdf.cell(28, 7, _safe_text(f"{item['percentage']:.1f}% "), border=1, align="R", fill=fill)
        x_bar = pdf.get_x()
        y_bar = pdf.get_y()
        pdf.cell(66, 7, "", border=1, fill=fill, ln=True)
        bar_w = max(2.0, min(60.0, (float(item["percentage"]) / 100.0) * 60.0))
        pdf.set_fill_color(246, 195, 36) if idx == 0 else pdf.set_fill_color(17, 17, 17)
        pdf.rect(x_bar + 3, y_bar + 2, bar_w, 3, style="F")
    pdf.ln(5)

    # 3. Budget vs Actual Comparison (with Status & Total Row)
    pdf.set_font("Helvetica", "B", 12)
    pdf.cell(0, 8, "3. Monthly Budget vs Actual Comparison", ln=True)
    pdf.set_font("Helvetica", "", 8.5)
    pdf.set_text_color(71, 85, 105)
    pdf.cell(0, 5, "Compares your configured monthly category limits (Settings) against actual spending this month.", ln=True)
    pdf.set_text_color(15, 23, 42)

    pdf.set_fill_color(30, 41, 59)
    pdf.set_text_color(255, 255, 255)
    pdf.set_font("Helvetica", "B", 9.5)
    pdf.cell(44, 7, " Category", border=1, fill=True)
    pdf.cell(36, 7, "Budget (Rs.) ", border=1, align="R", fill=True)
    pdf.cell(36, 7, "Actual (Rs.) ", border=1, align="R", fill=True)
    pdf.cell(38, 7, "Variance (Rs.) ", border=1, align="R", fill=True)
    pdf.cell(32, 7, " Status", border=1, align="C", fill=True, ln=True)

    pdf.set_font("Helvetica", "", 9)
    total_budget = 0.0
    total_actual = 0.0
    for idx, row in enumerate(summary["budget_comparison"]):
        b = float(row["budget"])
        a = float(row["actual"])
        rem = float(row["remaining"])
        total_budget += b
        total_actual += a
        status = "Over Budget" if a > b else ("On Track" if a > 0 else "Unused")
        fill = idx % 2 == 1
        pdf.set_fill_color(248, 250, 252)
        pdf.set_text_color(15, 23, 42)
        pdf.cell(44, 6.5, _safe_text(f" {row['category']}"), border=1, fill=fill)
        pdf.cell(36, 6.5, _safe_text(f"{b:,.2f} "), border=1, align="R", fill=fill)
        pdf.cell(36, 6.5, _safe_text(f"{a:,.2f} "), border=1, align="R", fill=fill)
        pdf.cell(38, 6.5, _safe_text(f"{rem:,.2f} "), border=1, align="R", fill=fill)
        if a > b:
            pdf.set_text_color(185, 28, 28)
        elif a > 0:
            pdf.set_text_color(21, 128, 61)
        else:
            pdf.set_text_color(100, 116, 139)
        pdf.cell(32, 6.5, _safe_text(status), border=1, align="C", fill=fill, ln=True)

    pdf.set_font("Helvetica", "B", 9.5)
    pdf.set_text_color(15, 23, 42)
    pdf.set_fill_color(226, 232, 240)
    pdf.cell(44, 7, " Total", border=1, fill=True)
    pdf.cell(36, 7, _safe_text(f"{total_budget:,.2f} "), border=1, align="R", fill=True)
    pdf.cell(36, 7, _safe_text(f"{total_actual:,.2f} "), border=1, align="R", fill=True)
    pdf.cell(38, 7, _safe_text(f"{(total_budget - total_actual):,.2f} "), border=1, align="R", fill=True)
    pdf.cell(32, 7, _safe_text("Over" if total_actual > total_budget else "Within"), border=1, align="C", fill=True, ln=True)
    pdf.ln(5)

    # 4. Spending Trends
    pdf.set_font("Helvetica", "B", 12)
    pdf.cell(0, 8, "4. Monthly Spending Trends", ln=True)
    pdf.set_font("Helvetica", "", 9.5)
    for t in summary["monthly_trends"]:
        pdf.cell(0, 6, _safe_text(f"  - {t['month']}: Rs. {t['amount']:,.2f}"), ln=True)
    pdf.ln(4)

    # 5. AI Observations & Saving Plan (RELife Gold Callout)
    pdf.set_x(pdf.l_margin)
    pdf.set_font("Helvetica", "B", 12)
    pdf.cell(0, 8, "5. AI Financial Insights & Savings Plan", ln=True)
    pdf.set_fill_color(254, 240, 138)
    pdf.set_draw_color(234, 179, 8)
    pdf.set_text_color(66, 32, 6)
    pdf.set_font("Helvetica", "", 9.5)
    pdf.set_x(pdf.l_margin)
    pdf.multi_cell(pdf.epw, 6, _safe_text(f"Summary: {insights.get('monthly_summary', '')}"), border=1, fill=True)
    pdf.set_text_color(17, 24, 39)
    pdf.set_draw_color(203, 213, 225)
    pdf.ln(2)
    for p in insights.get("spending_patterns", []):
        pdf.set_x(pdf.l_margin)
        pdf.multi_cell(pdf.epw, 5.5, _safe_text(f"  * Pattern: {p}"))
    for s in insights.get("saving_suggestions", []):
        pdf.set_x(pdf.l_margin)
        pdf.multi_cell(
            pdf.epw,
            5.5,
            _safe_text(
                f"  * Save [{s.get('target_category')}]: {s.get('action')} "
                f"(Est. Save: Rs. {float(s.get('estimated_monthly_saving', 0)):,.2f}/mo)"
            ),
        )
    pdf.ln(3)
    pdf.set_x(pdf.l_margin)
    pdf.set_font("Helvetica", "I", 8.5)
    pdf.set_text_color(100, 116, 139)
    pdf.multi_cell(pdf.epw, 5, _safe_text(insights.get("disclaimer", "")))

    pdf.output(str(target))
    return target
