"""Core Python + Pandas + Gemini engine for Case Study 2 Expense Assistant."""

from __future__ import annotations

import json
import os
import re
import subprocess
import urllib.error
import urllib.request
from datetime import datetime
from pathlib import Path
from typing import Any

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
EXPENSES_CSV = ROOT / "data" / "sample_expenses.csv"
MONTHLY_REPORT_MD = ROOT / "data" / "generated_monthly_report.md"
MONTHLY_REPORT_PDF = ROOT / "docs" / "CASE_STUDY_2_FINAL_REPORT.pdf"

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


def load_expenses_df() -> pd.DataFrame:
    if not EXPENSES_CSV.exists():
        return pd.DataFrame(columns=["date", "amount", "category", "description", "payment_method"])
    df = pd.read_csv(EXPENSES_CSV)
    df["amount"] = pd.to_numeric(df["amount"], errors="coerce")
    return df


def save_expenses_df(df: pd.DataFrame) -> None:
    df.to_csv(EXPENSES_CSV, index=False)


def redact_pii(text: str) -> tuple[str, bool]:
    sanitized = re.sub(r"\b\d{12,19}\b", "[CARD_REDACTED]", text)
    sanitized = re.sub(r"\b(?:\+?91[-\s]?)?[6-9]\d{9}\b", "[PHONE_REDACTED]", sanitized)
    sanitized = re.sub(r"[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}", "[EMAIL_REDACTED]", sanitized)
    sanitized = re.sub(r"[a-zA-Z0-9._-]+@[a-zA-Z]+", "[UPI_REDACTED]", sanitized)
    return sanitized, sanitized != text


def make_tx_hash(date: str, amount: float, description: str, payment_method: str) -> str:
    norm_desc = re.sub(r"\s+", " ", description.strip().lower())
    return f"{date.strip()}|{amount:.2f}|{norm_desc}|{payment_method.strip().lower()}"


def validate_expense_input(payload: dict[str, Any]) -> tuple[bool, list[str], dict[str, Any]]:
    date = str(payload.get("date") or "").strip()
    amount_raw = payload.get("amount")
    category = str(payload.get("category") or "Other").strip()
    description = str(payload.get("description") or "").strip()
    payment_method = str(payload.get("payment_method") or "UPI").strip()

    errors: list[str] = []
    if not re.match(r"^\d{4}-\d{2}-\d{2}$", date):
        errors.append("Invalid or missing date (expected YYYY-MM-DD)")

    try:
        amount = float(amount_raw) if amount_raw not in (None, "") else float("nan")
    except (TypeError, ValueError):
        amount = float("nan")

    if pd.isna(amount) or amount <= 0:
        errors.append("Missing or invalid amount (must be > 0)")
    if not description:
        errors.append("Missing description")

    sanitized_desc, pii_detected = redact_pii(description)
    tx_hash = make_tx_hash(date, 0.0 if pd.isna(amount) else amount, description, payment_method)

    return (
        len(errors) == 0,
        errors,
        {
            "date": date,
            "amount": None if pd.isna(amount) else round(amount, 2),
            "user_category": category,
            "description": description,
            "sanitized_description": sanitized_desc,
            "pii_detected": pii_detected,
            "payment_method": payment_method,
            "tx_hash": tx_hash,
        },
    )


def check_duplicate(df: pd.DataFrame, tx_hash: str) -> bool:
    if df.empty:
        return False
    for _, row in df.iterrows():
        amt = row.get("amount")
        if pd.isna(amt):
            continue
        row_hash = make_tx_hash(
            str(row.get("date", "")),
            float(amt),
            str(row.get("description", "")),
            str(row.get("payment_method", "")),
        )
        if row_hash == tx_hash:
            return True
    return False


