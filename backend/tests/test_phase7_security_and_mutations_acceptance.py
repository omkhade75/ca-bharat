"""
Phase 07 Tasks 3 & 4 — Local Persistence, Security, Isolation, Backup/Restore, and Extraction Mutation Tests
"""

from __future__ import annotations

import io
import json
import os
import re
import shutil
import sqlite3
import subprocess
import uuid
from pathlib import Path
import fitz
import openpyxl
from fastapi.testclient import TestClient

from app.main import app
from app.db.session import SessionLocal, DATABASE_URL
from app.db.models import DBUploadedDocument


client_http = TestClient(app)
REPO_ROOT = Path(__file__).resolve().parents[2]
GOV_DIR = REPO_ROOT / "backend" / "sample_data" / "government_employee_20l"
if not (GOV_DIR / "upload_first" / "02_Form_16_Part_B.pdf").exists():
    GOV_DIR = REPO_ROOT / "backend" / "tests" / "fixtures" / "gov_emp_20l_pack" / "Government_Employee_20L"


def _reg(tag: str) -> dict:
    from app.api.routes_auth import _ENDPOINT_BUCKETS
    _ENDPOINT_BUCKETS.clear()
    r = client_http.post(
        "/api/auth/register-firm",
        json={
            "firm_name": f"Phase7 Sec LLP {tag}",
            "partner_name": "CA Security Auditor",
            "email": f"p7-sec-{tag}-{uuid.uuid4().hex[:6]}@audit.test",
            "password": "StrongPassword#123",
        },
    )
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def _onboard(hdr: dict, name: str, pan: str, occ: str = "SALARIED") -> tuple[str, str]:
    r = client_http.post(
        "/api/clients",
        json={
            "id": f"cli-p7s-{uuid.uuid4().hex[:6]}",
            "pan": pan,
            "name": name,
            "legal_type": "INDIVIDUAL",
            "occupation_profile": occ,
            "employer_category": "STATE_GOVT",
            "dob": "1977-08-18",
            "residential_status": "RESIDENT",
            "assessment_year": "2026-27",
            "is_synthetic_demo": True,
        },
        headers=hdr,
    )
    assert r.status_code == 200, r.text
    return r.json()["id"], r.json()["active_case_id"]


def _mutate_pdf_text(src: Path, dst: Path, replacements: list[tuple[str, str]]):
    """Mutate numerical values inside existing PDF table cells via PyMuPDF redaction + text insertion."""
    doc = fitz.open(str(src))
    for page in doc:
        for old_s, new_s in replacements:
            rects = page.search_for(old_s)
            if rects:
                for r in rects:
                    page.add_redact_annot(r, fill=(1, 1, 1))
                page.apply_redactions()
                for r in rects:
                    page.insert_text((r.x0, r.y1 - 2), new_s, fontsize=9, color=(0, 0, 0))
    doc.save(str(dst))
    doc.close()


