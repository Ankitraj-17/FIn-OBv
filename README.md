# FinObv — AI-Based Personal Finance & Expense Analysis Assistant

A full-stack personal finance management and expense analysis platform powered by **React (Vite + Tailwind CSS + Recharts)**, **FastAPI + Pandas + fpdf2**, **Google Gemini**, and **Google Sheets** (with automatic local CSV fallback).

## Live Deployment

| Component | Platform | URL |
| --- | --- | --- |
| **Web App (Frontend)** | Vercel | https://relife-organiser.vercel.app |
| **REST API (Backend)** | Render | https://ai-finance-assistant-api-0lrp.onrender.com |
| **API Health Check** | Render | https://ai-finance-assistant-api-0lrp.onrender.com/api/health |

---

## Key Capabilities

- **7-View Interactive Console**: `Home`, `Dashboard`, `Add Expense`, `Expenses`, `AI Insights`, `Reporting`, and `Budgets` with Light/Dark theme support and responsive Recharts visualizations.
- **AI Expense Classification & Insights**: Uses versioned prompt templates (`v1` basic, `v2` few-shot, `v3` structured production) with the Google Gemini API, automatic PII redaction (`[CARD_REDACTED]`, `[PHONE_REDACTED]`, `[EMAIL_REDACTED]`, `[UPI_REDACTED]`), and transparent fallback labeling (**Gemini AI Analysis** vs **Rule-Based Analysis**).
- **Deterministic Financial Analytics**: All totals, category breakdowns, monthly trends, and budget variances are computed deterministically in **Pandas**—the LLM only interprets verified JSON summaries.
- **Data Integrity & Validation**: Enforces strict input validation (`HTTP 400` on invalid, negative, `NaN`, or future dates) and prevents duplicate transactions via deterministic `tx_hash` fingerprinting (`HTTP 409 Conflict`).
- **Non-Blocking Dual Storage**: Persists immediately to local CSV (`data/sample_expenses.csv`) and syncs asynchronously in the background to Google Sheets (`GOOGLE_APPS_SCRIPT_URL` or `gspread` service account) and Excel (`Personal_Finance_Tracker.xlsx`).
- **Automated Monthly Reporting**: Background scheduler (`backend/automation/monthly_scheduler.py`) handles end-of-month detection, human-in-the-loop review gating (`PENDING_REVIEW` → `POST /api/reports/accept`), `fpdf2` PDF generation, and duplicate-safe logging (`data/generated_reports_log.json`).
- **API Rate Limiting**: In-memory sliding-window limiter (`60` requests/min general, `15` requests/min on AI endpoints).

---

## Tech Stack

| Layer | Technologies |
| --- | --- |
| **Frontend** | React 19, Vite 6, Tailwind CSS v4, Recharts, Lucide Icons |
| **Backend** | Python 3.12, FastAPI, Uvicorn, Pydantic, Pandas, fpdf2 |
| **AI & Prompts** | Google Gemini API with structured prompt templates (`prompts/`) |
| **Storage** | Local CSV + Google Sheets (Apps Script / `gspread`) + Excel (`openpyxl`) |
| **Hosting** | Vercel (Frontend) & Render (Backend via `render.yaml`) |

---

## Standardised Categories

All frontend forms, backend validation, Pandas analytics, AI prompts, datasets, and test suites use the same 9 categories:

`Food` · `Transport` · `Shopping` · `Education` · `Entertainment` · `Healthcare` · `Bills` · `Housing` · `Others`

---

## Core API Endpoints

| Endpoint | Method | Description |
| --- | --- | --- |
| `/api/health` | `GET` | Service health check |
| `/api/expenses` | `GET`, `POST` | List/filter expenses or add a new expense (with duplicate check) |
| `/api/expenses/{id}` | `PUT`, `DELETE` | Update or delete an expense |
| `/api/expenses/classify` | `POST` | AI-assisted category classification (`v1` / `v2` / `v3`) |
| `/api/reports` | `GET` | List generated monthly reports |
| `/api/reports/insights` | `GET`, `POST` | Retrieve or generate AI spending & savings insights |
| `/api/reports/generate` | `POST` | Generate monthly report preview |
| `/api/reports/accept` | `POST` | Approve and finalize monthly PDF report |
| `/api/reports/download/{month}` | `GET` | Download generated monthly PDF |
| `/api/settings` | `GET` | Retrieve integration status and configuration |
| `/api/settings/budgets` | `POST` | Update monthly category budgets |

---

## Local Development

### 1. Backend (FastAPI)

```bash
cp .env.example .env
# Add GEMINI_API_KEY (and optional Google Sheets settings) to .env

python3 -m pip install -r requirements.txt
python3 -m uvicorn backend.main:app --reload --port 8000
```

### 2. Frontend (React + Vite)

```bash
cd frontend
npm install
npm run dev
```

Open `http://localhost:5173`. Vite proxies `/api` requests to `http://127.0.0.1:8000` during local development.

### 3. Production Build & Tests

```bash
# Frontend production build
cd frontend && npm run build

# Automated backend & calculation test suites
PYTHONPATH=. python3 tests/test_app_suite.py
PYTHONPATH=. python3 tests/verify_calculations.py
```

---

## Deployment Architecture

- **Backend (Render)**: Configured via `render.yaml` (`Python 3.12.8`, `pip install -r requirements.txt`, `uvicorn backend.main:app --host 0.0.0.0 --port $PORT`, health check `/api/health`). Set `GEMINI_API_KEY` (and optional `GOOGLE_APPS_SCRIPT_URL`) in Render environment variables.
- **Frontend (Vercel)**: Configured via `frontend/vercel.json` with SPA routing rewrites. Set `VITE_API_URL` to your Render backend URL (no trailing slash).

---

## Engineering & Responsible AI Principles

1. **Deterministic Math, Probabilistic Language**: Pandas computes all financial figures deterministically; Gemini only interprets verified JSON summaries so arithmetic cannot be hallucinated.
2. **Privacy-First PII Redaction**: `redact_pii()` masks card numbers, phone numbers, email addresses, and UPI IDs before any text leaves the server for Gemini.
3. **Duplicate-Safe Operations**: `make_tx_hash()` blocks duplicate transactions (`HTTP 409`), and `monthly_scheduler.py` prevents duplicate monthly PDF generation via `data/generated_reports_log.json`.
