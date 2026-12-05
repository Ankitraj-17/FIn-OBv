"""Google Gemini AI integration using externalized prompt templates."""

from __future__ import annotations

import concurrent.futures
import json
import os
import re
import ssl
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

from dotenv import load_dotenv

from backend.services.analytics import ALLOWED_CATEGORIES

ROOT_DIR = Path(__file__).resolve().parent.parent.parent
PROMPTS_DIR = ROOT_DIR / "prompts"
load_dotenv(ROOT_DIR / ".env")

KEYWORD_MAP = {
    "Food": ["swiggy", "zomato", "lunch", "dinner", "breakfast", "coffee", "tea", "groceries", "milk", "cafeteria", "thali", "juice"],
    "Transport": ["uber", "ola", "auto", "metro", "bus", "cab", "flight", "train", "petrol", "fuel", "shuttle"],
    "Shopping": ["amazon", "flipkart", "myntra", "jacket", "mouse", "cable", "shoes", "clothes", "laptop", "watch"],
    "Education": ["coursera", "udemy", "book", "e-book", "tuition", "exam", "lab", "course", "college"],
    "Entertainment": ["bookmyshow", "movie", "netflix", "spotify", "concert", "game"],
    "Healthcare": ["pharmacy", "medicine", "doctor", "hospital", "clinic", "vitamin", "tablet"],
    "Bills": ["airtel", "jio", "broadband", "wifi", "electricity", "water", "gas", "bill", "recharge"],
    "Housing": ["rent", "hostel", "pg", "maintenance", "deposit", "apartment"],
}


def redact_pii(text: str) -> tuple[str, bool]:
    sanitized = re.sub(r"\b\d{12,19}\b", "[CARD_REDACTED]", text)
    sanitized = re.sub(r"\b(?:\+?91[-\s]?)?[6-9]\d{9}\b", "[PHONE_REDACTED]", sanitized)
    sanitized = re.sub(r"[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}", "[EMAIL_REDACTED]", sanitized)
    sanitized = re.sub(r"[a-zA-Z0-9._-]+@[a-zA-Z]+", "[UPI_REDACTED]", sanitized)
    return sanitized, sanitized != text


def _load_prompt(filename: str) -> str:
    return (PROMPTS_DIR / filename).read_text(encoding="utf-8")


def _call_gemini_with_status(prompt: str, api_key: str | None = None) -> tuple[str | None, str | None]:
    """Call Gemini REST API and return (response_text, error_reason)."""
    key = (api_key or os.environ.get("GEMINI_API_KEY", "")).strip()
    if not key:
        return None, "GEMINI_API_KEY is not configured in .env."
    models = ["gemini-3.5-flash-lite", "gemini-3-flash-preview", "gemini-3.1-flash-lite-preview"]
    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {
            "temperature": 0.15,
            "maxOutputTokens": 2048,
        },
    }
    data = json.dumps(payload).encode("utf-8")
    try:
        import certifi
        ssl_ctx = ssl.create_default_context(cafile=certifi.where())
    except ImportError:
        ca_bundle = next(
            (p for p in ("/etc/ssl/cert.pem", "/opt/homebrew/etc/openssl@3/cert.pem") if os.path.exists(p)),
            None,
        )
        ssl_ctx = ssl.create_default_context(cafile=ca_bundle) if ca_bundle else ssl.create_default_context()
    last_error = "Gemini API request failed."
    for model in models:
        url = (
            "https://generativelanguage.googleapis.com/v1beta/models/"
            f"{model}:generateContent?key={key}"
        )
        req = urllib.request.Request(
            url,
            data=data,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=25, context=ssl_ctx) as resp:
                body = json.loads(resp.read().decode("utf-8"))
            return body["candidates"][0]["content"]["parts"][0]["text"], None
        except urllib.error.HTTPError as err:
            err_body = err.read().decode("utf-8", errors="replace")
            print(f"[Gemini {model}] HTTP {err.code}: {err_body[:200]}")
            if err.code == 429:
                last_error = "Gemini API quota exceeded (HTTP 429)."
            elif "429" not in last_error:
                last_error = f"Gemini API returned HTTP {err.code}."
            if err.code in (401, 403):
                return None, f"Gemini API authentication error (HTTP {err.code})."
        except Exception as err:
            print(f"[Gemini {model}] Error: {err}")
            last_error = f"Gemini API connection error: {err}"
    return None, last_error


def _call_gemini(prompt: str, api_key: str | None = None) -> str | None:
    text, _ = _call_gemini_with_status(prompt, api_key)
    return text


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


def classify_expense(
    date: str,
    amount: float,
    description: str,
    payment_method: str,
    prompt_version: str = "v3",
    api_key: str | None = None,
) -> dict[str, Any]:
    """Classify an expense using v1/v2/v3 prompt templates (fallback confidence is heuristic, not a model probability)."""
    sanitized_desc, pii_redacted = redact_pii(description)
    tx_text = f'date={date}, amount={amount:.2f}, description="{sanitized_desc}", payment_method={payment_method}'
    prompt_map = {
        "v1": "classification_v1_basic.txt",
        "v2": "classification_v2_fewshot.txt",
        "v3": "classification_v3_structured.txt",
    }
    prompt_file = prompt_map.get(prompt_version, "classification_v3_structured.txt")
    prompt = _load_prompt(prompt_file).replace("{transaction_text}", tx_text)

    raw_text, err_reason = _call_gemini_with_status(prompt, api_key)
    parsed = _extract_json(raw_text)
    if parsed and parsed.get("suggested_category") in ALLOWED_CATEGORIES:
        return {
            "suggested_category": parsed["suggested_category"],
            "confidence": float(parsed.get("confidence", 0.9)),
            "reason": str(parsed.get("reason", "Classified via Gemini API.")),
            "prompt_version": prompt_version,
            "pii_redacted": pii_redacted,
            "sanitized_description": sanitized_desc,
            "source": "Gemini AI Analysis",
        }

    lower = sanitized_desc.lower()
    suggested = "Others"
    for cat, kws in KEYWORD_MAP.items():
        if any(k in lower for k in kws):
            suggested = cat
            break
    confidence = 0.9 if suggested != "Others" else 0.55
    reason = (
        f"Matched '{suggested}' expense keywords in description."
        if suggested != "Others"
        else "Description is generic or ambiguous; defaulted to Others."
    )
    return {
        "suggested_category": suggested,
        "confidence": confidence,
        "reason": reason,
        "prompt_version": prompt_version,
        "pii_redacted": pii_redacted,
        "sanitized_description": sanitized_desc,
        "source": "Rule-Based Analysis",
        "fallback_reason": err_reason or "Gemini response could not be parsed as valid JSON.",
    }


