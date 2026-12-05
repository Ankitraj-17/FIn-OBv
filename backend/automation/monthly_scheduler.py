"""Python automation for end-of-month detection, human review gating, and duplicate-safe reports."""

from __future__ import annotations

import calendar
import json
from datetime import date
from pathlib import Path
from typing import Any

from backend.services.analytics import compute_dashboard_analytics
from backend.services.gemini_service import analyze_spending_and_savings
from backend.services.pdf_service import generate_monthly_pdf
from backend.services.sheets_service import load_expenses_df

ROOT_DIR = Path(__file__).resolve().parent.parent.parent
REPORTS_LOG = ROOT_DIR / "data" / "generated_reports_log.json"


def is_end_of_month(check_date: date | None = None) -> bool:
    today = check_date or date.today()
    last_day = calendar.monthrange(today.year, today.month)[1]
    return today.day == last_day


def load_reports_log() -> list[dict[str, Any]]:
    if REPORTS_LOG.exists():
        return json.loads(REPORTS_LOG.read_text(encoding="utf-8"))
    return []


def preview_monthly_report(
    target_month: str | None = None,
    force_manual: bool = False,
    allow_overwrite: bool = False,
    api_key: str | None = None,
) -> dict[str, Any]:
    """Generate monthly summary + AI insights for user review without persisting yet."""
    df = load_expenses_df()
    summary = compute_dashboard_analytics(df, target_month=target_month)
    month = target_month or summary["active_month"] or date.today().strftime("%Y-%m")

    if not force_manual and not is_end_of_month():
        return {
            "status": "SKIPPED_NOT_END_OF_MONTH",
            "month": month,
            "message": "Today is not the last day of the month. Enable On-Demand trigger to preview.",
        }

    log = load_reports_log()
    if any(entry.get("month") == month for entry in log) and not allow_overwrite:
        return {
            "status": "SKIPPED_DUPLICATE_REPORT",
            "month": month,
            "message": f"Monthly report for {month} already exists. Enable overwrite to regenerate.",
        }

    insights = analyze_spending_and_savings(summary, api_key=api_key)
    return {
        "status": "PENDING_REVIEW",
        "month": month,
        "summary": summary,
        "insights": insights,
        "mode": "On-Demand" if force_manual else "Scheduled",
    }


def accept_and_save_monthly_report(
    month: str,
    insights: dict[str, Any],
    mode: str = "On-Demand",
    allow_overwrite: bool = False,
) -> dict[str, Any]:
    """Persist user-approved AI observations and generate the downloadable PDF report."""
    log = load_reports_log()
    if any(entry.get("month") == month for entry in log) and not allow_overwrite:
        return {
            "status": "SKIPPED_DUPLICATE_REPORT",
            "month": month,
            "message": f"Monthly report for {month} already exists.",
        }

    df = load_expenses_df()
    summary = compute_dashboard_analytics(df, target_month=month)
    pdf_path = generate_monthly_pdf(month=month, summary=summary, insights=insights)

    entry = {
        "month": month,
        "total_expenses": summary["monthly_expenses"],
        "transaction_count": summary["monthly_transaction_count"],
        "pdf_path": str(pdf_path),
        "pdf_filename": pdf_path.name,
        "mode": mode,
        "review_status": "ACCEPTED",
        "insights": insights,
    }
    log = [r for r in log if r.get("month") != month]
    log.insert(0, entry)
    REPORTS_LOG.write_text(json.dumps(log, indent=2) + "\n", encoding="utf-8")
    return {"status": "GENERATED", **entry}


def run_monthly_report_automation(
    target_month: str | None = None,
    force_manual: bool = False,
    allow_overwrite: bool = False,
    api_key: str | None = None,
) -> dict[str, Any]:
    """End-to-end automated run (used by background scheduler and automated tests)."""
    preview = preview_monthly_report(
        target_month=target_month,
        force_manual=force_manual,
        allow_overwrite=allow_overwrite,
        api_key=api_key,
    )
    if preview["status"] != "PENDING_REVIEW":
        return preview
    return accept_and_save_monthly_report(
        month=preview["month"],
        insights=preview["insights"],
        mode=preview["mode"],
        allow_overwrite=allow_overwrite,
    )
