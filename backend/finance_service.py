"""Core Personal Finance & Expense Analysis service using Pandas, Responsible AI, and Gemini."""

from __future__ import annotations

import json
import os
import re
import subprocess
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

import pandas as pd

ROOT_DIR = Path(__file__).resolve().parent.parent
DATA_CSV = ROOT_DIR / "data" / "sample_expenses.csv"
MONTHLY_REPORT_CSV = ROOT_DIR / "data" / "generated_monthly_report.csv"
MONTHLY_REPORT_MD = ROOT_DIR / "data" / "generated_monthly_report.md"
REPORT_PDF = ROOT_DIR / "docs" / "CASE_STUDY_2_FINAL_REPORT.pdf"
SCENARIOS_JSON = ROOT_DIR / "tests" / "test_scenarios.json"

ALLOWED_CATEGORIES = [
    "Food",
    "Travel",
    "Shopping",
    "Utilities",
    "Entertainment",
    "Healthcare",
    "Education",
    "Other",
]

KEYWORD_CATEGORY_MAP = {
    "Travel": ["uber", "ola", "auto", "metro", "bus", "cab", "flight", "train", "petrol", "fuel", "shuttle"],
    "Food": ["swiggy", "zomato", "lunch", "dinner", "breakfast", "coffee", "tea", "groceries", "milk", "cafeteria", "restaurant"],
    "Shopping": ["amazon", "flipkart", "myntra", "jacket", "mouse", "cable", "shoes", "clothes", "order"],
    "Utilities": ["airtel", "jio", "broadband", "wifi", "electricity", "water", "gas", "bill", "recharge"],
    "Entertainment": ["bookmyshow", "movie", "netflix", "spotify", "concert", "game"],
    "Healthcare": ["pharmacy", "medicine", "doctor", "hospital", "clinic", "vitamin", "tablet"],
    "Education": ["coursera", "udemy", "book", "e-book", "tuition", "exam", "lab", "course"],
}


def redact_pii(text: str) -> tuple[str, bool]:
    """Mask card numbers, phone numbers, emails, and UPI IDs before LLM calls."""
    sanitized = re.sub(r"\b\d{12,19}\b", "[CARD_REDACTED]", text)
    sanitized = re.sub(r"\b(?:\+?91[-\s]?)?[6-9]\d{9}\b", "[PHONE_REDACTED]", sanitized)
    sanitized = re.sub(r"[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}", "[EMAIL_REDACTED]", sanitized)
    sanitized = re.sub(r"[a-zA-Z0-9._-]+@[a-zA-Z]+", "[UPI_REDACTED]", sanitized)
    return sanitized, sanitized != text


def make_tx_hash(date: str, amount: float, description: str, payment_method: str) -> str:
    norm_desc = re.sub(r"\s+", " ", description.strip().lower())
    return f"{date.strip()}|{amount:.2f}|{norm_desc}|{payment_method.strip().lower()}"


def load_expenses_df() -> pd.DataFrame:
    if not DATA_CSV.exists():
        return pd.DataFrame(columns=["date", "amount", "category", "description", "payment_method"])
    df = pd.read_csv(DATA_CSV)
    df["amount"] = pd.to_numeric(df["amount"], errors="coerce").fillna(0.0)
    df["date"] = df["date"].astype(str).str.strip()
    df["category"] = df["category"].astype(str).str.strip()
    df["description"] = df["description"].astype(str).str.strip()
    df["payment_method"] = df["payment_method"].astype(str).str.strip()
    return df


def save_expenses_df(df: pd.DataFrame) -> None:
    cols = ["date", "amount", "category", "description", "payment_method"]
    df[cols].to_csv(DATA_CSV, index=False)


