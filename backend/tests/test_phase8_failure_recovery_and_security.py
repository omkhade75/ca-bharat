"""
Phase 08 Sections 2, 3, 4, 5, 7, 8, 10, 11, 13 & 14 —
Upload Security, 4-Level Duplicate & Revision Resolution, Registries,
11-Control Finalization Gate, Failure/Chaos Recovery, and Secret-Safe Audit Logs.
"""

from __future__ import annotations

import os
import uuid
from pathlib import Path
from unittest.mock import patch
import fitz
from fastapi.testclient import TestClient

from app.main import app
from app.db.session import SessionLocal
from app.db.models import DBAuditLog, DBUploadedDocument
from app.services.storage_service import PrivateStorageService


client_http = TestClient(app)


def _reg(tag: str) -> dict:
    from app.api.routes_auth import _ENDPOINT_BUCKETS
    _ENDPOINT_BUCKETS.clear()
    r = client_http.post(
        "/api/auth/register-firm",
        json={
            "firm_name": f"Phase8 Chaos LLP {tag}",
            "partner_name": "CA Recovery Partner",
            "email": f"p8-ch-{tag}-{uuid.uuid4().hex[:6]}@audit.test",
            "password": "StrongPassword#123",
        },
    )
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def _onboard(hdr: dict, name: str, pan: str, legal_type: str = "INDIVIDUAL", synth: bool = False) -> tuple[str, str]:
    r = client_http.post(
        "/api/clients",
        json={
            "id": f"cli-p8c-{uuid.uuid4().hex[:6]}",
            "pan": pan,
            "name": name,
            "legal_type": legal_type,
            "occupation_profile": "SALARIED" if legal_type == "INDIVIDUAL" else "BUSINESS_OWNER",
            "residential_status": "RESIDENT",
            "assessment_year": "2026-27",
            "is_synthetic_demo": synth,
        },
        headers=hdr,
    )
    assert r.status_code == 200, r.text
    return r.json()["id"], r.json()["active_case_id"]


def _make_pdf(path: Path, lines: list[str], meta_tag: str = "v1"):
    doc = fitz.open()
    pg = doc.new_page(width=595, height=842)
    y = 50
    for ln in lines:
        pg.insert_text((40, y), ln, fontsize=10)
        y += 20
    doc.set_metadata({"title": f"Form16 {meta_tag}", "subject": meta_tag})
    doc.save(str(path))
    doc.close()


