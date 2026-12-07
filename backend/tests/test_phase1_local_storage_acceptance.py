"""
Phase 01 Acceptance Tests — CA Bharat AI Local Database & Permanent Storage

Verifies:
1. Two synthetic customers with identical names get distinct non-PAN physical folders
2. All 8 AY stage directories created & persisted to SQLite (DBClientProfile, DBTaxCase)
3. Renaming a customer preserves physical folder links and download integrity
4. PDF, XLSX, CSV uploads save atomically with exact original content + SHA-256 + 02_extracted_json artifact
5. Duplicate detection within case (409 when reject_duplicates=true, marked duplicate & non-overwriting by default)
6. Non-overwriting document versioning when corrected statements are uploaded
7. Authorized downloads & strict cross-customer / cross-firm access prevention (403)
8. Full persistence across simulated backend engine restart
9. Strict local-only enforcement (blocks external AI calls & cloud DB fallbacks)
"""

import hashlib
import io
import os
import uuid
from pathlib import Path

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.main import app
from app.db.models import (
    DBClientProfile,
    DBDocumentVersion,
    DBExtractionJob,
    DBGeneratedArtifact,
    DBTaxCase,
    DBUploadedDocument,
)
from app.db.session import Base, get_database_url
from app.parsers.hybrid_extractor import HybridTwoLayerExtractor
from app.services.storage_service import CUSTOMER_STAGE_FOLDERS, PrivateStorageService

client = TestClient(app)


def _register_partner(suffix: str):
    ip = f"10.88.{int(suffix[:2], 16) % 200 + 10}.{int(suffix[2:4], 16) % 200 + 10}"
    res = client.post(
        "/api/auth/register-firm",
        headers={"X-Forwarded-For": ip},
        json={
            "firm_name": f"LocalStorageFirm {suffix}",
            "icai_frn": f"9{suffix[:5].upper()}W",
            "partner_name": f"CA Partner {suffix}",
            "email": f"partner.{suffix}@localfirm.in",
            "password": "LocalPhase1!Password",
        },
    )
    assert res.status_code == 200, res.text
    return res.json()["access_token"], res.json()["firm_id"], ip


def _hdr(tok: str, ip: str):
    return {"Authorization": f"Bearer {tok}", "X-Forwarded-For": ip}