def compute_pandas_summary(df: pd.DataFrame) -> dict[str, Any]:
    """Deterministic financial calculations via Pandas (never delegated to LLM)."""
    if df.empty:
        return {
            "transaction_count": 0,
            "total_spend": 0.0,
            "average_transaction": 0.0,
            "top_category": "None",
            "top_category_amount": 0.0,
            "top_category_pct": 0.0,
            "category_breakdown": [],
            "payment_method_breakdown": [],
            "daily_trend": [],
        }

    total_spend = round(float(df["amount"].sum()), 2)
    tx_count = int(len(df))
    avg_spend = round(total_spend / tx_count, 2) if tx_count else 0.0

    cat_grp = (
        df.groupby("category", as_index=False)["amount"]
        .sum()
        .sort_values("amount", ascending=False)
    )
    category_breakdown = [
        {
            "category": str(row["category"]),
            "amount": round(float(row["amount"]), 2),
            "percentage": round((float(row["amount"]) / total_spend) * 100, 2) if total_spend > 0 else 0.0,
        }
        for _, row in cat_grp.iterrows()
    ]

    pay_grp = (
        df.groupby("payment_method", as_index=False)["amount"]
        .sum()
        .sort_values("amount", ascending=False)
    )
    payment_method_breakdown = [
        {"payment_method": str(row["payment_method"]), "amount": round(float(row["amount"]), 2)}
        for _, row in pay_grp.iterrows()
    ]

    day_grp = df.groupby("date", as_index=False)["amount"].sum().sort_values("date")
    daily_trend = [
        {"date": str(row["date"]), "amount": round(float(row["amount"]), 2)}
        for _, row in day_grp.iterrows()
    ]

    top = category_breakdown[0] if category_breakdown else {"category": "None", "amount": 0.0, "percentage": 0.0}
    return {
        "transaction_count": tx_count,
        "total_spend": total_spend,
        "average_transaction": avg_spend,
        "top_category": top["category"],
        "top_category_amount": top["amount"],
        "top_category_pct": top["percentage"],
        "category_breakdown": category_breakdown,
        "payment_method_breakdown": payment_method_breakdown,
        "daily_trend": daily_trend,
    }


def _call_gemini(prompt: str, api_key: str | None) -> str | None:
    key = (api_key or os.environ.get("GEMINI_API_KEY", "")).strip()
    if not key:
        return None
    url = (
        "https://generativelanguage.googleapis.com/v1beta/models/"
        f"gemini-2.5-flash:generateContent?key={key}"
    )
    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"temperature": 0.15, "maxOutputTokens": 2048},
    }
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            body = json.loads(resp.read().decode("utf-8"))
        return body["candidates"][0]["content"]["parts"][0]["text"]
    except (urllib.error.URLError, KeyError, IndexError, TimeoutError, ValueError):
        return None


def _extract_json(text: str | None) -> dict[str, Any] | None:
    if not text:
        return None
    cleaned = re.sub(r"```json|```", "", text).strip()
    match = re.search(r"\{[\s\S]*\}", cleaned)
    if not match:
        return None
    try:
        return json.loads(match.group(0))
    except json.JSONDecodeError:
        return None


def heuristic_classify(description: str, user_category: str) -> str:
    lower = description.lower()
    for cat, keywords in KEYWORD_CATEGORY_MAP.items():
        if any(kw in lower for kw in keywords):
            return cat
    return user_category if user_category in ALLOWED_CATEGORIES else "Other"


