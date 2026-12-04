"""
End-to-End FastAPI Route Integration Tests
"""

import os
import sys
import pytest
from fastapi.testclient import TestClient
from app.main import app

sys.path.insert(0, os.path.dirname(__file__))
from auth_helper import authenticate_test_client

client = TestClient(app)
client.headers.update(authenticate_test_client(client))

def test_root_status():
    res = client.get("/")
    assert res.status_code == 200
    data = res.json()
    assert data["status"] == "ONLINE"
    assert data["statutory_baseline"]["governing_law"] == "Income-tax Act, 1961 & Finance Act, 2024"

def test_health_check():
    res = client.get("/health")
    assert res.status_code == 200
    assert res.json()["status"] == "HEALTHY"


def test_database_health_endpoint():
    res = client.get("/health/db")
    assert res.status_code == 200
    data = res.json()
    assert data["status"] == "CONNECTED"
    assert data["tables_count"] >= 15
    assert data["migrations_applied"] >= 10

def test_list_clients():
    res = client.get("/api/clients")
    assert res.status_code == 200
    clients = res.json()
    assert len(clients) >= 2
    pans = [c["pan"] for c in clients]
    assert "ABCPA1092F" in pans

def test_get_single_client():
    res = client.get("/api/clients/ABCPA1092F")
    assert res.status_code == 200
    data = res.json()
    assert data["name"] == "Arun Kumar Verma"
    assert data["category"] == "Individual - Salaried"

def test_run_reconciliation():
    res = client.post("/api/reconcile/run", json={"client_pan": "ABCPA1092F", "assessment_year": "2025-26"})
    assert res.status_code == 200
    data = res.json()
    assert data["client_pan"] == "ABCPA1092F"
    assert len(data["rows"]) > 0

def test_export_cbdt_json():
    res = client.get("/api/export/cbdt-json/ABCPA1092F")
    assert res.status_code == 200
    data = res.json()
    assert "ITR" in data
    assert "ITR1" in data["ITR"]
    assert data["ITR"]["ITR1"]["PersonalInfo"]["PAN"] == "ABCPA1092F"

def test_export_excel_workpaper():
    res = client.get("/api/export/workpaper/ABCPA1092F")
    assert res.status_code == 200
    assert res.headers["content-type"] == "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    assert len(res.content) > 1000  # Non-empty binary xlsx

def test_taxpayer_intake_workflow():
    # 1. Fetch initial intake
    res = client.get("/api/clients/ABCPA1092F/intake")
    assert res.status_code == 200
    data = res.json()
    assert data["pan"] == "ABCPA1092F"
    assert data["legal_type"] == "INDIVIDUAL"
    assert data["occupation_profile"] == "SALARIED"

    # 2. Update 5-head income discovery answers
    discovery_payload = {
        "salary": {"hasIncome": "YES", "hasMultipleEmployers": "NO"},
        "houseProperty": {"hasIncome": "NO"},
        "businessProfession": {"hasIncome": "NO"},
        "capitalGains": {"hasIncome": "YES", "tradedEquitiesOrMutualFunds": "YES"},
        "otherSources": {"hasIncome": "YES", "hasDividends": "YES"},
        "specialDisclosures": {"hasAgriculturalIncome": "NO", "hasCryptoOrVDA": "NO"},
        "previousYear": {"priorItrForm": "ITR-1 (Sahaj)", "priorRegime": "NEW"}
    }
    update_res = client.put("/api/clients/ABCPA1092F/intake", json=discovery_payload)
    assert update_res.status_code == 200
    updated_data = update_res.json()
    assert updated_data["status"] == "SUCCESS"
    assert updated_data["intake_discovery"]["capitalGains"]["hasIncome"] == "YES"

    # Restore clean seeded salaried state for downstream Arun ITR-1 integration tests
    restore_res = client.put(
        "/api/clients/ABCPA1092F/intake",
        json={
            "salary": {"hasIncome": "YES", "hasMultipleEmployers": "NO"},
            "houseProperty": {"hasIncome": "NO"},
            "businessProfession": {"hasIncome": "NO"},
            "capitalGains": {"hasIncome": "NO"},
            "otherSources": {"hasIncome": "YES", "hasDividends": "YES"},
            "specialDisclosures": {
                "hasDirectorship": "NO",
                "holdsUnlistedShares": "NO",
                "hasForeignAssetsOrIncome": "NO",
                "hasAgriculturalIncome": "NO",
                "hasCryptoOrVDA": "NO",
            },
        },
    )
    assert restore_res.status_code == 200


