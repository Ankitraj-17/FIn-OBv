# Architecture & Workflow Diagrams
**Case Study 2: AI-Based Personal Finance & Expense Analysis Assistant**

> **Runtime Note**: The active running application uses **React + FastAPI + Pandas + Gemini + Google Sheets/CSV + fpdf2** with Python automation (`backend/automation/monthly_scheduler.py`). The files in `workflows/*.json` are exported n8n reference artifacts and are not integrated into the running Python/React application.

## 1. Daily Expense Ingestion, Duplicate Detection & AI Classification
```mermaid
flowchart LR
    A["React Add Expense Form<br/>(date, amount, category, description, payment_method)"] --> B["FastAPI _validate_payload & redact_pii<br/>(Reject invalid/NaN/future date -> HTTP 400)"]
    B --> C["Check Duplicate via make_tx_hash<br/>(Compare against CSV / Sheet rows)"]
    C -- "Duplicate Found" --> D["Return HTTP 409 Conflict"]
    C -- "Unique" --> E["Optional: Gemini Classify (v1/v2/v3)<br/>(Flag category_mismatch if != user_category)"]
    E --> F["Save to CSV + Sync to Google Sheets<br/>(Report sync_error if remote sync fails)"]
```

## 2. AI Financial Analysis & Monthly PDF Report Flow
```mermaid
flowchart LR
    T1["Dashboard / AI Insights:<br/>'Analyse My Expenses'"] --> R["Load Expenses & Compute<br/>Pandas Summary (analytics.py)"]
    T2["Background Python Scheduler<br/>(is_end_of_month check)"] --> R
    R --> AI["Gemini API (or Rule-Based Fallback)<br/>(Transparently labeled AI Source)"]
    AI --> W["Human Review Gate<br/>(Preview / Edit Summary / Accept or Reject)"]
    W -- "Accept" --> P["Generate Monthly PDF (fpdf2)<br/>& Log in generated_reports_log.json"]
```
