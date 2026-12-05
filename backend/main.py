"""FastAPI entry point with background end-of-month report scheduler."""

from __future__ import annotations

import asyncio
import time
from collections import defaultdict
from contextlib import asynccontextmanager

from dotenv import load_dotenv
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from backend.automation.monthly_scheduler import run_monthly_report_automation
from backend.routes.expenses import router as expenses_router
from backend.routes.reports import router as reports_router
from backend.routes.settings import router as settings_router

load_dotenv()


async def _monthly_scheduler_loop() -> None:
    """Background Python scheduler: checks end-of-month on startup and every 24 hours."""
    while True:
        try:
            run_monthly_report_automation(force_manual=False, allow_overwrite=False)
        except Exception:
            pass
        await asyncio.sleep(86400)


@asynccontextmanager
async def lifespan(_: FastAPI):
    task = asyncio.create_task(_monthly_scheduler_loop())
    try:
        yield
    finally:
        task.cancel()


app = FastAPI(
    title="AI-Based Personal Finance & Expense Analysis Assistant",
    lifespan=lifespan,
)

# Local development CORS; restrict allow_origins in production deployments
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# In-memory sliding-window API rate limiter (zero extra dependencies)
_RATE_WINDOW_SECONDS = 60
_GENERAL_LIMIT = 60
_AI_LIMIT = 15
_AI_PATHS = ("/api/expenses/classify", "/api/reports/insights", "/api/reports/generate")
_rate_buckets: dict[str, list[float]] = defaultdict(list)


@app.middleware("http")
async def api_rate_limiter(request: Request, call_next):
    path = request.url.path
    if request.method == "OPTIONS" or path == "/api/health" or not path.startswith("/api/"):
        return await call_next(request)

    forwarded_for = request.headers.get("x-forwarded-for")
    client_ip = forwarded_for.split(",")[0].strip() if forwarded_for else (request.client.host if request.client else "unknown")

    is_ai_route = any(path.startswith(prefix) for prefix in _AI_PATHS)
    limit = _AI_LIMIT if is_ai_route else _GENERAL_LIMIT
    bucket_key = f"{client_ip}:{'ai' if is_ai_route else 'general'}"

    now = time.monotonic()
    cutoff = now - _RATE_WINDOW_SECONDS
    recent = [ts for ts in _rate_buckets[bucket_key] if ts > cutoff]

    if len(recent) >= limit:
        retry_after = max(1, int(_RATE_WINDOW_SECONDS - (now - recent[0])))
        _rate_buckets[bucket_key] = recent
        return JSONResponse(
            status_code=429,
            content={
                "detail": f"Rate limit exceeded ({limit} requests per {_RATE_WINDOW_SECONDS}s). Please wait {retry_after}s and try again.",
                "retry_after_seconds": retry_after,
            },
            headers={
                "Retry-After": str(retry_after),
                "X-RateLimit-Limit": str(limit),
                "X-RateLimit-Remaining": "0",
            },
        )

    recent.append(now)
    _rate_buckets[bucket_key] = recent
    response = await call_next(request)
    response.headers["X-RateLimit-Limit"] = str(limit)
    response.headers["X-RateLimit-Remaining"] = str(max(0, limit - len(recent)))
    return response

app.include_router(expenses_router)
app.include_router(reports_router)
app.include_router(settings_router)


@app.get("/")
def root() -> dict[str, str]:
    return {"status": "ok", "service": "FinObv API", "health": "/api/health"}


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok"}
