# Five Test Cases and Verification Report

**Student Name:** Ankitraj Jha  
**Roll Number:** 150096725050  
**Course:** AI and Prompt Engineering (Semester II) — B.Tech CSE 2025–29  
**Institution:** ITM Skills University — School of Future Tech  

---

## 1. Purpose and Scope
This report documents the automated validation, calculation verification, and five required functional test scenarios for the **AI-Based Personal Finance and Expense Analysis Assistant**. All tests are implemented in Python (`tests/test_app_suite.py` and `tests/verify_calculations.py`) using FastAPI's `TestClient` and scenario definitions in `tests/test_scenarios.json`.

All test cases adhere to the nine standardized application categories:
`Food`, `Transport`, `Shopping`, `Education`, `Entertainment`, `Healthcare`, `Bills`, `Housing`, and `Others`.

---

## 2. Five Assignment Test Scenarios

| Test ID | Scenario Name | Input Payload | Expected System Behaviour | Verification Result |
| :--- | :--- | :--- | :--- | :--- |
| **TC-01** | **Valid Normal Expense** | Date: `2026-11-01`, Amount: `285`, Category: `Food`, Description: `"Swiggy lunch bowl"`, Payment: `UPI` | Input passes validation, is not flagged as a duplicate, AI confirms `Food`, and `POST /api/expenses` returns `HTTP 200 CREATED`. | **PASS** (`VALID_AND_MATCHED`) |
| **TC-02** | **Duplicate Transaction** | Identical repeat of `TC-01` (`date`, `amount`, `description`, `payment_method`) | Deterministic `make_tx_hash()` matches existing record and blocks re-insertion with `HTTP 409 Conflict`. | **PASS** (`FLAGGED_DUPLICATE`) |
| **TC-03** | **Missing / Invalid Amount** | `amount: null` (also tested with `-50`, `"nan"`, future date `2099-01-01`, and invalid payment `"Crypto"`) | `_validate_payload()` rejects the request before database/CSV write and returns `HTTP 400 Bad Request`. | **PASS** (`REJECTED_VALIDATION`) |
| **TC-04** | **Incorrect Category (Mismatch Detection)** | Date: `2026-11-03`, Amount: `420`, Category: `Food`, Description: `"Uber Auto to Campus Gate 2"`, Payment: `UPI` | `POST /api/expenses/classify` detects mismatch (`category_mismatch: true`) and recommends `Transport`. | **PASS** (`CATEGORY_MISMATCH_DETECTED`) |
| **TC-05** | **PII in Description (Responsible AI)** | `"Winter jacket order phone 9876543210 card 4532123456789012 user@okaxis"` | `redact_pii()` replaces sensitive values with `[PHONE_REDACTED]`, `[CARD_REDACTED]`, and `[UPI_REDACTED]` before LLM inference. | **PASS** (`PII_REDACTED_AND_REVIEWED`) |

---

## 3. Additional Functional and Integrity Checks

1. **Multi-Month Analytics Scoping**: Verified in `compute_dashboard_analytics()` using a multi-month DataFrame (`2026-11` and `2026-12`). The sum of `category_breakdown` equals `monthly_expenses` for the selected month rather than `total_expenses` across all months.
2. **Edit and Delete Synchronization**: Verified round-trip `PUT /api/expenses/{id}` and `DELETE /api/expenses/{id}` operations, confirming local CSV updates and explicit `sync_error` reporting when remote Google Sheets sync is unavailable.
3. **Monthly Report Review Gate and Duplicate Prevention**: Verified that `preview_monthly_report()` returns `PENDING_REVIEW`, `accept_and_save_monthly_report()` creates the PDF file on disk, and re-running with `allow_overwrite=False` returns `SKIPPED_DUPLICATE_REPORT`.
4. **Empty Dataset and AI Source Labeling**: Verified that an empty DataFrame returns a safe `Rule-Based Analysis` summary (`is_gemini: false`), and `/api/reports/insights` always returns a valid `ai_source` (`Gemini AI Analysis` or `Rule-Based Analysis`).

---

## 4. Test Execution Commands
```bash
PYTHONPATH=. python3 tests/test_app_suite.py
PYTHONPATH=. python3 tests/verify_calculations.py
```