def test_phase1_duplicate_names_storage_upload_versions_security_and_restart(tmp_path, monkeypatch):
    # Use isolated CA_BHARAT_DATA_ROOT without STORAGE_ROOT override so firms/ tree is exercised directly
    local_root = tmp_path / "CA_Bharat_Local_Data"
    monkeypatch.setenv("CA_BHARAT_DATA_ROOT", str(local_root))
    monkeypatch.delenv("STORAGE_ROOT", raising=False)
    monkeypatch.delenv("CA_BHARAT_STORAGE_DIR", raising=False)

    suffix = uuid.uuid4().hex[:6]
    tok_a, firm_a, ip_a = _register_partner(suffix + "a")
    tok_b, firm_b, ip_b = _register_partner(suffix + "b")

    # 1. Create two synthetic customers with the EXACT SAME NAME ("Rahul Sharma")
    # Keep PANs unique per test run using letters + digits [A-Z]{5}[0-9]{4}[A-Z]
    l4 = chr(65 + (int(suffix[:2], 16) % 26))
    l5 = chr(65 + (int(suffix[2:4], 16) % 26))
    pan_1 = f"ABC{l4}{l5}1001A"
    pan_2 = f"ABC{l4}{l5}1002B"

    c1_res = client.post(
        "/api/clients",
        headers=_hdr(tok_a, ip_a),
        json={
            "name": "Rahul Sharma",
            "pan": pan_1,
            "legal_type": "INDIVIDUAL",
            "occupation_profile": "SALARIED",
            "assessment_year": "2026-27",
        },
    )
    assert c1_res.status_code == 200, c1_res.text
    c1 = c1_res.json()

    c2_res = client.post(
        "/api/clients",
        headers=_hdr(tok_a, ip_a),
        json={
            "name": "Rahul Sharma",
            "pan": pan_2,
            "legal_type": "INDIVIDUAL",
            "occupation_profile": "BUSINESS_OWNER",
            "assessment_year": "2026-27",
        },
    )
    assert c2_res.status_code == 200, c2_res.text
    c2 = c2_res.json()

    assert c1["id"] != c2["id"]
    assert pan_1 not in c1["id"]
    assert pan_2 not in c2["id"]

    # Check DB persistence of folders & relationships
    from app.db.session import SessionLocal
    with SessionLocal() as db:
        row1 = db.query(DBClientProfile).filter(DBClientProfile.id == c1["id"]).first()
        row2 = db.query(DBClientProfile).filter(DBClientProfile.id == c2["id"]).first()
        case1 = db.query(DBTaxCase).filter(DBTaxCase.id == c1["active_case_id"]).first()
        case2 = db.query(DBTaxCase).filter(DBTaxCase.id == c2["active_case_id"]).first()

        assert row1.storage_folder_slug != row2.storage_folder_slug
        assert row1.storage_folder_path != row2.storage_folder_path
        assert pan_1 not in row1.storage_folder_slug
        assert pan_2 not in row2.storage_folder_slug
        assert Path(row1.storage_folder_path).exists()
        assert Path(row2.storage_folder_path).exists()
        assert Path(case1.storage_case_path).exists()
        assert Path(case2.storage_case_path).exists()

        # Verify all 8 AY_2026_27 subdirectories created for both
        for cpath in (case1.storage_case_path, case2.storage_case_path):
            assert "AY_2026_27" in cpath
            for st in CUSTOMER_STAGE_FOLDERS:
                assert (Path(cpath) / st).is_dir(), f"Missing stage dir {st} under {cpath}"

    # 2. Upload actual sample PDF (Customer 1) + CSV/XLSX (Customer 2) with path traversal test in filename
    sample_pdf_path = Path("backend/sample_data/government_employee_20l/upload_first/04_Form_26AS_Initial.pdf")
    corrected_pdf_path = Path("backend/sample_data/government_employee_20l/follow_up/04_Form_26AS_Corrected.pdf")
    shop_xlsx_path = Path("demo_data/CA_Bharat_AI_Demo_Data/02_shopkeeper/upload_first/sales_register.xlsx")

    pdf_bytes = sample_pdf_path.read_bytes()
    corr_bytes = corrected_pdf_path.read_bytes()
    xlsx_bytes = shop_xlsx_path.read_bytes()
    csv_bytes = b"date,invoice_no,amount\n2025-05-01,INV-01,15000\n2025-05-02,INV-02,22500\n"

    up1 = client.post(
        "/api/documents/upload",
        headers=_hdr(tok_a, ip_a),
        data={"client_id": c1["id"], "case_id": c1["active_case_id"], "category": "FORM_26AS"},
        files={"file": ("../../traversal_test/Form26AS_Initial.pdf", io.BytesIO(pdf_bytes), "application/pdf")},
    )
    assert up1.status_code == 200, up1.text
    d1 = up1.json()
    assert d1["file_hash_sha256"] == hashlib.sha256(pdf_bytes).hexdigest()
    assert d1["original_filename"] == "Form26AS_Initial.pdf"
    assert d1["version_number"] == 1
    assert d1["is_duplicate"] is False
    assert "01_original_documents" in d1["storage_path"]
    assert Path(d1["storage_path"]).read_bytes() == pdf_bytes
    assert Path(d1["extracted_json_path"]).exists()
    assert "02_extracted_json" in d1["extracted_json_path"]

    # Reject disallowed extension cleanly
    bad_up = client.post(
        "/api/documents/upload",
        headers=_hdr(tok_a, ip_a),
        data={"client_id": c1["id"], "case_id": c1["active_case_id"], "category": "OTHER_PROOF"},
        files={"file": ("malware.exe", io.BytesIO(b"MZ..."), "application/octet-stream")},
    )
    assert bad_up.status_code == 400

    # Upload CSV & XLSX to Customer 2 (stored cleanly in Customer 2's separate folder)
    up2_csv = client.post(
        "/api/documents/upload",
        headers=_hdr(tok_a, ip_a),
        data={"client_id": c2["id"], "case_id": c2["active_case_id"], "category": "BUSINESS_RECORD"},
        files={"file": ("sales.csv", io.BytesIO(csv_bytes), "text/csv")},
    )
    assert up2_csv.status_code == 200, up2_csv.text
    assert Path(up2_csv.json()["storage_path"]).read_bytes() == csv_bytes

    up2_xlsx = client.post(
        "/api/documents/upload",
        headers=_hdr(tok_a, ip_a),
        data={"client_id": c2["id"], "case_id": c2["active_case_id"], "category": "BUSINESS_RECORD"},
        files={"file": ("sales_register.xlsx", io.BytesIO(xlsx_bytes), "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
    )
    assert up2_xlsx.status_code == 200, up2_xlsx.text
    assert Path(up2_xlsx.json()["storage_path"]).read_bytes() == xlsx_bytes
    assert Path(up2_xlsx.json()["storage_path"]).parent != Path(d1["storage_path"]).parent

    # 3. Duplicate detection (reject_duplicates=true -> 409, default -> marked duplicate without overwriting disk)
    dup_409 = client.post(
        "/api/documents/upload",
        headers=_hdr(tok_a, ip_a),
        data={
            "client_id": c1["id"],
            "case_id": c1["active_case_id"],
            "category": "FORM_26AS",
            "reject_duplicates": "true",
        },
        files={"file": ("Form26AS_Duplicate.pdf", io.BytesIO(pdf_bytes), "application/pdf")},
    )
    assert dup_409.status_code == 409

    dup_mark = client.post(
        "/api/documents/upload",
        headers=_hdr(tok_a, ip_a),
        data={"client_id": c1["id"], "case_id": c1["active_case_id"], "category": "FORM_26AS"},
        files={"file": ("Form26AS_Duplicate.pdf", io.BytesIO(pdf_bytes), "application/pdf")},
    )
    assert dup_mark.status_code == 200
    assert dup_mark.json()["is_duplicate"] is True
    assert dup_mark.json()["duplicate_of_doc_id"] == d1["id"]

    # 4. Upload corrected statement -> preserves v1 untouched & records v2
    up1_v2 = client.post(
        "/api/documents/upload",
        headers=_hdr(tok_a, ip_a),
        data={"client_id": c1["id"], "case_id": c1["active_case_id"], "category": "FORM_26AS"},
        files={"file": ("Form26AS_Corrected.pdf", io.BytesIO(corr_bytes), "application/pdf")},
    )
    assert up1_v2.status_code == 200, up1_v2.text
    d1_v2 = up1_v2.json()
    assert d1_v2["version_number"] == 2
    assert d1_v2["parent_document_id"] == d1["id"]
    assert d1_v2["is_latest_version"] is True
    assert d1_v2["storage_path"] != d1["storage_path"]
    assert Path(d1["storage_path"]).read_bytes() == pdf_bytes
    assert Path(d1_v2["storage_path"]).read_bytes() == corr_bytes

    # 5. Customer rename must NOT break document storage paths or downloads
    rename_res = client.post(
        "/api/clients",
        headers=_hdr(tok_a, ip_a),
        json={
            "id": c1["id"],
            "name": "Rahul Kumar Sharma",
            "pan": pan_1,
            "legal_type": "INDIVIDUAL",
            "occupation_profile": "SALARIED",
        },
    )
    assert rename_res.status_code == 200
    dl_ok = client.get(f"/api/documents/{d1['id']}/download", headers=_hdr(tok_a, ip_a))
    assert dl_ok.status_code == 200
    assert dl_ok.content == pdf_bytes

    # 6. Cross-firm & Cross-customer access prevention
    cross_dl = client.get(f"/api/documents/{d1['id']}/download", headers=_hdr(tok_b, ip_b))
    assert cross_dl.status_code == 403
    cross_list = client.get(f"/api/documents/client/{c2['id']}", headers=_hdr(tok_b, ip_b))
    assert cross_list.status_code == 403

    # Create portal client token for Customer 1 and confirm Customer 1 cannot read Customer 2's docs
    inv = client.post(
        f"/api/firm/clients/{c1['id']}/invite",
        headers=_hdr(tok_a, ip_a),
        json={"email": f"rahul1.{suffix}@example.in"},
    )
    assert inv.status_code == 200, inv.text
    inv_tok = inv.json()["invite_token"]
    acc = client.post(
        "/api/auth/invitations/accept",
        headers={"X-Forwarded-For": ip_a},
        json={"token": inv_tok, "password": "ClientPortal!2026"},
    )
    assert acc.status_code == 200, acc.text
    cli1_tok = acc.json()["access_token"]
    assert client.get(f"/api/documents/{up2_csv.json()['id']}/download", headers=_hdr(cli1_tok, ip_a)).status_code == 403

    # 7. Persistence across simulated backend DB engine restart
    db_url = get_database_url()
    check_engine = create_engine(db_url, connect_args={"check_same_thread": False})
    CheckSession = sessionmaker(bind=check_engine)
    with CheckSession() as fresh_db:
        persisted_docs = (
            fresh_db.query(DBUploadedDocument)
            .filter(DBUploadedDocument.client_id == c1["id"])
            .all()
        )
        persisted_vers = (
            fresh_db.query(DBDocumentVersion)
            .filter(DBDocumentVersion.client_id == c1["id"])
            .all()
        )
        persisted_jobs = (
            fresh_db.query(DBExtractionJob)
            .filter(DBExtractionJob.client_id == c1["id"])
            .all()
        )
        persisted_arts = (
            fresh_db.query(DBGeneratedArtifact)
            .filter(DBGeneratedArtifact.client_id == c1["id"])
            .all()
        )
        assert len(persisted_docs) == 3  # v1, duplicate, v2
        assert len(persisted_vers) == 2  # immutable v1 & v2
        assert len(persisted_jobs) >= 2
        assert len(persisted_arts) >= 2
    check_engine.dispose()


def test_phase1_local_only_disables_external_ai_and_cloud_db(monkeypatch):
    # Even if external AI keys exist in env, LOCAL_ONLY_MODE/DISABLE_EXTERNAL_AI must block outbound transmission
    monkeypatch.setenv("GEMINI_API_KEY", "fake-key-should-never-be-sent")
    monkeypatch.setenv("GROQ_API_KEY", "fake-groq-should-never-be-sent")
    monkeypatch.setenv("LOCAL_ONLY_MODE", "true")
    monkeypatch.setenv("DISABLE_EXTERNAL_AI", "true")

    import httpx
    called = []
    monkeypatch.setattr(httpx, "post", lambda *a, **kw: called.append(a))

    llm_out, engine_tag = HybridTwoLayerExtractor._layer1_optional_llm(
        "BANK_STATEMENT",
        "Sample bank statement text with salary credit INR 150000 and closing balance 450000.",
    )
    assert llm_out is None
    assert engine_tag == "PYTHON_LAYOUT_PARSER"
    assert called == []

    # Cloud DB URLs blocked when LOCAL_ONLY_MODE=true
    monkeypatch.setenv("DATABASE_URL", "postgresql://user:pass@db.supabase.co:5432/postgres")
    monkeypatch.delenv("ALLOW_SUPABASE", raising=False)
    resolved_url = get_database_url()
    assert resolved_url.startswith("sqlite:///")
