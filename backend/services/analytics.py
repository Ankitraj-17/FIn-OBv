"""Pandas-based deterministic financial analytics and budget comparison."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pandas as pd

ROOT_DIR = Path(__file__).resolve().parent.parent.parent
BUDGETS_JSON = ROOT_DIR / "data" / "budgets.json"

ALLOWED_CATEGORIES = [
    "Food",
    "Transport",
    "Shopping",
    "Education",
    "Entertainment",
    "Healthcare",
    "Bills",
    "Housing",
    "Others",
]


def load_budgets() -> dict[str, float]:
    if BUDGETS_JSON.exists():
        return json.loads(BUDGETS_JSON.read_text(encoding="utf-8"))
    return {cat: 2000.0 for cat in ALLOWED_CATEGORIES}


def save_budgets(budgets: dict[str, float]) -> dict[str, float]:
    cleaned = {cat: round(float(budgets.get(cat, 2000.0)), 2) for cat in ALLOWED_CATEGORIES}
    BUDGETS_JSON.write_text(json.dumps(cleaned, indent=2) + "\n", encoding="utf-8")
    return cleaned


def compute_dashboard_analytics(df: pd.DataFrame, target_month: str | None = None) -> dict[str, Any]:
    """Compute monthly-scoped KPIs, category breakdowns, budgets, and all-time trends in Pandas."""
    budgets = load_budgets()
    if df.empty:
        return {
            "total_expenses": 0.0,
            "monthly_expenses": 0.0,
            "active_month": target_month or "",
            "transaction_count": 0,
            "monthly_transaction_count": 0,
            "average_expense": 0.0,
            "top_category": "None",
            "top_category_amount": 0.0,
            "top_category_pct": 0.0,
            "category_breakdown": [],
            "daily_spending": [],
            "monthly_trends": [],
            "budget_comparison": [
                {"category": c, "budget": budgets.get(c, 0.0), "actual": 0.0, "remaining": budgets.get(c, 0.0), "over_budget": False}
                for c in ALLOWED_CATEGORIES
            ],
            "unusual_transactions": [],
            "recent_transactions": [],
        }

    work = df.copy()
    work["month"] = work["date"].str.slice(0, 7)
    active_month = target_month or str(work["month"].max())

    # All-time totals & cross-month trends
    total_expenses = round(float(work["amount"].sum()), 2)
    tx_count = int(len(work))
    month_grp = work.groupby("month", as_index=False)["amount"].sum().sort_values("month")
    monthly_trends = [
        {"month": str(r["month"]), "amount": round(float(r["amount"]), 2)}
        for _, r in month_grp.iterrows()
    ]

    # Strictly monthly-scoped metrics for active_month (prevents mixing all-time with monthly budgets)
    month_df = work[work["month"] == active_month].copy()
    monthly_expenses = round(float(month_df["amount"].sum()), 2)
    monthly_tx_count = int(len(month_df))
    monthly_avg = round(monthly_expenses / monthly_tx_count, 2) if monthly_tx_count else 0.0

    cat_grp = (
        month_df.groupby("category", as_index=False)["amount"]
        .sum()
        .sort_values("amount", ascending=False)
    )
    category_breakdown = [
        {
            "category": str(r["category"]),
            "amount": round(float(r["amount"]), 2),
            "percentage": round((float(r["amount"]) / monthly_expenses) * 100, 2) if monthly_expenses > 0 else 0.0,
        }
        for _, r in cat_grp.iterrows()
    ]

    daily_grp = month_df.groupby("date", as_index=False)["amount"].sum().sort_values("date")
    daily_spending = [
        {"date": str(r["date"]), "amount": round(float(r["amount"]), 2)}
        for _, r in daily_grp.iterrows()
    ]

    actual_by_cat = {c["category"]: c["amount"] for c in category_breakdown}
    budget_comparison = []
    for cat in ALLOWED_CATEGORIES:
        b = round(float(budgets.get(cat, 0.0)), 2)
        a = round(float(actual_by_cat.get(cat, 0.0)), 2)
        budget_comparison.append(
            {
                "category": cat,
                "budget": b,
                "actual": a,
                "remaining": round(b - a, 2),
                "over_budget": a > b,
            }
        )

    threshold = monthly_avg * 2.0
    unusual = month_df[month_df["amount"] > threshold].sort_values("amount", ascending=False) if monthly_tx_count else month_df
    unusual_transactions = unusual[["id", "date", "amount", "category", "description"]].to_dict(orient="records")

    recent = work.sort_values(["date", "id"], ascending=[False, False]).head(6)
    recent_transactions = recent[["id", "date", "amount", "category", "description", "payment_method"]].to_dict(
        orient="records"
    )

    top = category_breakdown[0] if category_breakdown else {"category": "None", "amount": 0.0, "percentage": 0.0}
    return {
        "total_expenses": total_expenses,
        "monthly_expenses": monthly_expenses,
        "active_month": active_month,
        "transaction_count": tx_count,
        "monthly_transaction_count": monthly_tx_count,
        "average_expense": monthly_avg,
        "top_category": top["category"],
        "top_category_amount": top["amount"],
        "top_category_pct": top["percentage"],
        "category_breakdown": category_breakdown,
        "daily_spending": daily_spending,
        "monthly_trends": monthly_trends,
        "budget_comparison": budget_comparison,
        "unusual_transactions": unusual_transactions,
        "recent_transactions": recent_transactions,
    }
