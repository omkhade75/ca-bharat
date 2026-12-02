"""
CA Bharat AI - Enterprise FastAPI Server
Statutory Tax Intelligence & CA Audit Workpaper Backend
Governed by Income-tax Act, 1961, Finance Act 2024 & DPDP Act, 2023
Zero-LLM Deterministic Architecture
"""

import os
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from contextlib import asynccontextmanager
from .config import settings
from .db.session import init_db
from .api.auth_context import is_strict_production_security
from .api import (
    routes_auth,
    routes_firm,
    routes_portal,
    routes_workbench,
    routes_clients,
    routes_demo,
    routes_extract,
    routes_documents,
    routes_reconcile,
    routes_calculate,
    routes_itr,
    routes_filing,
    routes_export,
    routes_audit,
    routes_storage,
)

@asynccontextmanager
async def lifespan(app: FastAPI):
    try:
        init_db()
    except Exception as e:
        print(f"Warning during DB initialization: {e}")
    yield

_strict_prod = is_strict_production_security()

app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description="Deterministic Direct Tax Intelligence, 3-Way Reconciliation, and ICAI-Standard Excel Workpaper Engine.",
    docs_url=None if _strict_prod else "/docs",
    redoc_url=None if _strict_prod else "/redoc",
    lifespan=lifespan,
)


def _get_allowed_cors_origins() -> list[str]:
    raw = os.getenv("ALLOWED_CORS_ORIGINS", "").strip()
    if raw:
        return [o.strip() for o in raw.split(",") if o.strip() and o.strip() != "*"]
    return [
        "http://localhost:5173",
        "http://localhost:5174",
        "http://localhost:3000",
        "https://ca-bharat-ai.onrender.com",
    ]


# Explicit CORS origin allow-list (never combine wildcard '*' with allow_credentials=True)
app.add_middleware(
    CORSMiddleware,
    allow_origins=_get_allowed_cors_origins(),
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "X-Requested-With"],
)


@app.middleware("http")
async def security_response_headers_middleware(request: Request, call_next):
    response = await call_next(request)
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "SAMEORIGIN")
    response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    response.headers.setdefault("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
    return response

# Register Subsystem Routers
app.include_router(routes_auth.router)
app.include_router(routes_firm.router)
app.include_router(routes_portal.router)
app.include_router(routes_workbench.router)
app.include_router(routes_clients.router)
app.include_router(routes_demo.router)
app.include_router(routes_extract.router)
app.include_router(routes_documents.router)
app.include_router(routes_reconcile.router)
app.include_router(routes_calculate.router)
app.include_router(routes_itr.router)
app.include_router(routes_filing.router)
app.include_router(routes_export.router)
app.include_router(routes_audit.router)
app.include_router(routes_storage.router)


@app.exception_handler(Exception)
async def safe_unhandled_exception_handler(request: Request, exc: Exception):
    """Returns a CORS-compatible structured 500 JSON response without leaking internals."""
    origin = request.headers.get("origin")
    headers = {}
    if origin and origin in _get_allowed_cors_origins():
        headers["Access-Control-Allow-Origin"] = origin
        headers["Access-Control-Allow-Credentials"] = "true"
    return JSONResponse(
        status_code=500,
        content={"detail": "Internal server error while processing request."},
        headers=headers,
    )

@app.get("/", tags=["Health & Status"])
def root_status():
    return {
        "status": "ONLINE",
        "service": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "statutory_baseline": {
            "assessment_year": settings.DEFAULT_AY,
            "financial_year": settings.DEFAULT_FY,
            "governing_law": "Income-tax Act, 1961 & Finance Act, 2024",
            "standard_deduction_new_regime": f"₹ {settings.STANDARD_DEDUCTION_NEW_REGIME_AY_2025_26:,.2f}",
            "standard_deduction_old_regime": f"₹ {settings.STANDARD_DEDUCTION_OLD_REGIME:,.2f}",
            "ai_approach": "Zero-LLM Deterministic OCR & Coordinate Layout Parser",
        },
        "docs_url": "/docs",
    }

@app.get("/health", tags=["Health & Status"])
def health_check():
    return {"status": "HEALTHY", "code": 200}