def compute_pandas_summary(df: pd.DataFrame) -> dict[str, Any]:
    valid = df.dropna(subset=["amount"]).copy()
    valid = valid[valid["amount"] > 0]

    total_spend = round(float(valid["amount"].sum()), 2) if not valid.empty else 0.0
    tx_count = int(len(valid))
    avg_spend = round(total_spend / tx_count, 2) if tx_count > 0 else 0.0

    cat_df = (
        valid.groupby("category", as_index=False)["amount"]
        .sum()
        .sort_values("amount", ascending=False)
    )
    category_breakdown = [
        {
            "category": str(r["category"]),
            "amount": round(float(r["amount"]), 2),
            "percentage": round((float(r["amount"]) / total_spend) * 100, 2) if total_spend > 0 else 0.0,
        }
        for _, r in cat_df.iterrows()
    ]

    pay_df = valid.groupby("payment_method", as_index=False)["amount"].sum().sort_values("amount", ascending=False)
    payment_breakdown = [
        {"payment_method": str(r["payment_method"]), "amount": round(float(r["amount"]), 2)}
        for _, r in pay_df.iterrows()
    ]

    daily_df = valid.groupby("date", as_index=False)["amount"].sum().sort_values("date")
    daily_trend = [
        {"date": str(r["date"]), "amount": round(float(r["amount"]), 2)}
        for _, r in daily_df.iterrows()
    ]

    # Independent math verification
    cat_sum = round(sum(c["amount"] for c in category_breakdown), 2)
    math_verified = abs(cat_sum - total_spend) < 0.01

    return {
        "transaction_count": tx_count,
        "total_spend": total_spend,
        "average_transaction": avg_spend,
        "top_category": category_breakdown[0] if category_breakdown else {"category": "None", "amount": 0, "percentage": 0},
        "category_breakdown": category_breakdown,
        "payment_breakdown": payment_breakdown,
        "daily_trend": daily_trend,
        "math_verified": math_verified,
    }