def analyze_spending_and_savings(summary: dict[str, Any], api_key: str | None = None) -> dict[str, Any]:
    """Run Prompt 2 (Spending Pattern Analysis) and Prompt 3 (Savings Recommendation) on verified Pandas data."""
    if summary.get("transaction_count", 0) == 0 or summary.get("monthly_transaction_count", 0) == 0:
        return {
            "spending_patterns": ["No expenses recorded for the selected period yet."],
            "high_spending_categories": [],
            "unusual_spending": ["None detected"],
            "monthly_summary": "No expense records available yet. Add expenses to generate AI financial analysis.",
            "saving_suggestions": [],
            "ai_source": "Rule-Based Analysis",
            "is_gemini": False,
            "ai_notice": "No expense data available to send to Gemini.",
            "disclaimer": "AI suggestions are informational only and not guaranteed financial outcomes.",
        }

    compact_summary = {
        "total_expenses": summary["total_expenses"],
        "monthly_expenses": summary["monthly_expenses"],
        "active_month": summary["active_month"],
        "transaction_count": summary["transaction_count"],
        "monthly_transaction_count": summary.get("monthly_transaction_count", summary["transaction_count"]),
        "average_expense": summary["average_expense"],
        "top_category": summary["top_category"],
        "top_category_amount": summary["top_category_amount"],
        "top_category_pct": summary["top_category_pct"],
        "category_breakdown": summary["category_breakdown"],
        "budget_comparison": summary["budget_comparison"],
        "monthly_trends": summary.get("monthly_trends", []),
        "unusual_transactions": summary["unusual_transactions"],
    }

    p2 = _load_prompt("spending_analysis_prompt.txt").replace("{summary_json}", json.dumps(compact_summary))
    p3 = _load_prompt("savings_recommendation_prompt.txt").replace(
        "{context_json}", json.dumps({"category_breakdown": summary["category_breakdown"], "budget_comparison": summary["budget_comparison"]})
    )
    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
        f2 = pool.submit(_call_gemini_with_status, p2, api_key)
        f3 = pool.submit(_call_gemini_with_status, p3, api_key)
        raw_p2, err_p2 = f2.result()
        raw_p3, err_p3 = f3.result()

    analysis = _extract_json(raw_p2)
    ai_used = analysis is not None
    if not analysis:
        high_cats = [
            f"{c['category']} (Rs. {c['amount']:,.2f}, {c['percentage']}%)"
            for c in summary["category_breakdown"][:2]
        ]
        unusual_list = [
            f"Rs. {u['amount']:,.2f} on {u['description']} ({u['date']})"
            for u in summary["unusual_transactions"]
        ] or ["None detected"]
        analysis = {
            "spending_patterns": [
                f"{summary['top_category']} leads spending at Rs. {summary['top_category_amount']:,.2f} ({summary['top_category_pct']}%).",
                f"Average transaction size is Rs. {summary['average_expense']:,.2f} across {summary.get('monthly_transaction_count', summary['transaction_count'])} monthly entries.",
            ],
            "high_spending_categories": high_cats,
            "unusual_spending": unusual_list,
            "monthly_summary": (
                f"Verified monthly spend is Rs. {summary['monthly_expenses']:,.2f} across "
                f"{summary.get('monthly_transaction_count', summary['transaction_count'])} transactions "
                f"(Top category: {summary['top_category']})."
            ),
        }

    savings = _extract_json(raw_p3)
    if not savings or not isinstance(savings.get("saving_suggestions"), list):
        suggestions = [
            {
                "target_category": c["category"],
                "action": f"Cap discretionary {c['category']} expenses by 15% next month using weekly limits.",
                "estimated_monthly_saving": round(c["amount"] * 0.15, 2),
            }
            for c in summary["category_breakdown"][:3]
        ]
    else:
        suggestions = savings["saving_suggestions"]

    fallback_reason = err_p2 or err_p3
    ai_notice = None if ai_used else f"{fallback_reason or 'Gemini API unavailable.'} Showing rule-based analysis."

    return {
        "spending_patterns": analysis.get("spending_patterns", []),
        "high_spending_categories": analysis.get("high_spending_categories", []),
        "unusual_spending": analysis.get("unusual_spending", []),
        "monthly_summary": str(analysis.get("monthly_summary", "")),
        "saving_suggestions": suggestions,
        "ai_source": "Gemini AI Analysis" if ai_used else "Rule-Based Analysis",
        "is_gemini": ai_used,
        "ai_notice": ai_notice,
        "disclaimer": "AI suggestions are informational only and not guaranteed financial outcomes.",
    }