def test_operations_queue_demo_isolation_and_delete_client_endpoints():
    """Verify operations/queue respects demo_mode filter and DELETE /api/clients/{id} removes client cleanly."""
    created = client.post(
        "/api/clients",
        json={
            "id": "cli-del-test-01",
            "pan": "ABCPD7788K",
            "name": "Temp Delete Verify User",
            "legal_type": "INDIVIDUAL",
            "occupation_profile": "SALARIED",
            "category": "Individual - Salaried",
            "tier": "Silver",
            "active_ay": "AY 2026-27",
        },
    )
    assert created.status_code in (200, 201)

    q_real = client.get("/api/firm/operations/queue?demo_mode=false")
    assert q_real.status_code == 200
    assert q_real.json()["summary"]["total_customers"] >= 1

    q_demo = client.get("/api/firm/operations/queue?demo_mode=true")
    assert q_demo.status_code == 200
    # Demo queue must NEVER count real client ABCPD7788K
    assert all(it.get("client_id") != "cli-del-test-01" for it in q_demo.json()["items"])

    deleted = client.delete("/api/clients/cli-del-test-01")
    assert deleted.status_code == 200
    assert deleted.json()["status"] == "DELETED"

    q_real_after = client.get("/api/firm/operations/queue?demo_mode=false")
    assert q_real_after.status_code == 200
    assert all(it.get("client_id") != "cli-del-test-01" for it in q_real_after.json()["items"])


def test_supabase_postgres_url_normalization(monkeypatch):
    """Verify leftover Supabase URLs default to local SQLite unless ALLOW_SUPABASE=true, and scheme/SSL normalization works."""
    from app.db.session import get_database_url

    monkeypatch.setenv("DATABASE_URL", "postgres://postgres.proj:secret@aws-0-ap-south-1.pooler.supabase.com:5432/postgres")
    assert get_database_url().startswith("sqlite:///")
    assert get_database_url().endswith("/ca_bharat.db")

    monkeypatch.setenv("ALLOW_SUPABASE", "true")
    assert (
        get_database_url()
        == "postgresql://postgres.proj:secret@aws-0-ap-south-1.pooler.supabase.com:5432/postgres?sslmode=require"
    )

    monkeypatch.setenv("DATABASE_URL", "postgresql://postgres:secret@db.vsmlvtrwgkpwxwhatbhx.supabase.co:5432/postgres?sslmode=verify-full")
    assert (
        get_database_url()
        == "postgresql://postgres:secret@db.vsmlvtrwgkpwxwhatbhx.supabase.co:5432/postgres?sslmode=verify-full"
    )

    monkeypatch.setenv("DATABASE_URL", "postgres+psycopg://postgres:secret@db.vsmlvtrwgkpwxwhatbhx.supabase.co:5432/postgres")
    assert (
        get_database_url()
        == "postgresql+psycopg://postgres:secret@db.vsmlvtrwgkpwxwhatbhx.supabase.co:5432/postgres?sslmode=require"
    )


def test_operational_error_returns_503_with_cors_headers():
    """Verify database connectivity failures return structured 503 with CORS headers."""
    import asyncio
    from sqlalchemy.exc import OperationalError
    from starlette.requests import Request
    from app.main import database_operational_error_handler

    scope = {
        "type": "http",
        "method": "POST",
        "path": "/api/auth/login",
        "headers": [(b"origin", b"https://ca-bharat-ai.onrender.com")],
    }
    req = Request(scope)
    exc = OperationalError("SELECT 1", {}, Exception("Network is unreachable"))
    res = asyncio.run(database_operational_error_handler(req, exc))
    assert res.status_code == 503
    assert res.headers.get("access-control-allow-origin") == "https://ca-bharat-ai.onrender.com"
    assert b"Database temporarily unavailable" in res.body


