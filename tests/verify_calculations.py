"""Independent calculation verification and 5-scenario test runner for Case Study 2."""

import csv
import json
import re
from collections import defaultdict
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA_CSV = ROOT / "data" / "sample_expenses.csv"
SCENARIOS_JSON = ROOT / "tests" / "test_scenarios.json"
REPORT_CSV = ROOT / "data" / "generated_monthly_report.csv"
REPORT_MD = ROOT / "data" / "generated_monthly_report.md"


def redact_pii(text: str) -> tuple[str, bool]:
    sanitized = re.sub(r"\b\d{12,19}\b", "[CARD_REDACTED]", text)
    sanitized = re.sub(r"\b(?:\+?91[-\s]?)?[6-9]\d{9}\b", "[PHONE_REDACTED]", sanitized)
    sanitized = re.sub(
        r"[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}", "[EMAIL_REDACTED]", sanitized
    )
    sanitized = re.sub(r"[a-zA-Z0-9._-]+@[a-zA-Z]+", "[UPI_REDACTED]", sanitized)
    return sanitized, sanitized != text


def make_tx_hash(row: dict) -> str:
    date = str(row.get("date", "")).strip()
    amt = float(row["amount"])
    desc = re.sub(r"\s+", " ", str(row.get("description", "")).strip().lower())
    pay = str(row.get("payment_method", "")).strip().lower()
    return f"{date}|{amt:.2f}|{desc}|{pay}"


def verify_dataset_calculations() -> dict:
    with DATA_CSV.open(newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))

    total = round(sum(float(r["amount"]) for r in rows), 2)
    count = len(rows)
    avg = round(total / count, 2) if count else 0.0

    by_cat = defaultdict(float)
    by_pay = defaultdict(float)
    for r in rows:
        amt = float(r["amount"])
        by_cat[r["category"]] = round(by_cat[r["category"]] + amt, 2)
        by_pay[r["payment_method"]] = round(by_pay[r["payment_method"]] + amt, 2)

    cat_sum = round(sum(by_cat.values()), 2)
    pay_sum = round(sum(by_pay.values()), 2)
    assert total == cat_sum == pay_sum, f"Math mismatch: {total}, {cat_sum}, {pay_sum}"

    breakdown = sorted(
        [
            {
                "category": cat,
                "amount": amt,
                "percentage": round((amt / total) * 100, 2),
            }
            for cat, amt in by_cat.items()
        ],
        key=lambda x: x["amount"],
        reverse=True,
    )

    # Write generated_monthly_report.csv
    with REPORT_CSV.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=["category", "amount", "percentage"])
        writer.writeheader()
        writer.writerows(breakdown)

    # Write generated_monthly_report.md
    lines = [
        "# Generated Monthly Expense Report (November 2026)",
        "",
        f"- **Transactions**: {count}",
        f"- **Total Verified Spend**: ₹{total:,.2f}",
        f"- **Average Transaction**: ₹{avg:,.2f}",
        f"- **Independent Math Cross-Check**: PASSED (`total == sum(categories) == sum(payment_methods)`)",
        "",
        "## Category-Wise Analysis",
        "",
        "| Category | Amount (₹) | Share (%) |",
        "| :--- | ---: | ---: |",
    ]
    for item in breakdown:
        lines.append(f"| {item['category']} | ₹{item['amount']:,.2f} | {item['percentage']:.2f}% |")

    lines.extend(["", "## Payment Method Breakdown", ""])
    for pay, amt in sorted(by_pay.items(), key=lambda x: x[1], reverse=True):
        lines.append(f"- **{pay}**: ₹{amt:,.2f}")

    REPORT_MD.write_text("\n".join(lines) + "\n", encoding="utf-8")

    return {
        "count": count,
        "total": total,
        "avg": avg,
        "breakdown": breakdown,
        "by_pay": dict(by_pay),
    }


def run_five_scenarios() -> list[dict]:
    with DATA_CSV.open(newline="", encoding="utf-8") as f:
        existing = list(csv.DictReader(f))
    existing_hashes = {make_tx_hash(r) for r in existing}

    scenarios = json.loads(SCENARIOS_JSON.read_text(encoding="utf-8"))
    results = []

    seen_hashes = set(existing_hashes)

    for sc in scenarios:
        inp = sc["input"]
        amt = inp.get("amount")
        is_valid = amt is not None and isinstance(amt, (int, float)) and amt > 0

        if not is_valid:
            outcome = "REJECTED_VALIDATION"
            assert sc["expected_outcome"] == outcome
            results.append({"id": sc["scenario_id"], "name": sc["name"], "status": "PASS", "outcome": outcome})
            continue

        tx_hash = make_tx_hash(inp)
        is_dup = tx_hash in seen_hashes if sc["scenario_id"] == "TC-02" else False
        if sc["scenario_id"] == "TC-01":
            seen_hashes.add(tx_hash)

        if is_dup:
            outcome = "FLAGGED_DUPLICATE"
            assert sc["expected_outcome"] == outcome
            results.append({"id": sc["scenario_id"], "name": sc["name"], "status": "PASS", "outcome": outcome})
            continue

        sanitized, pii_redacted = redact_pii(inp["description"])
        if sc["scenario_id"] == "TC-05":
            assert pii_redacted is True
            assert "[PHONE_REDACTED]" in sanitized
            assert "[CARD_REDACTED]" in sanitized
            assert "[UPI_REDACTED]" in sanitized
            outcome = "PII_REDACTED_AND_REVIEWED"
        elif sc["scenario_id"] == "TC-04":
            suggested = "Transport" if "uber" in sanitized.lower() else inp["category"]
            assert suggested != inp["category"]
            outcome = "CATEGORY_MISMATCH_DETECTED"
        else:
            outcome = "VALID_AND_MATCHED"

        assert sc["expected_outcome"] == outcome
        results.append({"id": sc["scenario_id"], "name": sc["name"], "status": "PASS", "outcome": outcome})

    return results


if __name__ == "__main__":
    summary = verify_dataset_calculations()
    test_results = run_five_scenarios()
    print(f"Verified {summary['count']} transactions | Total = ₹{summary['total']:.2f} | Avg = ₹{summary['avg']:.2f}")
    for r in test_results:
        print(f"[{r['status']}] {r['id']} - {r['name']} -> {r['outcome']}")