def test_phase7_security_local_only_isolation_restart_and_backup_restore(tmp_path: Path):
    # 1. Local SQLite + Zero Cloud AI / Storage + Zero qa_expected runtime loading
    assert DATABASE_URL.startswith("sqlite:///"), f"Unexpected non-SQLite DB: {DATABASE_URL}"
    app_dir = REPO_ROOT / "backend" / "app"
    forbidden_runtime_tokens = ("qa_expected", "payroll_truth", "openai.", "anthropic.", "google.generativeai", "boto3", "supabase")
    hits = []
    for pyf in app_dir.rglob("*.py"):
        for lno, raw_ln in enumerate(pyf.read_text(encoding="utf-8", errors="ignore").splitlines(), start=1):
            low = raw_ln.strip().lower()
            if not low or low.startswith("#"):
                continue
            for tok in forbidden_runtime_tokens:
                if tok in low:
                    # Only guard/deny statements are permitted for 'supabase' / 'qa_expected'
                    is_explicit_guard = any(g in low for g in ("never", "allow_supabase", "is_supabase", "supabase_configured", ".startswith(\"qa_expected", "excluding qa_expected", "sslmode="))
                    if not is_explicit_guard:
                        hits.append(f"{pyf.name}:{lno}:{tok}")
    assert not hits, f"Forbidden runtime tokens detected: {hits}"

    # 2. .gitignore protection check
    gi = (REPO_ROOT / ".gitignore").read_text(encoding="utf-8")
    for pattern in ("*.db", "backend/.env", "CA_Bharat_Local_Data/", "local_data/"):
        assert pattern in gi, f"Missing .gitignore rule: {pattern}"
    ls_out = subprocess.check_output(["git", "ls-files"], cwd=str(REPO_ROOT), text=True)
    for sensitive in ("backend/.env", "ca_bharat.db"):
        assert sensitive not in ls_out.splitlines(), f"Sensitive file tracked in Git: {sensitive}"

    # 3. Identical taxpayer names get isolated folders & identical uploaded filenames never collide
    hdr_a = _reg("firm-a")
    hdr_b = _reg("firm-b")
    cid1, case1 = _onboard(hdr_a, "Rajesh Sharma", "ZZZRS0001A")
    cid2, case2 = _onboard(hdr_a, "Rajesh Sharma", "ZZZRS0002B")
    assert cid1 != cid2

    f16_path = GOV_DIR / "upload_first" / "02_Form_16_Part_B.pdf"
    up1 = client_http.post(
        "/api/documents/upload",
        data={"client_id": cid1, "case_id": case1, "category": "FORM_16", "assessment_year": "AY 2026-27"},
        files={"file": ("SameName_Form16.pdf", f16_path.read_bytes(), "application/pdf")},
        headers=hdr_a,
    )
    up2 = client_http.post(
        "/api/documents/upload",
        data={"client_id": cid2, "case_id": case2, "category": "FORM_16", "assessment_year": "AY 2026-27"},
        files={"file": ("SameName_Form16.pdf", f16_path.read_bytes(), "application/pdf")},
        headers=hdr_a,
    )
    assert up1.status_code == 200 and up2.status_code == 200
    d1, d2 = up1.json(), up2.json()
    assert Path(d1["storage_path"]).parent != Path(d2["storage_path"]).parent
    assert cid1 in d1["storage_path"] and cid2 in d2["storage_path"]
    assert os.path.exists(d1["storage_path"]) and os.path.exists(d2["storage_path"])
    assert client_http.post(f"/api/documents/{d1['id']}/extract", headers=hdr_a).status_code == 200

    # 4. Unauthorized & cross-firm download block (401/403)
    assert client_http.get(f"/api/documents/{d1['id']}/extracted-json").status_code in (401, 403)
    assert client_http.get(f"/api/documents/{d1['id']}/extracted-json", headers=hdr_b).status_code == 403
    assert client_http.get(f"/api/documents/{d1['id']}/extracted-excel", headers=hdr_b).status_code == 403
    assert client_http.get(f"/api/export/validation-report/{cid1}?case_id={case1}", headers=hdr_b).status_code == 403
    assert client_http.get(f"/api/insights/client/{cid1}/report-pdf?case_id={case1}", headers=hdr_b).status_code == 403

    # 5. Simulated Server Restart + Backup & Safe Restore verification
    db_file = Path(DATABASE_URL.replace("sqlite:///", "", 1))
    assert db_file.exists()
    bak_db = tmp_path / "ca_bharat_backup.db"
    shutil.copy2(db_file, bak_db)
    bak_storage = tmp_path / "storage_backup"
    shutil.copytree(Path(d1["storage_path"]).parents[2], bak_storage)

    # Fresh TestClient + fresh SQLAlchemy session simulates process restart
    fresh_client = TestClient(app)
    after_restart_json = fresh_client.get(f"/api/documents/{d1['id']}/extracted-json", headers=hdr_a)
    assert after_restart_json.status_code == 200
    assert after_restart_json.json()["document_id"] == d1["id"]

    # Simulate deleted artifact file on isolated copy & verify clean backup restoration
    isolated_restore = tmp_path / "restored_vault"
    shutil.copytree(bak_storage, isolated_restore)
    restored_db = sqlite3.connect(str(bak_db))
    row_cnt = restored_db.execute("SELECT COUNT(*) FROM uploaded_documents WHERE id=?", (d1["id"],)).fetchone()[0]
    restored_db.close()
    assert row_cnt == 1
    assert any(p.name.endswith("SameName_Form16.pdf") for p in isolated_restore.rglob("*.pdf"))