def validate_and_preview_expense(
    date: str,
    amount: Any,
    category: str,
    description: str,
    payment_method: str,
    prompt_version: str = "v3",
    api_key: str | None = None,
) -> dict[str, Any]:
    """Validate input, check duplicates, redact PII, and classify via Gemini (or fallback)."""
    errors: list[str] = []
    date_s = str(date or "").strip()
    if not re.match(r"^\d{4}-\d{2}-\d{2}$", date_s):
        errors.append("Invalid or missing date (expected YYYY-MM-DD)")

    try:
        amt = float(amount)
        if amt <= 0 or pd.isna(amt):
            errors.append("Missing or invalid amount (must be > 0)")
    except (TypeError, ValueError):
        amt = 0.0
        errors.append("Missing or invalid amount (must be > 0)")

    desc_s = str(description or "").strip()
    if not desc_s:
        errors.append("Missing description")

    user_cat = str(category or "Other").strip()
    pay_s = str(payment_method or "UPI").strip()

    if errors:
        return {"is_valid": False, "validation_errors": errors, "is_duplicate": False}

    sanitized_desc, pii_redacted = redact_pii(desc_s)
    tx_hash = make_tx_hash(date_s, amt, desc_s, pay_s)

    df = load_expenses_df()
    existing_hashes = {
        make_tx_hash(r["date"], float(r["amount"]), r["description"], r["payment_method"])
        for _, r in df.iterrows()
    }
    if tx_hash in existing_hashes:
        return {
            "is_valid": True,
            "is_duplicate": True,
            "message": f"Duplicate transaction detected for {date_s} (₹{amt:.2f} - {desc_s}).",
            "tx_hash": tx_hash,
        }

    # Prompt v3 (structured JSON) sent to Gemini when key is available
    prompt = (
        "You are a strict Personal Finance Expense Classifier. Classify into one of: "
        f"{ALLOWED_CATEGORIES}. Compare against user_category={user_cat}. "
        'Respond ONLY with JSON: {"suggested_category": str, "category_mismatch": bool, '
        '"confidence": float, "observation": str, "potential_saving_tip": str}.\n'
        f'Transaction ({prompt_version}): date={date_s}, amount={amt:.2f}, '
        f'user_category={user_cat}, description="{sanitized_desc}", payment_method={pay_s}'
    )
    ai_raw = _call_gemini(prompt, api_key)
    parsed = _extract_json(ai_raw)

    if parsed and parsed.get("suggested_category") in ALLOWED_CATEGORIES:
        suggested = parsed["suggested_category"]
        observation = str(parsed.get("observation", ""))
        tip = str(parsed.get("potential_saving_tip", ""))
        confidence = float(parsed.get("confidence", 0.9))
        ai_source = "Gemini API"
    else:
        suggested = heuristic_classify(sanitized_desc, user_cat)
        mismatch_note = (
            f"Category mismatch: '{sanitized_desc}' looks like {suggested} rather than {user_cat}."
            if suggested != user_cat
            else f"Description matches '{suggested}' category."
        )
        observation = mismatch_note
        tip = f"Track {suggested} expenses weekly to spot recurring discretionary spend."
        confidence = 0.88
        ai_source = "Deterministic Fallback (no Gemini key)"

    return {
        "is_valid": True,
        "is_duplicate": False,
        "date": date_s,
        "amount": round(amt, 2),
        "user_category": user_cat,
        "suggested_category": suggested,
        "category_mismatch": suggested != user_cat,
        "description": desc_s,
        "sanitized_description": sanitized_desc,
        "pii_redacted": pii_redacted,
        "payment_method": pay_s,
        "confidence": confidence,
        "ai_observation": observation,
        "ai_saving_tip": tip,
        "ai_source": ai_source,
        "tx_hash": tx_hash,
    }


