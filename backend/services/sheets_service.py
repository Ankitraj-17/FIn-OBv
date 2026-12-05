"""Spreadsheet storage service: Google Sheets API (gspread) with local CSV fallback."""

from __future__ import annotations

import os
import re
import threading
from pathlib import Path
from typing import Any

import pandas as pd

ROOT_DIR = Path(__file__).resolve().parent.parent.parent
DATA_CSV = ROOT_DIR / "data" / "sample_expenses.csv"
COLUMNS = ["id", "date", "amount", "category", "description", "payment_method"]


def make_tx_hash(date: str, amount: float, description: str, payment_method: str) -> str:
    """Deterministic transaction fingerprint for duplicate detection."""
    norm_desc = re.sub(r"\s+", " ", str(description).strip().lower())
    return f"{str(date).strip()}|{float(amount):.2f}|{norm_desc}|{str(payment_method).strip().lower()}"


def _get_google_worksheet():
    """Return (worksheet, error_message) tuple."""
    creds_path = os.environ.get("GOOGLE_SHEETS_CREDENTIALS_FILE", "").strip()
    sheet_id = os.environ.get("GOOGLE_SPREADSHEET_ID", "").strip()
    worksheet_name = os.environ.get("GOOGLE_WORKSHEET_NAME", "Expenses").strip() or "Expenses"

    if not creds_path or not sheet_id:
        return None, None
    if not Path(creds_path).exists():
        return None, f"Google Sheets credentials file not found: {creds_path}"

    try:
        import gspread
        from google.oauth2.service_account import Credentials

        scopes = ["https://www.googleapis.com/auth/spreadsheets"]
        creds = Credentials.from_service_account_file(creds_path, scopes=scopes)
        client = gspread.authorize(creds)
        spreadsheet = client.open_by_key(sheet_id)
        try:
            return spreadsheet.worksheet(worksheet_name), None
        except gspread.WorksheetNotFound:
            ws = spreadsheet.add_worksheet(title=worksheet_name, rows=1000, cols=10)
            ws.append_row(COLUMNS)
            return ws, None
    except Exception as exc:
        return None, f"Google Sheets connection error: {exc}"


def sheets_status() -> dict[str, Any]:
    apps_script_url = os.environ.get("GOOGLE_APPS_SCRIPT_URL", "").strip()
    creds_path = os.environ.get("GOOGLE_SHEETS_CREDENTIALS_FILE", "").strip()
    sheet_id = os.environ.get("GOOGLE_SPREADSHEET_ID", "").strip()
    service_acct_ok = bool(creds_path and sheet_id and Path(creds_path).exists())
    configured = bool(apps_script_url) or service_acct_ok
    mode = (
        "Google Sheets (Apps Script) + CSV Sync"
        if apps_script_url
        else ("Google Sheets + CSV Sync" if service_acct_ok else "Local CSV Spreadsheet")
    )
    return {
        "google_sheets_configured": configured,
        "storage_mode": mode,
        "csv_path": str(DATA_CSV),
    }


def _sync_to_excel_workbook(df: pd.DataFrame) -> None:
    """Write a multi-tab Excel spreadsheet (Expenses + Category_Summary) if openpyxl is installed."""
    xlsx_path = ROOT_DIR / "data" / "Personal_Finance_Tracker.xlsx"
    try:
        with pd.ExcelWriter(xlsx_path, engine="openpyxl") as writer:
            df[COLUMNS].to_excel(writer, sheet_name="Expenses", index=False)
            if not df.empty:
                cat_summary = (
                    df.groupby("category", as_index=False)["amount"]
                    .sum()
                    .sort_values("amount", ascending=False)
                )
                cat_summary.to_excel(writer, sheet_name="Category_Summary", index=False)
    except Exception:
        pass


