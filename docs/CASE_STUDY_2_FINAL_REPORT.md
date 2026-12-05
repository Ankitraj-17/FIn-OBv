# Case Study 2: AI-Based Personal Finance and Expense Analysis Assistant

**Student Name:** Ankitraj Jha  
**Roll Number:** 150096725050  
**Program:** B.Tech Computer Science and Engineering (2025–2029)  
**Semester:** Semester II  
**Course:** AI and Prompt Engineering  
**Institution:** ITM Skills University — School of Future Tech  

---

## Chapter 1: Introduction and Problem Statement

### 1.1 Background
Managing day-to-day personal finances is a common challenge for university students and early-career professionals. Although digital payments such as UPI, debit cards, and credit cards make transactions effortless, expense records are often scattered across bank messages and payment apps. Without structured categorization and periodic analysis, it is difficult to identify overspending habits, detect unusual transactions, or plan realistic monthly savings.

### 1.2 Problem Statement
Traditional spreadsheet trackers require manual categorization and offer no intelligent interpretation of spending behavior. Conversely, relying purely on a Large Language Model (LLM) to process raw financial tables introduces two major risks: arithmetic hallucinations in totals or percentages, and privacy exposure if sensitive identifiers such as card numbers, phone numbers, or UPI IDs are sent directly to external AI APIs.

This project addresses these challenges by building a full-stack **AI-Based Personal Finance and Expense Analysis Assistant** that separates **deterministic numerical computation** (handled in Python using Pandas) from **natural-language interpretation and recommendations** (handled by the Google Gemini API), while enforcing strict validation, duplicate prevention, PII redaction, and human-in-the-loop review.

### 1.3 Project Objectives
1. To build an intuitive web interface for recording, editing, filtering, and deleting daily expenses across nine standardized categories.
2. To prevent duplicate expense entries and reject malformed, negative, or future-dated records at the API boundary.
3. To compute all financial totals, category percentages, monthly trends, and budget variances deterministically in Python (Pandas).
4. To integrate the Google Gemini API for expense classification, category mismatch detection, spending pattern interpretation, and personalized savings recommendations, with transparent fallback labeling when the API is unavailable.
5. To synchronize expense data with Google Sheets (with automatic local CSV fallback) and generate formatted monthly PDF reports after user review.

---

## Chapter 2: System Architecture and Technology Stack

### 2.1 Technology Stack
The application follows a decoupled client-server architecture:

| Layer | Technology | Responsibility |
| :--- | :--- | :--- |
| **Frontend** | React.js, Vite, Tailwind CSS, Recharts | Multi-view user interface (`Home`, `Dashboard`, `Add Expense`, `Expenses`, `AI Insights`, `Reporting`, `Budgets`), interactive charts, and AI analysis presentation. |
| **Backend API** | Python, FastAPI, Pydantic, Uvicorn | RESTful API endpoints, strict input validation, duplicate detection, and CORS handling. |
| **Data Analytics** | Pandas | Deterministic calculation of monthly spend, all-time totals, category shares, budget comparisons, monthly trends, and outlier detection. |
| **AI Engine** | Google Gemini API | Prompt-driven expense classification (`v1`/`v2`/`v3`), spending pattern interpretation, and savings suggestions. |
| **Storage & Sync** | Google Sheets (Apps Script / `gspread`), CSV | Dual persistence: remote Google Sheets synchronization paired with local `data/sample_expenses.csv` storage. |
| **Reporting & Automation** | `fpdf2`, Python `monthly_scheduler.py` | End-of-month detection, human review gating, duplicate report prevention, and downloadable PDF report generation. |

### 2.2 Separation of Arithmetic and AI Interpretation
A core architectural principle of this project is that **Gemini never performs raw arithmetic**. Instead:
1. Pandas reads the verified expense dataset and computes exact totals, percentages, averages, and budget variances.
2. Only the aggregated, anonymized summary JSON is passed to Gemini.
3. Gemini interprets these verified numbers to produce human-readable observations and practical saving recommendations.
4. If the Gemini API key is missing, rate-limited, or unreachable, the backend switches to a deterministic rule-based generator and explicitly labels the output as **Rule-Based Analysis** rather than **Gemini AI Analysis**.

---

## Chapter 3: Functional Modules and Implementation

### 3.1 Standardized Expense Categories
To maintain consistency across the user interface, backend validation, Pandas analytics, AI prompts, budgets, and test suites, all expenses are classified into nine canonical categories:
**Food, Transport, Shopping, Education, Entertainment, Healthcare, Bills, Housing, and Others.**

### 3.2 Daily Expense Recording, Validation, and Duplicate Prevention
When a user submits an expense through `POST /api/expenses`, the backend performs three checks before saving:
1. **Schema and Business Validation (`_validate_payload`)**: Rejects missing or non-finite amounts (`null`, `NaN`, `<= 0`), invalid calendar dates, future dates, unrecognized categories, empty descriptions, and unsupported payment methods with **HTTP 400 Bad Request**.
2. **PII Redaction (`redact_pii`)**: Regular-expression filters mask 12–19 digit card numbers (`[CARD_REDACTED]`), Indian mobile numbers (`[PHONE_REDACTED]`), email addresses (`[EMAIL_REDACTED]`), and UPI IDs (`[UPI_REDACTED]`) before storage or AI inference.
3. **Duplicate Detection (`make_tx_hash`)**: Generates a normalized transaction fingerprint from `(date, amount, description, payment_method)`. If an identical transaction already exists in the dataset, the API blocks the insertion with **HTTP 409 Conflict**.