def test_phase8_upload_security_pan_mismatch_4level_duplicates_and_revisions(tmp_path: Path):
    hdr = _reg("dup-rev")
    pan_a = "AAAAA1111A"
    cid, case_id = _onboard(hdr, "Ananya Iyer", pan_a)

    # 1. Hard-block disguised executable & HTML script uploads even with .pdf extension
    bad_exe = client_http.post(
        "/api/documents/upload",
        data={"client_id": cid, "case_id": case_id, "category": "FORM_16", "assessment_year": "AY 2026-27"},
        files={"file": ("malware_disguised.pdf", b"MZ\x90\x00\x03\x00\x00\x00THIS_IS_EXE", "application/pdf")},
        headers=hdr,
    )
    assert bad_exe.status_code == 400
    assert "executable" in bad_exe.json()["detail"].lower()

    bad_html = client_http.post(
        "/api/documents/upload",
        data={"client_id": cid, "case_id": case_id, "category": "FORM_16", "assessment_year": "AY 2026-27"},
        files={"file": ("xss_trap.pdf", b"<script>alert(1)</script>", "application/pdf")},
        headers=hdr,
    )
    assert bad_html.status_code == 400

    # 2. Upload Form 16 belonging to ANOTHER taxpayer (BBBBB2222B) -> never silently trusted; flagged REVIEW_REQUIRED + pan_mismatch
    wrong_pan_pdf = tmp_path / "wrong_pan_f16.pdf"
    _make_pdf(wrong_pan_pdf, [
        "FORM NO. 16 — PART B",
        "PAN of Employee : BBBBB2222B   TAN of Employer : DELA12345Z",
        "Certificate Reference : CERT-WRONG-99",
        "Assessment Year : 2026-27",
        "Salary under section 17(1) : Rs. 15,00,000.00",
    ])
    up_wp = client_http.post(
        "/api/documents/upload",
        data={"client_id": cid, "case_id": case_id, "category": "FORM_16", "assessment_year": "AY 2026-27"},
        files={"file": (wrong_pan_pdf.name, wrong_pan_pdf.read_bytes(), "application/pdf")},
        headers=hdr,
    )
    assert up_wp.status_code == 200
    rec_wp = up_wp.json()
    assert rec_wp["pan_mismatch"] is True
    assert rec_wp["extracted_data"].get("document_state") == "REVIEW_REQUIRED"

    # Reject wrong-PAN doc before valid upload tests
    assert client_http.patch(
        f"/api/documents/{rec_wp['id']}/status",
        json={"ca_review_status": "REJECTED", "review_notes": "Belongs to another taxpayer"},
        headers=hdr,
    ).status_code == 200

    # 3. 4-Level Duplicate & Revision Resolution
    f1_v1 = tmp_path / "ananya_26as_initial.pdf"
    _make_pdf(f1_v1, [
        "TRACES FORM 26AS - INITIAL STATEMENT",
        f"Assessee PAN : {pan_a}   Assessment Year : 2026-27",
        "Deductor : ABC Tech Ltd | TAN : DELA12345Z | Total Amount Credited : Rs. 10,00,000.00",
        "| Total Tax Deducted : Rs. 80,000.00 | Total Tax Deposited : Rs. 80,000.00",
    ], meta_tag="original")
    d_orig = client_http.post(
        "/api/documents/upload",
        data={"client_id": cid, "case_id": case_id, "category": "FORM_26AS", "assessment_year": "AY 2026-27"},
        files={"file": (f1_v1.name, f1_v1.read_bytes(), "application/pdf")},
        headers=hdr,
    ).json()

    # Level 1: Exact file hash under different filename -> ALREADY_UPLOADED
    d_lvl1 = client_http.post(
        "/api/documents/upload",
        data={"client_id": cid, "case_id": case_id, "category": "FORM_26AS", "assessment_year": "AY 2026-27"},
        files={"file": ("renamed_copy_26as.pdf", f1_v1.read_bytes(), "application/pdf")},
        headers=hdr,
    ).json()
    assert d_lvl1["is_duplicate"] is True
    assert d_lvl1["duplicate_level"] == "LEVEL_1_EXACT_HASH"
    assert d_lvl1["duplicate_label"] == "Already uploaded"

    # Level 2: Re-exported PDF (different SHA-256 metadata/bytes, same financial content) -> POSSIBLE_DUPLICATE
    f1_rescan = tmp_path / "ananya_26as_rescan.pdf"
    _make_pdf(f1_rescan, [
        "TRACES FORM 26AS - INITIAL STATEMENT",
        f"Assessee PAN : {pan_a}   Assessment Year : 2026-27",
        "Deductor : ABC Tech Ltd | TAN : DELA12345Z | Total Amount Credited : Rs. 10,00,000.00",
        "| Total Tax Deducted : Rs. 80,000.00 | Total Tax Deposited : Rs. 80,000.00",
    ], meta_tag="rescan-reexport-different-sha")
    assert f1_rescan.read_bytes() != f1_v1.read_bytes()
    d_lvl2 = client_http.post(
        "/api/documents/upload",
        data={"client_id": cid, "case_id": case_id, "category": "FORM_26AS", "assessment_year": "AY 2026-27"},
        files={"file": (f1_rescan.name, f1_rescan.read_bytes(), "application/pdf")},
        headers=hdr,
    ).json()
    assert d_lvl2["is_duplicate"] is True
    assert d_lvl2["duplicate_level"] == "LEVEL_2_NORMALIZED_CONTENT"
    assert d_lvl2["duplicate_label"] == "Possible duplicate"

    # Level 3: Corrected Form 26AS with changed TDS (80,000 -> 95,000) -> Revised document + field diff + Supersede resolution
    f1_corr = tmp_path / "ananya_26as_corrected.pdf"
    _make_pdf(f1_corr, [
        "TRACES FORM 26AS - CORRECTED STATEMENT",
        f"Assessee PAN : {pan_a}   Assessment Year : 2026-27",
        "Deductor : ABC Tech Ltd | TAN : DELA12345Z | Total Amount Credited : Rs. 10,00,000.00",
        "| Total Tax Deducted : Rs. 95,000.00 | Total Tax Deposited : Rs. 95,000.00",
    ], meta_tag="corrected")
    d_corr = client_http.post(
        "/api/documents/upload",
        data={"client_id": cid, "case_id": case_id, "category": "FORM_26AS", "assessment_year": "AY 2026-27"},
        files={"file": (f1_corr.name, f1_corr.read_bytes(), "application/pdf")},
        headers=hdr,
    ).json()
    assert d_corr["duplicate_level"] == "LEVEL_3_DOCUMENT_IDENTITY"
    assert d_corr["duplicate_label"] == "Revised document"
    assert d_corr["supersedes_doc_id"] == d_orig["id"]
    assert any(diff["field"] == "form26as.total_tds_credit_claimed" and diff["old_value"] == 80000.0 and diff["new_value"] == 95000.0 for diff in (d_corr["revision_diff"] or []))

    # CA accepts revision & supersedes previous -> old becomes SUPERSEDED, new becomes CA_REVIEWED
    res_rev = client_http.post(
        f"/api/documents/{d_corr['id']}/resolve-revision",
        json={"action": "ACCEPT_REVISION_SUPERSEDE_PREVIOUS", "target_previous_doc_id": d_orig["id"], "ca_notes": "Accepting corrected 26AS Q4 update"},
        headers=hdr,
    )
    assert res_rev.status_code == 200, res_rev.text
    assert res_rev.json()["processing_status"] == "CA_REVIEWED"

    all_docs = {x["id"]: x for x in client_http.get(f"/api/documents/client/{cid}?case_id={case_id}", headers=hdr).json()}
    assert all_docs[d_orig["id"]]["processing_status"] == "SUPERSEDED"
    assert all_docs[d_orig["id"]]["is_latest_version"] is False


