"""API routes for Expense Management and Gemini Classification."""

from __future__ import annotations

import math
import re
from datetime import date as dt_date
from typing import Any

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel

from backend.services.analytics import ALLOWED_CATEGORIES, compute_dashboard_analytics
from backend.services.gemini_service import classify_expense, redact_pii
from backend.services.sheets_service import (
    add_expense_record,
    delete_expense_record,
    is_duplicate_expense,
    load_expenses_df,
    update_expense_record,
)

router = APIRouter(prefix="/api/expenses", tags=["Expenses"])

ALLOWED_PAYMENT_METHODS = ["UPI", "Credit Card", "Debit Card", "Cash", "Net Banking"]


class ClassifyRequest(BaseModel):
    date: str
    amount: Any
    description: str
    payment_method: str = "UPI"
    user_category: str | None = None
    prompt_version: str = "v3"
    gemini_api_key: str | None = None


class ExpensePayload(BaseModel):
    date: str
    amount: Any
    category: str
    description: str
    payment_method: str


def _validate_payload(payload: ExpensePayload) -> tuple[str, float, str, str, str]:
    date_s = str(payload.date or "").strip()
    if not re.match(r"^\d{4}-\d{2}-\d{2}$", date_s):
        raise HTTPException(status_code=400, detail="Invalid date format (expected YYYY-MM-DD)")
    try:
        parsed_date = dt_date.fromisoformat(date_s)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid calendar date")
    if parsed_date > dt_date.today():
        raise HTTPException(status_code=400, detail="Expense date cannot be in the future")

    try:
        amt = float(payload.amount)
        if not math.isfinite(amt) or amt <= 0:
            raise ValueError
    except (TypeError, ValueError):
        raise HTTPException(status_code=400, detail="Amount must be a finite number greater than 0")

    cat = str(payload.category or "").strip()
    if cat not in ALLOWED_CATEGORIES:
        raise HTTPException(status_code=400, detail=f"Category must be one of {ALLOWED_CATEGORIES}")

    desc = str(payload.description or "").strip()
    if not desc:
        raise HTTPException(status_code=400, detail="Description is required")

    pay = str(payload.payment_method or "").strip()
    if pay not in ALLOWED_PAYMENT_METHODS:
        raise HTTPException(status_code=400, detail=f"Payment method must be one of {ALLOWED_PAYMENT_METHODS}")

    sanitized_desc, _ = redact_pii(desc)
    return date_s, round(amt, 2), cat, sanitized_desc, pay


@router.get("")
def list_expenses(
    category: str | None = Query(default=None),
    start_date: str | None = Query(default=None),
    end_date: str | None = Query(default=None),
) -> dict[str, Any]:
    df = load_expenses_df()
    analytics = compute_dashboard_analytics(df)

    filtered = df.copy()
    if category and category != "All":
        filtered = filtered[filtered["category"] == category]
    if start_date:
        filtered = filtered[filtered["date"] >= start_date]
    if end_date:
        filtered = filtered[filtered["date"] <= end_date]

    records = filtered.sort_values(["date", "id"], ascending=[False, False]).to_dict(orient="records")
    return {
        "expenses": records,
        "analytics": analytics,
        "categories": ALLOWED_CATEGORIES,
        "payment_methods": ALLOWED_PAYMENT_METHODS,
    }


@router.post("/classify")
def classify(req: ClassifyRequest) -> dict[str, Any]:
    try:
        amt = float(req.amount)
        if not math.isfinite(amt) or amt <= 0:
            raise ValueError
    except (TypeError, ValueError):
        raise HTTPException(status_code=400, detail="Amount must be a finite positive number")
    if not str(req.description or "").strip():
        raise HTTPException(status_code=400, detail="Description is required for classification")

    result = classify_expense(
        date=req.date,
        amount=amt,
        description=req.description,
        payment_method=req.payment_method,
        prompt_version=req.prompt_version,
        api_key=req.gemini_api_key,
    )
    user_cat = str(req.user_category or "").strip()
    result["user_category"] = user_cat or None
    result["category_mismatch"] = bool(user_cat and user_cat != result["suggested_category"])
    return result


@router.post("")
def create_expense(payload: ExpensePayload) -> dict[str, Any]:
    date_s, amt, cat, desc, pay = _validate_payload(payload)
    df = load_expenses_df()
    if is_duplicate_expense(df, date_s, amt, desc, pay):
        raise HTTPException(
            status_code=409,
            detail=f"Duplicate transaction detected for {date_s} (₹{amt:.2f} - {desc}).",
        )
    record, synced, sync_error = add_expense_record(date_s, amt, cat, desc, pay)
    return {
        "status": "CREATED",
        "expense": record,
        "google_sheets_synced": synced,
        "sync_error": sync_error,
    }


@router.put("/{expense_id}")
def edit_expense(expense_id: int, payload: ExpensePayload) -> dict[str, Any]:
    date_s, amt, cat, desc, pay = _validate_payload(payload)
    updated, synced, sync_error = update_expense_record(expense_id, date_s, amt, cat, desc, pay)
    if updated is None:
        raise HTTPException(status_code=404, detail="Expense not found")
    return {
        "status": "UPDATED",
        "expense": updated,
        "google_sheets_synced": synced,
        "sync_error": sync_error,
    }


@router.delete("/{expense_id}")
def remove_expense(expense_id: int) -> dict[str, Any]:
    deleted, synced, sync_error = delete_expense_record(expense_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Expense not found")
    return {
        "status": "DELETED",
        "id": expense_id,
        "google_sheets_synced": synced,
        "sync_error": sync_error,
    }
