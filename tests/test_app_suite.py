"""Comprehensive test suite verifying all Case Study 2 requirements and bug fixes."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from fastapi.testclient import TestClient

from backend.automation.monthly_scheduler import (
    accept_and_save_monthly_report,
    preview_monthly_report,
)
from backend.main import app
from backend.services.analytics import compute_dashboard_analytics
from backend.services.gemini_service import classify_expense
from backend.services.sheets_service import load_expenses_df

client = TestClient(app)


def run_all_tests() -> None:
    # 1. Test all 5 classification scenarios across v1, v2, v3
    cases = [
        ("TC-01", "2026-12-01", 250.0, "Swiggy lunch bowl", "UPI", "Food"),
        ("TC-02", "2026-12-02", 420.0, "Uber Auto to Campus Gate 2", "UPI", "Transport"),
        ("TC-03", "2026-12-03", 600.0, "Payment to Sharma store", "Cash", "Others"),
        ("TC-04", "2026-11-12", 2499.0, "Winter jacket online order", "Credit Card", "Shopping"),
    ]
    for version in ("v1", "v2", "v3"):
        for cid, dt, amt, desc, pay, expected in cases:
            res = classify_expense(dt, amt, desc, pay, prompt_version=version)
            assert res["suggested_category"] == expected, f"{version} {cid}: {res}"
    print("[PASS] TC-01..TC-04 Classification across v1, v2, v3")

    # 2. Category mismatch flag via /api/expenses/classify
    mismatch_resp = client.post(
        "/api/expenses/classify",
        json={
            "date": "2026-12-02",
            "amount": 420,
            "description": "Uber Auto to Campus Gate 2",
            "payment_method": "UPI",
            "user_category": "Food",
            "prompt_version": "v3",
        },
    )
    assert mismatch_resp.status_code == 200
    assert mismatch_resp.json()["category_mismatch"] is True
    assert mismatch_resp.json()["suggested_category"] == "Transport"
    print("[PASS] Category Mismatch Detection -> Food vs Transport")

    # 3. TC-05 Invalid inputs: missing/null, negative, NaN, invalid payment method, future date
    for bad_payload in [
        {"date": "2026-11-04", "amount": None, "category": "Food", "description": "Tea", "payment_method": "Cash"},
        {"date": "2026-12-03", "amount": -50, "category": "Food", "description": "x", "payment_method": "UPI"},
        {"date": "2026-12-03", "amount": "nan", "category": "Food", "description": "x", "payment_method": "UPI"},
        {"date": "2026-12-03", "amount": 100, "category": "Food", "description": "x", "payment_method": "Crypto"},
        {"date": "2099-01-01", "amount": 100, "category": "Food", "description": "x", "payment_method": "UPI"},
    ]:
        r = client.post("/api/expenses", json=bad_payload)
        assert r.status_code == 400, f"Expected 400 for {bad_payload}, got {r.status_code}"
    print("[PASS] TC-03/05 Missing/Negative/NaN/Future/Payment Validation (HTTP 400)")

    # 4. Duplicate transaction detection (insert -> 200 CREATED, re-submit -> 409 CONFLICT, then cleanup)
    dup_payload = {
        "date": "2026-11-01",
        "amount": 285.00,
        "category": "Food",
        "description": "Swiggy lunch bowl __test_dup__",
        "payment_method": "UPI",
    }
    created_id = None
    try:
        first_resp = client.post("/api/expenses", json=dup_payload)
        assert first_resp.status_code == 200, first_resp.text
        assert first_resp.json()["status"] == "CREATED"
        created_id = first_resp.json()["expense"]["id"]

        dup_resp = client.post("/api/expenses", json=dup_payload)
        assert dup_resp.status_code == 409, dup_resp.text

        # Verify Edit & Delete round-trip on the temporary expense
        upd_resp = client.put(
            f"/api/expenses/{created_id}",
            json={**dup_payload, "amount": 295.00, "description": "Swiggy lunch bowl updated"},
        )
        assert upd_resp.status_code == 200, upd_resp.text
        assert upd_resp.json()["expense"]["amount"] == 295.00
    finally:
        if created_id is not None:
            del_resp = client.delete(f"/api/expenses/{created_id}")
            assert del_resp.status_code == 200, del_resp.text
    print("[PASS] Duplicate Transaction Blocked (HTTP 409) & Edit/Delete Verified")

    # 5. Monthly math consistency (category_breakdown sums to monthly_expenses, not all-time)
    import pandas as pd

    multi_df = pd.DataFrame(
        [
            {"id": 1, "date": "2026-11-01", "amount": 500.0, "category": "Food", "description": "Lunch", "payment_method": "UPI"},
            {"id": 2, "date": "2026-12-01", "amount": 1200.0, "category": "Transport", "description": "Cab", "payment_method": "UPI"},
        ]
    )
    nov_analytics = compute_dashboard_analytics(multi_df, target_month="2026-11")
    cat_sum = round(sum(c["amount"] for c in nov_analytics["category_breakdown"]), 2)
    assert cat_sum == nov_analytics["monthly_expenses"] == 500.0, (cat_sum, nov_analytics["monthly_expenses"])
    assert nov_analytics["monthly_expenses"] < nov_analytics["total_expenses"]
    print(f"[PASS] Monthly Scoping -> 2026-11 = Rs. {cat_sum:,.2f} (All-Time = Rs. {nov_analytics['total_expenses']:,.2f})")

    # 6. Monthly report review gate & duplicate prevention (clean up test report entry if newly created)
    preview = preview_monthly_report(target_month="2026-11", force_manual=True, allow_overwrite=True)
    assert preview["status"] == "PENDING_REVIEW"
    assert preview["mode"] == "On-Demand"
    saved = accept_and_save_monthly_report("2026-11", preview["insights"], mode=preview["mode"], allow_overwrite=True)
    assert saved["status"] == "GENERATED"
    assert Path(saved["pdf_path"]).exists()

    dup_report = preview_monthly_report(target_month="2026-11", force_manual=True, allow_overwrite=False)
    assert dup_report["status"] == "SKIPPED_DUPLICATE_REPORT"
    print("[PASS] Monthly Report Review Gate, PDF Generation & Duplicate Prevention")

    # 7. AI Insights endpoint, empty-expense handling, and transparent AI source labeling
    from backend.services.gemini_service import analyze_spending_and_savings

    empty_summary = compute_dashboard_analytics(pd.DataFrame(columns=["id", "date", "amount", "category", "description", "payment_method"]))
    empty_insights = analyze_spending_and_savings(empty_summary)
    assert empty_insights["ai_source"] == "Rule-Based Analysis"
    assert empty_insights["is_gemini"] is False

    insights_resp = client.post("/api/reports/insights", json={})
    assert insights_resp.status_code == 200, insights_resp.text
    ins_data = insights_resp.json()["insights"]
    assert ins_data["ai_source"] in ("Gemini AI Analysis", "Rule-Based Analysis")
    assert isinstance(ins_data["is_gemini"], bool)
    print(f"[PASS] AI Insights & Source Labeling ({ins_data['ai_source']})")


if __name__ == "__main__":
    run_all_tests()
