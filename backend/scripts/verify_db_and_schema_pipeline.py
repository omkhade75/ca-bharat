"""
Local Database, Schema Migration & Real-World Extraction/Mapping Verification Script.
Run from repo root:
    $env:PYTHONPATH="backend"; python backend/scripts/verify_db_and_schema_pipeline.py
Never pushes to GitHub or leaves temporary test rows behind.
"""

import os
import sys
import tempfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
BACKEND_DIR = REPO_ROOT / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from fastapi.testclient import TestClient  # noqa: E402
from app.db.session import init_db, engine, get_database_url  # noqa: E402
from app.main import app  # noqa: E402
from app.registry.itr_schedule_registry import ITRScheduleRegistry  # noqa: E402


def main() -> None:
    db_url = get_database_url()
    is_supabase = ".supabase.co" in db_url or ".supabase.com" in db_url
    mode_label = "SUPABASE_POSTGRES" if is_supabase else f"LOCAL_{engine.dialect.name.upper()}"
    print(f"[1/4] Initializing & migrating database ({mode_label})...")
    init_db()

    client = TestClient(app)
    health_res = client.get("/health/db")
    assert health_res.status_code == 200, f"/health/db failed: {health_res.text}"
    health_data = health_res.json()
    print(
        f"  [OK] DB Connected: dialect={health_data['dialect']}, "
        f"tables={health_data['tables_count']}, migrations={health_data['migrations_applied']}, "
        f"supabase={health_data['supabase_configured']}"
    )

    # Authenticate as CA Partner
    print("[2/4] Authenticating CA session & verifying client persistence roundtrip...")
    auth_res = client.post(
        "/api/auth/session",
        json={"username": "ca.partner@cabharat.demo", "credential": "DemoPartner!2026"},
    )
    assert auth_res.status_code == 200, f"Auth failed: {auth_res.text}"
    client.headers.update({"Authorization": f"Bearer {auth_res.json()['access_token']}"})

    test_pan = "AAAPT9988Z"
    test_id = "cli-verify-db-01"
    try:
        create_res = client.post(
            "/api/clients",
            json={
                "id": test_id,
                "pan": test_pan,
                "name": "DB Verification Taxpayer",
                "legal_type": "INDIVIDUAL",
                "occupation_profile": "SALARIED",
                "category": "Individual - Salaried",
                "recommended_itr": "ITR-1",
                "assessment_year": "2026-27",
            },
        )
        assert create_res.status_code == 200, f"Create client failed: {create_res.text}"

        list_res = client.get("/api/clients")
        assert list_res.status_code == 200
        assert any(c["id"] == test_id for c in list_res.json()), "Created client missing in GET /api/clients!"

        # Verify real-world sample extraction -> canonical schema mapping
        print("[3/4] Testing document extraction -> canonical schema & ITR schedule mapping...")
        sample_form16 = REPO_ROOT / "demo_data" / "CA_Bharat_AI_Demo_Data" / "01_salary" / "upload_first" / "form16_part_a.pdf"
        if sample_form16.is_file():
            with sample_form16.open("rb") as f:
                up_res = client.post(
                    "/api/documents/upload",
                    data={
                        "client_id": test_id,
                        "client_pan": test_pan,
                        "assessment_year": "AY 2026-27",
                        "category": "FORM_16",
                    },
                    files={"file": ("form16_part_a.pdf", f, "application/pdf")},
                )
            assert up_res.status_code == 200, f"Upload failed: {up_res.text}"
            ext_res = client.post("/api/documents/extract-all", json={"client_id": test_id})
            assert ext_res.status_code == 200 and ext_res.json()[0]["processing_status"] == "PARSED"

            wb_res = client.get(f"/api/workbench/client/{test_id}")
            assert wb_res.status_code == 200, f"Canonical workbench mapping failed: {wb_res.text}"
            wb = wb_res.json()
            print(
                f"  [OK] Extraction -> Canonical Workbench mapped: "
                f"Form={wb['selected_itr_form']}, Schedules={len(wb['schedules'])}"
            )

        # Verify ITR schedule registry coverage across ITR-1..ITR-4
        print("[4/4] Verifying ITR Schedule Registry readiness for real schema mapping...")
        for form in ("ITR-1", "ITR-2", "ITR-3", "ITR-4"):
            spec = ITRScheduleRegistry.get_schema_spec(form, "2026-27")
            schedules = ITRScheduleRegistry.get_schedules_for_form(form, "2026-27")
            assert len(schedules) > 0, f"No schedules for {form}"
            print(
                f"  [OK] {form}: version={spec.official_schema_version}, "
                f"official_schema_available={spec.official_schema_available}, schedules={len(schedules)}"
            )
    finally:
        # Clean up temporary verification client cleanly even if assertions fail
        del_res = client.delete(f"/api/clients/{test_id}")
        assert del_res.status_code in (200, 404), f"Cleanup DELETE failed: {del_res.text}"

    print("\nALL DATABASE, MIGRATION, EXTRACTION & SCHEMA CHECKS PASSED.")


if __name__ == "__main__":
    main()