def test_phase8_registries_finalization_gate_chaos_and_production_auth(tmp_path: Path):
    hdr = _reg("reg-gate")

    # 1. Registries & Offline Verification
    cov = client_http.get("/api/filing/document-coverage", headers=hdr)
    assert cov.status_code == 200
    assert cov.json()["total_categories"] == 20

    mat = client_http.get("/api/filing/itr-support-matrix", headers=hdr)
    assert mat.status_code == 200
    assert mat.json()["production_supported_forms"] == ["ITR-1"]
    assert set(["ITR-2", "ITR-3", "ITR-4", "ITR-5", "ITR-6", "ITR-7"]).issubset(set(mat.json()["unsupported_or_preview_forms"]))

    ver = client_http.post("/api/filing/statutory-resources/verify-local?assessment_year=2026-27", headers=hdr)
    assert ver.status_code == 200
    assert ver.json()["verification_mode"] == "LOCAL_OFFLINE_SHA256_ONLY"
    assert ver.json()["external_network_transmission"] is False

    # 2. Finalization Gate blocks incomplete & synthetic & corporate cases
    cid_corp, case_corp = _onboard(hdr, "Blocked Corp Pvt Ltd", "AABCB0001C", legal_type="COMPANY", synth=False)
    gate_corp = client_http.get(f"/api/filing/client/{cid_corp}/finalization-gate?case_id={case_corp}", headers=hdr).json()
    assert gate_corp["ready_for_filing"] is False
    assert any("SUPPORTED_CALCULATIONS" in b or "ITR_ELIGIBILITY_AND_SUPPORT" in b for b in gate_corp["blocking_reasons"])

    # 3. Simulated Disk-Full (ENOSPC) failure on upload -> fails safely without partial file or SQLite corruption
    cid_real, case_real = _onboard(hdr, "Failure Resilience Case", "ABCFP1234K", synth=False)
    valid_pdf = tmp_path / "diskfull.pdf"
    _make_pdf(valid_pdf, ["FORM NO. 16", "PAN of Employee : ABCFP1234K", "Salary under section 17(1) : Rs. 10,00,000.00"])
    with patch.object(PrivateStorageService, "save_private_file", side_effect=OSError(28, "No space left on device")):
        # FastAPI unhandled OSError vs StorageIntegrityError; ensure client stays intact cleanly
        try:
            resp = client_http.post(
                "/api/documents/upload",
                data={"client_id": cid_real, "case_id": case_real, "category": "FORM_16", "assessment_year": "AY 2026-27"},
                files={"file": ("diskfull.pdf", valid_pdf.read_bytes(), "application/pdf")},
                headers=hdr,
            )
            assert resp.status_code >= 400
        except OSError:
            pass
    with SessionLocal() as db:
        assert db.query(DBUploadedDocument).filter(DBUploadedDocument.client_id == cid_real).count() == 0

    # 4. Large multi-page document (12-page PDF) handles cleanly
    large_pdf = tmp_path / "large_12page.pdf"
    doc = fitz.open()
    for i in range(1, 13):
        pg = doc.new_page()
        pg.insert_text((40, 50), f"Bank Statement Page {i} of 12 | Customer PAN: ABCFP1234K | Opening Balance: 100,000.00", fontsize=9)
    doc.save(str(large_pdf))
    doc.close()
    up_big = client_http.post(
        "/api/documents/upload",
        data={"client_id": cid_real, "case_id": case_real, "category": "BANK_STATEMENT", "assessment_year": "AY 2026-27"},
        files={"file": (large_pdf.name, large_pdf.read_bytes(), "application/pdf")},
        headers=hdr,
    )
    assert up_big.status_code == 200
    assert up_big.json()["page_count"] == 12

    # 5. Strict Production Auth blocks demo /api/auth/session & audit logs never contain secrets/passwords
    with patch.dict(os.environ, {"STRICT_PRODUCTION_SECURITY": "true"}):
        demo_try = client_http.post("/api/auth/session", json={"username": "ca.partner@cabharat.demo", "credential": "DemoPartner!2026"})
        assert demo_try.status_code == 403

    with SessionLocal() as db:
        logs = db.query(DBAuditLog).all()
        for lg in logs:
            det = f"{lg.action} {lg.details}".lower()
            assert "strongpassword#" not in det
            assert "secret_ca_99" not in det
            assert "eyjhbgcioi" not in det
