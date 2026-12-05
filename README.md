# AI-Based Personal Finance & Expense Analysis Assistant

A full-stack personal finance and expense analysis web application built with **React.js (Vite + Tailwind CSS + Recharts)**, **Python (FastAPI + Pandas + fpdf2)**, **Google Gemini API**, and **Google Sheets** (with automatic local CSV spreadsheet fallback).

## Live Deployment
- **Frontend (Vercel)**: https://relife-organiser.vercel.app ([Direct Deployment](https://frontend-hru90sbnj-ankitra4007-8100s-projects.vercel.app))
- **Backend API (Render)**: https://ai-finance-assistant-api-0lrp.onrender.com (Health check: [`/api/health`](https://ai-finance-assistant-api-0lrp.onrender.com/api/health))

---

## 1. Project Structure

```text
├── .env.example                          # Environment variable template (never commit .env)
├── .gitignore                            # Ignores .env, credentials/, node_modules/, dist/, PDFs
├── README.md                             # Setup, architecture, automation, and Viva Q&A
├── backend/
│   ├── main.py                           # FastAPI entry point, CORS, background monthly scheduler
│   ├── routes/
│   │   ├── expenses.py                   # CRUD, duplicate (HTTP 409) & AI classification routes
│   │   ├── reports.py                    # AI insights, preview/accept & PDF download routes
│   │   └── settings.py                   # Budgets & integration status routes
│   ├── services/
│   │   ├── analytics.py                  # Deterministic Pandas KPIs, trends & budgets
│   │   ├── gemini_service.py             # Gemini API + PII redaction + transparent fallback
│   │   ├── sheets_service.py             # Google Sheets (Apps Script / gspread) + CSV sync
│   │   └── pdf_service.py                # fpdf2 monthly PDF report generator
│   └── automation/
│       └── monthly_scheduler.py          # End-of-month check, review gate & duplicate-safe runner
├── prompts/
│   ├── classification_v1_basic.txt       # Expense classification prompt (v1)
│   ├── classification_v2_fewshot.txt     # Expense classification prompt (v2)
│   ├── classification_v3_structured.txt  # Expense classification prompt (v3 production)
│   ├── spending_analysis_prompt.txt      # Spending pattern analysis prompt
│   └── savings_recommendation_prompt.txt # Financial savings recommendation prompt
├── data/
│   ├── sample_expenses.csv               # Expense spreadsheet dataset
│   └── budgets.json                      # Monthly category budgets (9 standard categories)
├── workflows/                            # Exported n8n reference JSONs (NOT integrated into runtime app)
├── tests/
│   ├── test_app_suite.py                 # Automated API, duplicate, analytics & report test suite
│   ├── verify_calculations.py            # Independent 5-scenario & calculation verifier
│   └── test_scenarios.json               # Five assignment test scenarios
└── frontend/                             # React + Vite + Tailwind CSS + Recharts (7 views)
```

---

## 2. Standardised Categories
All frontend forms, backend validation, Pandas analytics, AI prompts, datasets, and tests use the same 9 categories:
`Food`, `Transport`, `Shopping`, `Education`, `Entertainment`, `Healthcare`, `Bills`, `Housing`, `Others`.

---

## 3. Installation & Execution

### Backend (FastAPI)
```bash
cp .env.example .env
# Add your GEMINI_API_KEY (and optional Google Sheets credentials) to .env
python3 -m pip install fastapi uvicorn pandas fpdf2 gspread google-auth python-dotenv certifi openpyxl
python3 -m uvicorn backend.main:app --reload --port 8000
```

### Frontend (React + Vite + Tailwind CSS)
```bash
cd frontend
npm install
npm run dev
```
Open `http://localhost:5173`.

### Production Build Check
```bash
cd frontend
npm run build
```

---

## 4. System Architecture & Automation
1. **Frontend (React + Recharts)**: Landing page (`Home`) + 6 console views (`Dashboard`, `Add Expense`, `Expenses`, `AI Insights`, `Reporting`, `Budgets`) with Light/Dark theme. Both **Dashboard** (with the **AI Financial Analysis** section) and **AI Insights** include an **Analyse My Expenses** button and a clear source badge (**Gemini AI Analysis** vs **Rule-Based Analysis**).
2. **Backend (FastAPI + Pandas)**: Validates all inputs (HTTP 400 on invalid/negative/`NaN`/future dates), blocks duplicates via deterministic `tx_hash` (HTTP 409), masks PII (`[CARD_REDACTED]`, `[PHONE_REDACTED]`, `[EMAIL_REDACTED]`, `[UPI_REDACTED]`), and computes all totals, percentages, trends, and budget comparisons deterministically in Pandas.
3. **Gemini AI Integration**: Loads structured prompt templates from `prompts/`. Gemini only interprets Pandas-verified JSON summaries. If `GEMINI_API_KEY` is missing or the API fails, the backend falls back to rule-based logic and labels the response as **Rule-Based Analysis** with a notice.
4. **Google Sheets Sync**: `sheets_service.py` syncs add/edit/delete operations to Google Sheets (via `GOOGLE_APPS_SCRIPT_URL` or `gspread` service account) alongside `data/sample_expenses.csv`, and surfaces `sync_error` in the UI if remote sync fails.
5. **Monthly Automation**: Python `monthly_scheduler.py` (started in `backend/main.py`) handles end-of-month checks, preview (`PENDING_REVIEW`), user acceptance (`POST /api/reports/accept`), PDF generation (`fpdf2`), and duplicate report prevention (`data/generated_reports_log.json`). The JSON files in `workflows/` are exported n8n reference artifacts and are **not** executed by the running Python/React application.

---

## 5. Running Tests
```bash
PYTHONPATH=. python3 tests/test_app_suite.py
PYTHONPATH=. python3 tests/verify_calculations.py
```

---

## 6. Viva Questions & Answers
1. **Why does Python/Pandas calculate totals instead of Gemini?**
   LLMs are probabilistic and can hallucinate arithmetic. Pandas computes exact totals, percentages, and budget variances deterministically, and Gemini only interprets the verified JSON.
2. **How do you protect user privacy (Responsible AI)?**
   `redact_pii()` masks card numbers, phone numbers, emails, and UPI IDs before any text is sent to Gemini, and API keys live in `.env` (never in frontend code).
3. **How do you prevent duplicate expenses and duplicate monthly PDF reports?**
   `make_tx_hash()` detects identical `(date, amount, description, payment_method)` records and returns HTTP `409 Conflict`. `monthly_scheduler.py` logs each generated month in `data/generated_reports_log.json` and skips automatic regeneration if that month already exists.
4. **What happens if Google Sheets credentials or Gemini API key are unavailable?**
   The app degrades gracefully: `sheets_service.py` uses `data/sample_expenses.csv` (and reports any remote `sync_error`), while `gemini_service.py` uses deterministic rule-based fallback labeled **Rule-Based Analysis** with an explanatory notice.
