"""API routes for AI Financial Insights and Automated Monthly PDF Reports."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel

from backend.automation.monthly_scheduler import (
    accept_and_save_monthly_report,
    is_end_of_month,
    load_reports_log,
    preview_monthly_report,
)
from backend.services.analytics import compute_dashboard_analytics
from backend.services.gemini_service import analyze_spending_and_savings
from backend.services.sheets_service import load_expenses_df

router = APIRouter(prefix="/api/reports", tags=["Reports & Insights"])
ROOT_DIR = Path(__file__).resolve().parent.parent.parent
REPORTS_DIR = ROOT_DIR / "reports"


class InsightsRequest(BaseModel):
    gemini_api_key: str | None = None
    month: str | None = None


class GenerateReportRequest(BaseModel):
    month: str | None = None
    force_manual: bool = False
    allow_overwrite: bool = False
    gemini_api_key: str | None = None


class AcceptReportRequest(BaseModel):
    month: str
    insights: dict[str, Any]
    mode: str = "On-Demand"
    allow_overwrite: bool = True


@router.get("/insights")
def get_ai_insights_auto(month: str | None = None) -> dict[str, Any]:
    """Automatically compute Pandas summary + AI insights on load without manual button click."""
    df = load_expenses_df()
    summary = compute_dashboard_analytics(df, target_month=month)
    insights = analyze_spending_and_savings(summary)
    return {"summary": summary, "insights": insights}


@router.post("/insights")
def get_ai_insights(req: InsightsRequest) -> dict[str, Any]:
    df = load_expenses_df()
    summary = compute_dashboard_analytics(df, target_month=req.month)
    insights = analyze_spending_and_savings(summary, api_key=req.gemini_api_key)
    return {"summary": summary, "insights": insights}


@router.get("")
def list_reports() -> dict[str, Any]:
    return {
        "is_end_of_month": is_end_of_month(),
        "reports": load_reports_log(),
    }


@router.post("/generate")
def generate_report(req: GenerateReportRequest) -> dict[str, Any]:
    """Generate monthly report preview for human review (respects end-of-month & duplicate checks)."""
    return preview_monthly_report(
        target_month=req.month,
        force_manual=req.force_manual,
        allow_overwrite=req.allow_overwrite,
        api_key=req.gemini_api_key,
    )


@router.post("/accept")
def accept_report(req: AcceptReportRequest) -> dict[str, Any]:
    """Save user-approved observations and generate the monthly PDF report."""
    return accept_and_save_monthly_report(
        month=req.month,
        insights=req.insights,
        mode=req.mode,
        allow_overwrite=req.allow_overwrite,
    )


@router.get("/download/{month}")
def download_monthly_pdf(month: str) -> FileResponse:
    pdf_path = REPORTS_DIR / f"monthly_report_{month}.pdf"
    if not pdf_path.exists():
        raise HTTPException(status_code=404, detail=f"PDF report for {month} not found")
    return FileResponse(
        path=str(pdf_path),
        media_type="application/pdf",
        filename=pdf_path.name,
    )
