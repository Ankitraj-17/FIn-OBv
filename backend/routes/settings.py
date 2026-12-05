"""API routes for Budgets, Google Sheets Status, and App Settings."""

from __future__ import annotations

import os
from typing import Any

from fastapi import APIRouter
from pydantic import BaseModel

from backend.services.analytics import load_budgets, save_budgets
from backend.services.sheets_service import sheets_status

router = APIRouter(prefix="/api/settings", tags=["Settings"])


class BudgetsUpdate(BaseModel):
    budgets: dict[str, float]


@router.get("")
def get_settings() -> dict[str, Any]:
    return {
        "budgets": load_budgets(),
        "sheets": sheets_status(),
        "gemini_env_configured": bool(os.environ.get("GEMINI_API_KEY", "").strip()),
    }


@router.put("/budgets")
def update_budgets(payload: BudgetsUpdate) -> dict[str, Any]:
    saved = save_budgets(payload.budgets)
    return {"status": "BUDGETS_SAVED", "budgets": saved}