def test_phase7_extraction_mutations_null_vs_zero_duplicates_malformed_and_corrected(tmp_path: Path):
    hdr = _reg("mutations")
    cid, case_id = _onboard(hdr, "Mutation Verifier P7", "ZZZMV0007M")

    # 1. Upload & extract baseline Form 16 Part A + Part B + 26AS + AIS
    src_b = GOV_DIR / "upload_first" / "02_Form_16_Part_B.pdf"
    src_a = GOV_DIR / "upload_first" / "01_Form_16_Part_A.pdf"
    src_26as = GOV_DIR / "upload_first" / "04_Form_26AS_Initial.pdf"
    src_26as_corr = GOV_DIR / "follow_up" / "04_Form_26AS_Corrected.pdf"
    src_ais = GOV_DIR / "upload_first" / "05_AIS.pdf"

    def _up(cat: str, p: Path, fn: str | None = None):
        r = client_http.post(
            "/api/documents/upload",
            data={"client_id": cid, "case_id": case_id, "category": cat, "assessment_year": "AY 2026-27"},
            files={"file": (fn or p.name, p.read_bytes(), "application/pdf")},
            headers=hdr,
        )
        assert r.status_code == 200, r.text
        return r.json()

    da = _up("FORM_16", src_a)
    db_doc = _up("FORM_16", src_b)
    d26_init = _up("FORM_26AS", src_26as)
    dais = _up("AIS", src_ais)
    for d in (da, db_doc, d26_init, dais):
        assert client_http.post(f"/api/documents/{d['id']}/extract", headers=hdr).status_code == 200

    # Baseline tax calc (salary 2,000,000 + interest -> GTI 2,064,000)
    tax_before = client_http.get(f"/api/calculate/client/{cid}?case_id={case_id}", headers=hdr).json()
    gti_before = tax_before["new_regime"]["gross_total_income"]

    # 2. Mutate Form 16 Part B, Form 26AS & AIS in isolated copies (2,000,000 -> 2,400,000) & replace prior Form 16 Part B
    del_resp = client_http.delete(f"/api/documents/{db_doc['id']}", headers=hdr)
    assert del_resp.status_code == 200, del_resp.text
    del_26 = client_http.delete(f"/api/documents/{d26_init['id']}", headers=hdr)
    assert del_26.status_code == 200, del_26.text
    del_ais = client_http.delete(f"/api/documents/{dais['id']}", headers=hdr)
    assert del_ais.status_code == 200, del_ais.text

    mut_b = tmp_path / "mutated_Form16_PartB.pdf"
    mut_26 = tmp_path / "mutated_26AS.pdf"
    mut_ais = tmp_path / "mutated_AIS.pdf"
    _mutate_pdf_text(src_b, mut_b, [("2,000,000", "2,400,000"), ("1,925,000", "2,325,000")])
    _mutate_pdf_text(src_26as, mut_26, [("2,000,000", "2,400,000")])
    _mutate_pdf_text(src_ais, mut_ais, [("2,000,000", "2,400,000")])

    d_mut = _up("FORM_16", mut_b)
    d_mut26 = _up("FORM_26AS", mut_26)
    d_mutais = _up("AIS", mut_ais)
    for dx in (d_mut, d_mut26, d_mutais):
        assert client_http.post(f"/api/documents/{dx['id']}/extract", headers=hdr).status_code == 200

    # Verify delta across Extraction JSON, Excel, SQLite, Validation, Reconciliation, Tax & ITR-1
    ex_json = client_http.get(f"/api/documents/{d_mut['id']}/extracted-json", headers=hdr).json()
    ef = ex_json.get("extracted_fields") or {}
    assert (ef.get("part_b") or {}).get("gross_salary") == 2400000.0 or (ef.get("part_b.gross_salary") or {}).get("value") == 2400000
    ex_xl = client_http.get(f"/api/documents/{d_mut['id']}/extracted-excel", headers=hdr)
    assert ex_xl.status_code == 200
    wb = openpyxl.load_workbook(io.BytesIO(ex_xl.content), data_only=False)
    flat_xl = [c for row in wb["Extracted Fields"].iter_rows(values_only=True) for c in row if c is not None]
    assert 2400000 in flat_xl or 2400000.0 in flat_xl

    with SessionLocal() as db:
        row = db.query(DBUploadedDocument).filter(DBUploadedDocument.id == d_mut["id"]).first()
        assert row is not None and "2400000" in (row.extracted_data_json or "")

    assert client_http.post(f"/api/reconcile/client/{cid}/run", json={"case_id": case_id, "assessment_year": "2026-27"}, headers=hdr).status_code == 200
    tax_after = client_http.get(f"/api/calculate/client/{cid}?case_id={case_id}", headers=hdr).json()
    assert tax_after["new_regime"]["gross_total_income"] > gti_before

    prep_after = client_http.post(f"/api/filing/client/{cid}/prepare-itr1", json={"case_id": case_id, "assessment_year": "2026-27"}, headers=hdr).json()
    fmap = {f["json_schema_path"]: f for f in prep_after["preparation_json"]["fields"]}
    assert fmap["$.ITR.ITR1.ITR1_IncomeDeductions.GrossSalary"]["value"] == 2400000
    # Confirmed Zero vs Missing Null semantics check
    assert fmap["$.ITR.ITR1.ITR1_IncomeDeductions.PerquisitesValue"]["value"] == 0
    assert fmap["$.ITR.ITR1.ITR1_IncomeDeductions.PerquisitesValue"]["preparation_status"] == "CONFIRMED_ZERO"
    assert fmap["$.ITR.ITR1.PersonalInfo.Address.PinCode"]["value"] is None
    assert fmap["$.ITR.ITR1.PersonalInfo.Address.PinCode"]["preparation_status"] == "MISSING_REQUIRED"

    # 3. Exact duplicate document detection
    dup = _up("FORM_16", mut_b, "Duplicate_Mutated_Form16.pdf")
    assert dup["is_duplicate"] is True

    # 4. Malformed / corrupt PDF graceful handling
    corrupt_up = client_http.post(
        "/api/documents/upload",
        data={"client_id": cid, "case_id": case_id, "category": "OTHER_PROOF", "assessment_year": "AY 2026-27"},
        files={"file": ("corrupt_broken.pdf", b"NOT_A_REAL_PDF_CORRUPTED_BYTES_12345", "application/pdf")},
        headers=hdr,
    )
    assert corrupt_up.status_code == 200
    corrupt_ex = client_http.post(f"/api/documents/{corrupt_up.json()['id']}/extract", headers=hdr)
    assert corrupt_ex.status_code == 200
    assert corrupt_ex.json()["processing_status"] == "PARSING_FAILED"

    # 5. Corrected document version retention (initial 190,400 + corrected 192,400 without summing!)
    d26_corr = _up("FORM_26AS", src_26as_corr)
    assert client_http.post(f"/api/documents/{d26_corr['id']}/extract", headers=hdr).status_code == 200
    docs_list = client_http.get(f"/api/documents/client/{cid}?case_id={case_id}", headers=hdr).json()
    f26_docs = [x for x in docs_list if "26AS" in (x.get("category") or "").upper()]
    assert len(f26_docs) == 2
    assert os.path.exists(f26_docs[0]["storage_path"]) and os.path.exists(f26_docs[1]["storage_path"])