### 3.3 AI Financial Analysis on Dashboard and AI Insights
Users can click **Analyse My Expenses** on either the **Dashboard** or the **AI Insights** page (`POST /api/reports/insights`). The backend fetches the latest records, computes Pandas statistics, and runs two specialized Gemini prompts in parallel:
- **Spending Pattern Analysis**: Summarizes monthly expenditure, identifies high-spending categories, compares spending across available months, and flags unusual transactions.
- **Savings Recommendations**: Suggests practical, category-specific habit changes with estimated monthly savings strictly bounded below each category's actual expenditure.

Every response includes an explicit source indicator (`Gemini AI Analysis` or `Rule-Based Analysis`) and a notice if fallback logic was used.

### 3.4 Google Sheets Synchronization and Error Reporting
Every create, update, and delete operation (`POST`, `PUT`, `DELETE`) updates the local CSV ledger and synchronizes with Google Sheets via `GOOGLE_APPS_SCRIPT_URL` (or `gspread` service account credentials). If remote synchronization fails due to network or certificate errors, the API returns `google_sheets_synced: false` alongside a descriptive `sync_error` message, which the frontend displays clearly to the user.

### 3.5 Monthly Automation and PDF Report Generation
Monthly reporting is handled in Python by `backend/automation/monthly_scheduler.py` (with exported n8n workflow JSONs in `workflows/` retained solely as reference artifacts). To ensure accuracy and prevent duplicate reports:
1. **Preview Stage (`PENDING_REVIEW`)**: Generates the monthly summary and AI observations for user inspection.
2. **Approval Stage (`POST /api/reports/accept`)**: Saves the user-approved summary and compiles `reports/monthly_report_<YYYY-MM>.pdf` via `fpdf2`.
3. **Duplicate Prevention**: Records each generated month in `data/generated_reports_log.json` and skips automatic regeneration unless overwrite is explicitly enabled.

---

## Chapter 4: Prompt Engineering and Responsible AI

Three independent prompts were designed and iteratively refined across three versions (`v1` Zero-Shot, `v2` Role + Few-Shot, and `v3` Structured JSON with Guardrails):
1. **Expense Classification (`prompts/classification_v3_structured.txt`)**: Enforces strict 9-category selection, returns `category_mismatch` when the user's tag differs from the AI suggestion, and outputs valid JSON.
2. **Spending Pattern Analysis (`prompts/spending_analysis_prompt.txt`)**: Grounds observations strictly in the Python-verified JSON summary.
3. **Savings Recommendations (`prompts/savings_recommendation_prompt.txt`)**: Constrains estimated savings to realistic values below actual category spend and appends an informational disclaimer.

---

## Chapter 5: Testing, Validation, and Verification

Automated testing is implemented in `tests/test_app_suite.py` and `tests/verify_calculations.py` covering the five assignment scenarios (`tests/test_scenarios.json`):

| Test ID | Scenario | Test Input Summary | Expected and Verified Outcome |
| :--- | :--- | :--- | :--- |
| **TC-01** | Valid Normal Expense | `2026-11-01`, Rs. 285, Food, `"Swiggy lunch bowl"`, UPI | Accepted (`HTTP 200 CREATED`), category confirmed as `Food`. |
| **TC-02** | Duplicate Transaction | Identical repeat submission of `TC-01` | Blocked by `make_tx_hash` with `HTTP 409 Conflict`. |
| **TC-03** | Missing / Invalid Amount | `amount: null`, negative values, `NaN`, future date, invalid payment | Rejected by `_validate_payload` with `HTTP 400 Bad Request`. |
| **TC-04** | Category Mismatch | `"Uber Auto to Campus Gate 2"` tagged as `Food` | AI classifier flags `category_mismatch: true` and suggests `Transport`. |
| **TC-05** | PII Redaction | Description containing phone number, 16-digit card, and UPI ID | All three identifiers masked prior to LLM call and persistence. |

Additional automated checks verify monthly analytics scoping (`sum(category_breakdown) == monthly_expenses`), empty-dataset handling, transparent AI source labeling, and duplicate monthly PDF report prevention.

---

## Chapter 6: Conclusion and Future Scope

### 6.1 Conclusion
The **AI-Based Personal Finance and Expense Analysis Assistant** demonstrates how deterministic data engineering (Pandas) and generative AI (Google Gemini) can be combined safely in a practical student-facing web application. By keeping all arithmetic in Python, redacting PII before inference, blocking duplicate entries, and clearly distinguishing live Gemini output from rule-based fallback, the system remains accurate, transparent, and easy to audit.

### 6.2 Future Scope
- Adding user authentication and multi-user database persistence (PostgreSQL) for permanent cloud storage beyond ephemeral free-tier hosting.
- Supporting receipt image/OCR parsing to extract expense fields automatically from uploaded bills.
- Adding recurring bill reminders and interactive budget alerts.