def _call_gemini(system_prompt: str, user_prompt: str, api_key: str | None = None) -> dict[str, Any] | None:
    key = (api_key or os.environ.get("GEMINI_API_KEY") or "").strip()
    if not key:
        return None

    url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent?key={key}"
    body = {
        "system_instruction": {"parts": [{"text": system_prompt}]},
        "contents": [{"role": "user", "parts": [{"text": user_prompt}]}],
        "generationConfig": {"temperature": 0.1, "maxOutputTokens": 2048, "responseMimeType": "application/json"},
    }
    req = urllib.request.Request(
        url,
        data=json.dumps(body).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        text = data["candidates"][0]["content"]["parts"][0]["text"]
        cleaned = re.sub(r"```json|```", "", text).strip()
        match = re.search(r"\{[\s\S]*\}", cleaned)
        return json.loads(match.group(0) if match else cleaned)
    except Exception:
        return None


def ai_classify_expense(clean_tx: dict[str, Any], api_key: str | None = None) -> dict[str, Any]:
    system_prompt = (
        "You are a strict Personal Finance Expense Classifier. Classify the transaction into exactly one of: "
        "[Food, Travel, Shopping, Utilities, Entertainment, Healthcare, Education, Other]. "
        "Compare your classification against user_category. Respond ONLY with valid JSON: "
        '{"suggested_category": string, "category_mismatch": boolean, "confidence": number, '
        '"observation": string, "potential_saving_tip": string}.'
    )
    user_prompt = (
        f"Transaction: date={clean_tx['date']}, amount={clean_tx['amount']}, "
        f"user_category={clean_tx['user_category']}, description=\"{clean_tx['sanitized_description']}\", "
        f"payment_method={clean_tx['payment_method']}"
    )
    ai_res = _call_gemini(system_prompt, user_prompt, api_key)
    if ai_res and ai_res.get("suggested_category") in ALLOWED_CATEGORIES:
        suggested = ai_res["suggested_category"]
        return {
            "suggested_category": suggested,
            "category_mismatch": suggested.lower() != clean_tx["user_category"].lower(),
            "confidence": float(ai_res.get("confidence", 0.9)),
            "observation": str(ai_res.get("observation", "")),
            "potential_saving_tip": str(ai_res.get("potential_saving_tip", "")),
            "source": "gemini",
        }

    # Deterministic keyword fallback when no API key is configured
    desc_low = clean_tx["sanitized_description"].lower()
    keyword_map = {
        "Travel": ["uber", "ola", "auto", "metro", "cab", "bus", "flight", "train", "petrol", "shuttle"],
        "Food": ["swiggy", "zomato", "lunch", "dinner", "coffee", "tea", "grocery", "groceries", "food", "snack"],
        "Shopping": ["amazon", "flipkart", "jacket", "mouse", "shirt", "shoes", "order"],
        "Utilities": ["airtel", "broadband", "electricity", "water", "bill", "wifi", "recharge"],
        "Entertainment": ["movie", "bookmyshow", "netflix", "spotify", "concert"],
        "Healthcare": ["pharmacy", "medicine", "doctor", "hospital", "tablet", "clinic"],
        "Education": ["coursera", "udemy", "book", "e-book", "tuition", "course", "lab"],
    }
    suggested = clean_tx["user_category"]
    for cat, kws in keyword_map.items():
        if any(kw in desc_low for kw in kws):
            suggested = cat
            break
    mismatch = suggested.lower() != clean_tx["user_category"].lower()
    return {
        "suggested_category": suggested,
        "category_mismatch": mismatch,
        "confidence": 0.88,
        "observation": (
            f"Category mismatch: '{clean_tx['sanitized_description']}' fits {suggested} rather than {clean_tx['user_category']}."
            if mismatch
            else f"Category '{suggested}' matches the transaction description."
        ),
        "potential_saving_tip": f"Track {suggested} expenses weekly and set a monthly cap.",
        "source": "deterministic_fallback",
    }


def ai_spending_and_savings(summary: dict[str, Any], api_key: str | None = None) -> dict[str, Any]:
    # Prompt 2: Spending Analysis
    analysis_sys = (
        "You are a Personal Finance Analyst. Analyze the pre-computed, verified expense summary JSON. "
        "Do NOT invent or recalculate numbers. Respond ONLY with valid JSON: "
        '{"spending_patterns": [string], "anomalies_or_risks": [string], "executive_summary": string}.'
    )
    analysis_user = f"Verified Expense Summary JSON: {json.dumps(summary)}"
    analysis_res = _call_gemini(analysis_sys, analysis_user, api_key)

    if not analysis_res:
        top = summary["top_category"]
        analysis_res = {
            "spending_patterns": [
                f"{top['category']} is your highest spend category at ₹{top['amount']:,.2f} ({top['percentage']}%).",
                f"Across {summary['transaction_count']} transactions, average spend is ₹{summary['average_transaction']:,.2f}.",
            ],
            "anomalies_or_risks": [
                f"Monitor high-share categories above 25% ({top['category']})."
            ],
            "executive_summary": (
                f"Total verified spend is ₹{summary['total_spend']:,.2f} across "
                f"{summary['transaction_count']} transactions (avg ₹{summary['average_transaction']:,.2f})."
            ),
        }

    # Prompt 3: Separate Savings Recommendations
    savings_sys = (
        "You are a Personal Finance Savings Advisor. Given the verified category totals and spending analysis, "
        "generate 3 personalised, realistic savings recommendations. Each saving MUST be strictly less than that category's spend. "
        'Respond ONLY with valid JSON: {"personalised_savings_suggestions": [{"action": string, "target_category": string, "estimated_monthly_saving": number}]}.'
    )
    savings_user = f"Summary: {json.dumps(summary)}\nAnalysis: {json.dumps(analysis_res)}"
    savings_res = _call_gemini(savings_sys, savings_user, api_key)

    if not savings_res or not isinstance(savings_res.get("personalised_savings_suggestions"), list):
        suggestions = []
        for c in summary["category_breakdown"][:3]:
            est = round(c["amount"] * 0.2, 2)
            suggestions.append(
                {
                    "action": f"Reduce discretionary {c['category']} spending by 20% via weekly budgeting",
                    "target_category": c["category"],
                    "estimated_monthly_saving": est,
                }
            )
    else:
        suggestions = savings_res["personalised_savings_suggestions"]

    total_savings = round(sum(float(s.get("estimated_monthly_saving", 0)) for s in suggestions), 2)
    return {
        "spending_patterns": analysis_res.get("spending_patterns", []),
        "anomalies_or_risks": analysis_res.get("anomalies_or_risks", []),
        "executive_summary": analysis_res.get("executive_summary", ""),
        "personalised_savings_suggestions": suggestions,
        "estimated_total_monthly_savings": total_savings,
        "savings_within_bounds": total_savings <= summary["total_spend"],
    }


def upsert_expense_row(row_data: dict[str, Any]) -> tuple[pd.DataFrame, str]:
    df = load_expenses_df()
    mask = (df["date"].astype(str) == str(row_data["date"])) & (
        df["description"].astype(str).str.lower().str.strip()
        == str(row_data["description"]).lower().strip()
    )
    if mask.any():
        idx = df.index[mask][0]
        df.loc[idx, "amount"] = float(row_data["amount"])
        df.loc[idx, "category"] = str(row_data["category"])
        df.loc[idx, "payment_method"] = str(row_data["payment_method"])
        action = "UPDATED_EXISTING_ROW"
    else:
        new_row = pd.DataFrame(
            [
                {
                    "date": row_data["date"],
                    "amount": float(row_data["amount"]),
                    "category": row_data["category"],
                    "description": row_data["description"],
                    "payment_method": row_data["payment_method"],
                }
            ]
        )
        df = pd.concat([df, new_row], ignore_index=True)
        action = "APPENDED_NEW_ROW"
    save_expenses_df(df)
    return df, action


def generate_monthly_pdf(report_payload: dict[str, Any]) -> Path:
    lines = [
        "CASE STUDY 2 - MONTHLY EXPENSE & SAVINGS REPORT",
        f"Generated At: {datetime.now().strftime('%Y-%m-%d %H:%M')}",
        "=" * 60,
        f"Transactions: {report_payload['transaction_count']}",
        f"Total Verified Spend: INR {report_payload['total_spend']:,.2f}",
        f"Average Transaction: INR {report_payload['average_transaction']:,.2f}",
        f"Estimated Monthly Savings: INR {report_payload['estimated_total_monthly_savings']:,.2f}",
        "",
        "Executive Summary:",
        report_payload.get("executive_summary", ""),
        "",
        "Category-Wise Breakdown:",
    ]
    for c in report_payload.get("category_breakdown", []):
        lines.append(f"  - {c['category']}: INR {c['amount']:,.2f} ({c['percentage']}%)")

    lines.append("")
    lines.append("Spending Patterns:")
    for p in report_payload.get("spending_patterns", []):
        lines.append(f"  * {p}")

    lines.append("")
    lines.append("Personalised Savings Suggestions:")
    for s in report_payload.get("personalised_savings_suggestions", []):
        lines.append(
            f"  * [{s.get('target_category')}] {s.get('action')} "
            f"(Save INR {s.get('estimated_monthly_saving', 0)})"
        )

    txt_path = ROOT / "data" / "generated_monthly_report.txt"
    pdf_path = ROOT / "data" / "generated_monthly_report.pdf"
    txt_path.write_text("\n".join(lines) + "\n", encoding="utf-8")

    try:
        pdf_bytes = subprocess.check_output(["/usr/sbin/cupsfilter", "-o", "media=A4", str(txt_path)], stderr=subprocess.DEVNULL)
        pdf_path.write_bytes(pdf_bytes)
    except Exception:
        pass
    return pdf_path