def generate_monthly_insights(api_key: str | None = None) -> dict[str, Any]:
    """Run Pandas deterministic summary + separate Gemini Spending Analysis & Savings prompts."""
    df = load_expenses_df()
    summary = compute_pandas_summary(df)

    # Separate Prompt 2: Spending Analysis
    analysis_prompt = (
        "You are a Personal Finance Analyst. Analyze this pre-computed verified JSON. "
        "Do NOT recalculate numbers. Respond ONLY with JSON: "
        '{"spending_patterns": [str], "anomalies_or_risks": [str], "executive_summary": str}.\n'
        f"Summary: {json.dumps(summary)}"
    )
    analysis_parsed = _extract_json(_call_gemini(analysis_prompt, api_key))

    if not analysis_parsed:
        top_cat = summary["top_category"]
        top_amt = summary["top_category_amount"]
        top_pct = summary["top_category_pct"]
        analysis_parsed = {
            "spending_patterns": [
                f"{top_cat} is the highest spend category at ₹{top_amt:,.2f} ({top_pct}% of total).",
                f"Across {summary['transaction_count']} transactions, average spend is ₹{summary['average_transaction']:,.2f}.",
            ],
            "anomalies_or_risks": [
                "Monitor high-ticket discretionary purchases above 20% of monthly total."
            ],
            "executive_summary": (
                f"Total verified spend is ₹{summary['total_spend']:,.2f} across "
                f"{summary['transaction_count']} transactions (Top: {top_cat} at {top_pct}%)."
            ),
        }

    # Separate Prompt 3: Savings Recommendations
    savings_prompt = (
        "You are a Personal Finance Savings Advisor. Given the verified category totals, "
        "suggest 3 realistic savings actions where each saving is less than its category spend. "
        'Respond ONLY with JSON: {"personalised_savings_suggestions": '
        '[{"action": str, "target_category": str, "estimated_monthly_saving": number}]}.\n'
        f"Category Breakdown: {json.dumps(summary['category_breakdown'])}"
    )
    savings_parsed = _extract_json(_call_gemini(savings_prompt, api_key))

    if not savings_parsed or not isinstance(savings_parsed.get("personalised_savings_suggestions"), list):
        suggestions = []
        for item in summary["category_breakdown"][:3]:
            est = round(item["amount"] * 0.2, 2)
            suggestions.append(
                {
                    "action": f"Reduce discretionary {item['category']} spend by 20% via weekly budgeting",
                    "target_category": item["category"],
                    "estimated_monthly_saving": est,
                }
            )
    else:
        suggestions = savings_parsed["personalised_savings_suggestions"]

    total_savings = round(sum(float(s.get("estimated_monthly_saving", 0)) for s in suggestions), 2)
    math_verified = total_savings <= summary["total_spend"]

    return {
        "summary": summary,
        "spending_patterns": analysis_parsed.get("spending_patterns", []),
        "anomalies_or_risks": analysis_parsed.get("anomalies_or_risks", []),
        "executive_summary": str(analysis_parsed.get("executive_summary", "")),
        "personalised_savings_suggestions": suggestions,
        "estimated_total_monthly_savings": total_savings,
        "math_verification_passed": math_verified,
    }


def persist_monthly_report(report_data: dict[str, Any]) -> str:
    """Save accepted monthly report to CSV/Markdown and regenerate PDF."""
    summary = report_data["summary"]
    breakdown_df = pd.DataFrame(summary["category_breakdown"])
    if not breakdown_df.empty:
        breakdown_df.to_csv(MONTHLY_REPORT_CSV, index=False)

    lines = [
        "# Generated Monthly Expense Report",
        "",
        f"- **Transactions**: {summary['transaction_count']}",
        f"- **Total Verified Spend**: ₹{summary['total_spend']:,.2f}",
        f"- **Average Transaction**: ₹{summary['average_transaction']:,.2f}",
        f"- **Estimated Monthly Savings**: ₹{report_data['estimated_total_monthly_savings']:,.2f}",
        f"- **Independent Math Verification**: {'PASSED' if report_data['math_verification_passed'] else 'FAILED'}",
        "",
        "## Executive Summary",
        report_data["executive_summary"],
        "",
        "## Category-Wise Analysis",
        "| Category | Amount (₹) | Share (%) |",
        "| :--- | ---: | ---: |",
    ]
    for c in summary["category_breakdown"]:
        lines.append(f"| {c['category']} | ₹{c['amount']:,.2f} | {c['percentage']:.2f}% |")

    lines.extend(["", "## Personalised Savings Suggestions"])
    for s in report_data["personalised_savings_suggestions"]:
        lines.append(
            f"- **[{s.get('target_category', 'General')}]** {s.get('action')} "
            f"(Est. Save: ₹{float(s.get('estimated_monthly_saving', 0)):,.2f})"
        )

    MONTHLY_REPORT_MD.write_text("\n".join(lines) + "\n", encoding="utf-8")

    # Regenerate PDF if cupsfilter is available
    if Path("/usr/sbin/cupsfilter").exists() and (ROOT_DIR / "docs" / "CASE_STUDY_2_FINAL_REPORT.md").exists():
        pdf_bytes = subprocess.check_output(
            ["/usr/sbin/cupsfilter", "-o", "media=A4", str(ROOT_DIR / "docs" / "CASE_STUDY_2_FINAL_REPORT.md")]
        )
        REPORT_PDF.write_bytes(pdf_bytes)

    return str(MONTHLY_REPORT_MD)