def _sync_df_to_google_sheets(df: pd.DataFrame) -> tuple[bool, str | None]:
    apps_script_url = os.environ.get("GOOGLE_APPS_SCRIPT_URL", "").strip()
    if apps_script_url:
        try:
            import json
            import ssl
            import urllib.request

            payload = json.dumps({"rows": [COLUMNS] + df[COLUMNS].astype(str).values.tolist()}).encode("utf-8")
            req = urllib.request.Request(
                apps_script_url,
                data=payload,
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            try:
                import certifi
                ssl_ctx = ssl.create_default_context(cafile=certifi.where())
            except ImportError:
                ca_bundle = next(
                    (p for p in ("/etc/ssl/cert.pem", "/opt/homebrew/etc/openssl@3/cert.pem") if os.path.exists(p)),
                    None,
                )
                ssl_ctx = ssl.create_default_context(cafile=ca_bundle) if ca_bundle else ssl.create_default_context()
            with urllib.request.urlopen(req, timeout=15, context=ssl_ctx):
                return True, None
        except Exception as exc:
            return False, f"Google Apps Script sync failed: {exc}"

    ws, err = _get_google_worksheet()
    if ws is None:
        return False, err
    try:
        rows = [COLUMNS] + df[COLUMNS].astype(str).values.tolist()
        ws.clear()
        # gspread v6+ takes values first, range_name second; fallback for v5
        try:
            ws.update(values=rows, range_name="A1")
        except TypeError:
            ws.update("A1", rows)
        return True, None
    except Exception as exc:
        return False, f"Google Sheets sync failed: {exc}"


def load_expenses_df() -> pd.DataFrame:
    if not DATA_CSV.exists():
        return pd.DataFrame(columns=COLUMNS)
    df = pd.read_csv(DATA_CSV)
    if "id" not in df.columns:
        df.insert(0, "id", range(1, len(df) + 1))
    df["id"] = pd.to_numeric(df["id"], errors="coerce")
    df["amount"] = pd.to_numeric(df["amount"], errors="coerce")
    # Drop rows with missing, non-numeric, or non-positive amounts instead of coercing to 0.0
    df = df.dropna(subset=["id", "amount"]).copy()
    df = df[df["amount"] > 0].copy()
    df["id"] = df["id"].astype(int)
    for col in ["date", "category", "description", "payment_method"]:
        df[col] = df[col].fillna("").astype(str).str.strip()
    df = df[df["description"] != ""].copy()
    return df[COLUMNS].reset_index(drop=True)


def save_expenses_df(df: pd.DataFrame) -> tuple[bool, str | None]:
    df[COLUMNS].to_csv(DATA_CSV, index=False)
    df_copy = df[COLUMNS].copy()

    def _background_sync() -> None:
        _sync_to_excel_workbook(df_copy)
        _sync_df_to_google_sheets(df_copy)

    threading.Thread(target=_background_sync, daemon=True).start()
    configured = bool(
        os.environ.get("GOOGLE_APPS_SCRIPT_URL", "").strip()
        or (os.environ.get("GOOGLE_SHEETS_CREDENTIALS_FILE", "").strip() and os.environ.get("GOOGLE_SPREADSHEET_ID", "").strip())
    )
    return configured, None


def is_duplicate_expense(
    df: pd.DataFrame, date: str, amount: float, description: str, payment_method: str
) -> bool:
    if df.empty:
        return False
    target = make_tx_hash(date, amount, description, payment_method)
    for _, row in df.iterrows():
        if make_tx_hash(row["date"], float(row["amount"]), row["description"], row["payment_method"]) == target:
            return True
    return False


def add_expense_record(
    date: str, amount: float, category: str, description: str, payment_method: str
) -> tuple[dict[str, Any], bool, str | None]:
    df = load_expenses_df()
    next_id = int(df["id"].max()) + 1 if not df.empty else 1
    record = {
        "id": next_id,
        "date": date.strip(),
        "amount": round(float(amount), 2),
        "category": category.strip(),
        "description": description.strip(),
        "payment_method": payment_method.strip(),
    }
    df = pd.concat([df, pd.DataFrame([record])], ignore_index=True)
    synced, sync_error = save_expenses_df(df)
    return record, synced, sync_error


def update_expense_record(
    expense_id: int,
    date: str,
    amount: float,
    category: str,
    description: str,
    payment_method: str,
) -> tuple[dict[str, Any] | None, bool, str | None]:
    df = load_expenses_df()
    mask = df["id"] == expense_id
    if not mask.any():
        return None, False, None
    df.loc[mask, "date"] = date.strip()
    df.loc[mask, "amount"] = round(float(amount), 2)
    df.loc[mask, "category"] = category.strip()
    df.loc[mask, "description"] = description.strip()
    df.loc[mask, "payment_method"] = payment_method.strip()
    synced, sync_error = save_expenses_df(df)
    return df.loc[mask].iloc[0].to_dict(), synced, sync_error


def delete_expense_record(expense_id: int) -> tuple[bool, bool, str | None]:
    df = load_expenses_df()
    before = len(df)
    df = df[df["id"] != expense_id]
    if len(df) == before:
        return False, False, None
    synced, sync_error = save_expenses_df(df)
    return True, synced, sync_error
