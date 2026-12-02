"""
Phase 4 Complete Operational Workflow & Production Readiness Integration Test Suite:
1. Full Salaried Taxpayer Journey (Invite -> Consent -> Extended Profile -> Questionnaire -> Vault Upload/Download ->
   3-Way Mismatch Plain-English Explain & Clarify -> Client Reply -> Staff Accept -> Schema Validate ->
   Partner Approve -> Offline JSON -> External Ack + ITR-V PDF -> Verified -> Audit Export)
2. Full Kirana / Retail Shopkeeper Journey (Sec 44AD ITR-4: Digital/UPI vs Cash receipts, GST-aware checklist,
   Sales/GST/Bank extraction & reconciliation, ITR-4 CBDT schema validation & JSON export)
3. Persistent Private Storage Encryption at Rest (Fernet), Confined Path Traversal Rejection,
   SHA-256 Tamper Detection, 8-Year Retention, Legal Hold (423 Delete Block), & Full ZIP Backup -> Clean Restore Recovery
4. Production Security Hardening (Strict Production Security fail-closed mode, Security Response Headers,
   CORS Allow-List without Wildcard, and Cross-Firm/Role Negative Isolation Tests)
"""

import io
import json
import os
import sqlite3
import tempfile
import uuid
import zipfile
from cryptography.fernet import Fernet
import fitz
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.main import app
from app.services.storage_service import BackupRecoveryService, PrivateStorageService, StorageIntegrityError
from app.db.models import DBClientProfile, DBUploadedDocument, DBCanonicalTaxCase


client = TestClient(app)


def _hdr(token: str, ip: str = "10.66.0.1") -> dict:
    return {"Authorization": f"Bearer {token}", "X-Forwarded-For": ip}


def _pdf_from_lines(lines) -> bytes:
    doc = fitz.open()
    page = doc.new_page()
    y = 60
    for line in lines:
        page.insert_text((45, y), line, fontsize=10)
        y += 22
    out = doc.tobytes()
    doc.close()
    return out


def _setup_firm_with_staff_and_client(suffix: str, occ_profile: str = "SALARIED", legal_name: str = "Taxpayer User", pan: str = None):
    ip = f"10.77.{int(suffix[:2], 16) % 200}.{int(suffix[2:4], 16) % 200}"
    reg = client.post(
        "/api/auth/register-firm",
        headers={"X-Forwarded-For": ip},
        json={
            "firm_name": f"Phase4 Practice {suffix}",
            "partner_name": "CA Ananya Partner",
            "email": f"partner.{suffix}@practice.in",
            "password": "StrongPartnerPassword!99",
        },
    )
    assert reg.status_code == 200, reg.text
    partner_tok = reg.json()["access_token"]
    firm_id = reg.json()["firm_id"]

    staff_email = f"staff.{suffix}@practice.in"
    sr = client.post(
        "/api/firm/users",
        headers=_hdr(partner_tok, ip),
        json={
            "full_name": "Rohan CA Staff",
            "email": staff_email,
            "password": "StaffPassword!99",
            "role": "CA_STAFF",
        },
    )
    assert sr.status_code == 200, sr.text
    staff_id = sr.json()["id"]

    st_login = client.post(
        "/api/auth/login",
        headers={"X-Forwarded-For": ip},
        json={"email": staff_email, "password": "StaffPassword!99"},
    )
    assert st_login.status_code == 200, st_login.text
    staff_tok = st_login.json()["access_token"]

    fifth_letter = chr(65 + (int(suffix[:2], 16) % 26))
    pan_val = pan or f"ABCP{fifth_letter}{int(suffix[:4], 16) % 9000 + 1000}Z"
    cli_id = f"cli-{suffix}"
    cr = client.post(
        "/api/clients",
        headers=_hdr(partner_tok, ip),
        json={
            "id": cli_id,
            "pan": pan_val,
            "name": legal_name,
            "legal_type": "INDIVIDUAL",
            "occupation_profile": occ_profile,
            "email": f"client.{suffix}@taxpayer.in",
            "mobile": "+91 98111 22334",
            "assessment_year": "2025-26",
        },
    )
    assert cr.status_code == 200, cr.text

    # Invite client first to get canonical tax case ID + single-use invite token
    inv = client.post(
        f"/api/firm/clients/{cli_id}/invite",
        headers=_hdr(partner_tok, ip),
        json={"email": f"client.{suffix}@taxpayer.in"},
    )
    assert inv.status_code == 200, inv.text
    inv_tok = inv.json()["invite_token"]
    case_id = inv.json()["case_id"]

    # Assign Staff to case
    asg = client.post(
        f"/api/firm/cases/{case_id}/assign",
        headers=_hdr(partner_tok, ip),
        json={"staff_user_id": staff_id, "assignment_role": "STAFF"},
    )
    assert asg.status_code == 200, asg.text

    # Re-login staff so token claims reflect updated DB case scope
    st_login2 = client.post(
        "/api/auth/login",
        headers={"X-Forwarded-For": ip},
        json={"email": staff_email, "password": "StaffPassword!99"},
    )
    assert st_login2.status_code == 200, st_login2.text
    staff_tok = st_login2.json()["access_token"]

    acc = client.post(
        "/api/auth/invitations/accept",
        headers={"X-Forwarded-For": ip},
        json={"token": inv_tok, "password": "ClientPortalPass!2026"},
    )
    assert acc.status_code == 200, acc.text
    client_tok = acc.json()["access_token"]

    return {
        "ip": ip,
        "firm_id": firm_id,
        "partner_tok": partner_tok,
        "staff_tok": staff_tok,
        "client_tok": client_tok,
        "client_id": cli_id,
        "case_id": case_id,
        "pan": pan_val,
    }


def test_salaried_complete_operational_journey_end_to_end(tmp_path, monkeypatch):
    monkeypatch.setenv("STORAGE_ROOT", str(tmp_path / "vault_sal"))
    ctx = _setup_firm_with_staff_and_client(uuid.uuid4().hex[:6], "SALARIED", "Siddharth Salaried")
    c_tok, s_tok, p_tok = ctx["client_tok"], ctx["staff_tok"], ctx["partner_tok"]
    cli_id, case_id, pan, ip = ctx["client_id"], ctx["case_id"], ctx["pan"], ctx["ip"]

    # 1. Client grants consent + completes full identity, address, bank details & questionnaire
    assert client.post(
        f"/api/portal/cases/{case_id}/consent",
        headers=_hdr(c_tok, ip),
        json={"otp_confirmed": True},
    ).status_code == 200

    prof = client.put(
        f"/api/portal/cases/{case_id}/profile",
        headers=_hdr(c_tok, ip),
        json={
            "email": f"siddharth.{pan}@mail.in",
            "mobile": "9811122334",
            "dob_or_doi": "1991-07-12",
            "father_name": "Mahesh Kumar",
            "address_line": "42A Linking Road",
            "city": "Mumbai",
            "state_code": "27",
            "pin_code": "400050",
            "bank_name": "HDFC Bank",
            "bank_ifsc": "HDFC0000060",
            "bank_account_no": "5010099887766",
            "bank_account_type": "SB",
        },
    )
    assert prof.status_code == 200, prof.text

    q_res = client.put(
        f"/api/portal/cases/{case_id}/questionnaire",
        headers=_hdr(c_tok, ip),
        json={"occupation_profile": "SALARIED", "savings_interest": 14500.0, "sec_80c": 150000.0},
    )
    assert q_res.status_code == 200, q_res.text
    q_data = q_res.json()
    assert q_data["personal_info"]["father_name"] == "Mahesh Kumar"
    assert q_data["personal_info"]["pin_code"] == "400050"
    assert any(item["category"] == "FORM_16" and item["status"] == "MISSING" for item in q_data["document_checklist"])

    # 2. Client uploads Form 16 + Form 26AS (deliberate TDS variance: 145000 vs 138000) via Client Portal
    f16_pdf = _pdf_from_lines([
        "FORM NO. 16 - PART A & B",
        "Name of Employer: Tata Digital Systems Ltd",
        "TAN of Deductor: BLRT12345C",
        f"PAN of Employee: {pan}",
        "Assessment Year: 2025-26",
        "Total tax deducted at source: Rs. 1,45,000.00",
        "Salary as per provisions contained in sec 17(1): Rs. 16,50,000.00",
        "Standard deduction under sec 16(ia): Rs. 75,000.00",
    ])
    f26_pdf = _pdf_from_lines([
        "TRACES FORM 26AS - ANNUAL TAX STATEMENT",
        f"Permanent Account Number (PAN): {pan}",
        "Assessment Year: 2025-26",
        "PART A - Details of Tax Deducted at Source: 192 Salary Rs. 16,50,000.00 TDS Rs. 1,38,000.00",
    ])

    up_f16 = client.post(
        f"/api/portal/cases/{case_id}/documents",
        headers=_hdr(c_tok, ip),
        data={"category": "FORM_16"},
        files={"file": ("Siddharth_Form16.pdf", io.BytesIO(f16_pdf), "application/pdf")},
    )
    assert up_f16.status_code == 200, up_f16.text
    doc_f16_id = up_f16.json()["id"]

    up_26 = client.post(
        f"/api/portal/cases/{case_id}/documents",
        headers=_hdr(c_tok, ip),
        data={"category": "FORM_26AS"},
        files={"file": ("Siddharth_26AS.pdf", io.BytesIO(f26_pdf), "application/pdf")},
    )
    assert up_26.status_code == 200, up_26.text

    # Client downloads their uploaded document from private vault & verifies exact PDF bytes
    dl_portal = client.get(f"/api/portal/cases/{case_id}/documents/{doc_f16_id}/download", headers=_hdr(c_tok, ip))
    assert dl_portal.status_code == 200, dl_portal.text
    assert dl_portal.content == f16_pdf
    assert dl_portal.headers.get("X-Content-Type-Options") == "nosniff"

    # 3. Staff checks Operational Queue & runs 3-Way Reconciliation
    oq = client.get("/api/firm/operations/queue", headers=_hdr(s_tok, ip))
    assert oq.status_code == 200, oq.text
    assert any(item["case_id"] == case_id for item in oq.json()["items"])

    rec = client.post(
        f"/api/reconcile/client/{cli_id}/run",
        headers=_hdr(s_tok, ip),
        json={"case_id": case_id, "assessment_year": "2025-26"},
    )
    assert rec.status_code == 200, rec.text
    rows = rec.json()["rows"]
    tds_row = next(r for r in rows if r["id"] == "row-tds-192")
    assert tds_row["is_resolved"] is False
    assert tds_row["simple_explanation"]
    assert tds_row["suggested_clarification_prompt"]

    # 4. Staff raises Client Clarification directly from mismatch row -> Client responds -> Staff accepts
    clr_req = client.post(
        f"/api/reconcile/client/{cli_id}/rows/row-tds-192/clarify",
        headers=_hdr(s_tok, ip),
        json={"case_id": case_id},
    )
    assert clr_req.status_code == 200, clr_req.text
    clar_id = clr_req.json()["id"]

    clr_ans = client.put(
        f"/api/portal/cases/{case_id}/clarifications/{clar_id}",
        headers=_hdr(c_tok, ip),
        json={
            "response_text": "Payroll confirmed Q4 March TDS matches 26AS at 138000 due to revised bonus adjustment.",
            "submitted_value": 138000.0,
        },
    )
    assert clr_ans.status_code == 200, clr_ans.text

    acc_clr = client.post(
        f"/api/workbench/cases/{case_id}/clarifications/{clar_id}/accept",
        headers=_hdr(s_tok, ip),
        json={"apply_value": 138000.0, "ca_internal_notes": "Accepted 26AS TDS amount per payroll confirmation."},
    )
    assert acc_clr.status_code == 200, acc_clr.text

    # Resolve discrepancy row
    res_row = client.patch(
        f"/api/reconcile/client/{cli_id}/rows/row-tds-192",
        headers=_hdr(s_tok, ip),
        json={
            "action": "CLAIM_PORTAL_SAFE",
            "ca_notes": "Matched to Form 26AS 138,000 after client confirmation.",
            "resolved_value": 138000.0,
            "case_id": case_id,
        },
    )
    assert res_row.status_code == 200, res_row.text

    # 5. Official Schema Validate -> Submit -> Partner Approve -> Export Offline JSON -> Record Ack & ITR-V -> Verify
    val_res = client.post(f"/api/workbench/cases/{case_id}/validate-package", headers=_hdr(s_tok, ip))
    assert val_res.status_code == 200, val_res.text
    assert val_res.json()["official_schema_verified"] is True, val_res.json()["validation_report"]
    assert val_res.json()["validation_report"]["passed"] is True

    sub_res = client.post(
        f"/api/workbench/cases/{case_id}/submit-for-review",
        headers=_hdr(s_tok, ip),
        json={"remarks": "Ready for Partner review after full reconciliation."},
    )
    assert sub_res.status_code == 200, sub_res.text

    app_res = client.post(
        f"/api/workbench/cases/{case_id}/approve",
        headers=_hdr(p_tok, ip),
        json={"remarks": "Verified Form 16, 26AS, and client clarification."},
    )
    assert app_res.status_code == 200, app_res.text

    ready_res = client.post(
        f"/api/filing/cases/{case_id}/ready-for-filing",
        headers=_hdr(p_tok, ip),
        json={"remarks": "Released for official portal offline JSON upload."},
    )
    assert ready_res.status_code == 200, ready_res.text

    exp_res = client.post(f"/api/filing/cases/{case_id}/export-offline-json", headers=_hdr(s_tok, ip))
    assert exp_res.status_code == 200, exp_res.text
    assert exp_res.headers.get("X-Filing-Lifecycle-Status") == "EXPORTED_FOR_OFFLINE_UTILITY"

    ack_no = f"99{uuid.uuid4().hex[:13].upper()}"
    ack_num_digits = "991234567890123"
    rec_sub = client.post(
        f"/api/filing/cases/{case_id}/record-submission",
        headers=_hdr(s_tok, ip),
        json={
            "acknowledgement_number": ack_num_digits,
            "submission_date": "2026-07-29",
            "submission_mode": "INCOME_TAX_PORTAL_OFFLINE_JSON",
            "filing_type": "ORIGINAL_139_1",
            "remarks": "Submitted via incometax.gov.in offline utility.",
            "move_to_awaiting_verification": True,
        },
    )
    assert rec_sub.status_code == 200, rec_sub.text

    itrv_bytes = _pdf_from_lines([
        "INDIAN INCOME TAX RETURN ACKNOWLEDGEMENT ITR-V",
        f"Ack No: {ack_num_digits}",
        f"PAN: {pan}",
        "Assessment Year: 2025-26",
        "Date of Filing: 2026-07-29",
    ])
    up_itrv = client.post(
        f"/api/filing/cases/{case_id}/upload-acknowledgement",
        headers=_hdr(s_tok, ip),
        files={"file": ("Siddharth_ITRV.pdf", io.BytesIO(itrv_bytes), "application/pdf")},
    )
    assert up_itrv.status_code == 200, up_itrv.text

    ver_res = client.post(
        f"/api/filing/cases/{case_id}/record-verification",
        headers=_hdr(p_tok, ip),
        json={
            "target_status": "VERIFIED_ON_TIME",
            "verification_mode": "AADHAAR_OTP",
            "verification_date": "2026-07-30",
            "transaction_id": "EVC-AADHAAR-441908",
            "portal_outcome_confirmed": True,
            "remarks": "EVC completed.",
        },
    )
    assert ver_res.status_code == 200, ver_res.text
    assert ver_res.json()["filing_status"] == "VERIFIED_ON_TIME"

    # Authorized client & Partner can download verified ITR-V PDF receipt
    dl_itrv = client.get(f"/api/filing/cases/{case_id}/acknowledgement/download", headers=_hdr(c_tok, ip))
    assert dl_itrv.status_code == 200, dl_itrv.text
    assert dl_itrv.content == itrv_bytes

    # Case Audit Trail Export & Filter
    aud_exp = client.get(f"/api/audit/export/{case_id}", headers=_hdr(p_tok, ip))
    assert aud_exp.status_code == 200, aud_exp.text
    trail = aud_exp.json()
    assert trail["event_count"] >= 4
    assert aud_exp.headers.get("X-Audit-Bundle-SHA256")


def test_kirana_shopkeeper_sec44ad_operational_journey_end_to_end(tmp_path, monkeypatch):
    monkeypatch.setenv("STORAGE_ROOT", str(tmp_path / "vault_kirana"))
    ctx = _setup_firm_with_staff_and_client(uuid.uuid4().hex[:6], "SHOPKEEPER_RETAIL", "Ramesh Kirana Store")
    c_tok, s_tok, p_tok = ctx["client_tok"], ctx["staff_tok"], ctx["partner_tok"]
    cli_id, case_id, pan, ip = ctx["client_id"], ctx["case_id"], ctx["pan"], ctx["ip"]

    # Client grants consent + sets identity/address/bank + Kirana Sec 44AD questionnaire
    assert client.post(f"/api/portal/cases/{case_id}/consent", headers=_hdr(c_tok, ip), json={"otp_confirmed": True}).status_code == 200
    assert client.put(
        f"/api/portal/cases/{case_id}/profile",
        headers=_hdr(c_tok, ip),
        json={
            "email": "ramesh@kirana.in",
            "mobile": "9822011223",
            "dob_or_doi": "1984-03-21",
            "father_name": "Hariram Agarwal",
            "address_line": "Shop 12 MG Bazaar",
            "city": "Pune",
            "state_code": "27",
            "pin_code": "411001",
            "bank_name": "State Bank of India",
            "bank_ifsc": "SBIN0000300",
            "bank_account_no": "30011223344",
        },
    ).status_code == 200

    q_res = client.put(
        f"/api/portal/cases/{case_id}/questionnaire",
        headers=_hdr(c_tok, ip),
        json={
            "occupation_profile": "SHOPKEEPER_RETAIL",
            "gst_registered": True,
            "digital_upi_receipts": 2500000.0,
            "cash_receipts": 1700000.0,
            "savings_interest": 12000.0,
        },
    )
    assert q_res.status_code == 200, q_res.text
    qd = q_res.json()
    assert qd["occupation_profile"] == "SHOPKEEPER_RETAIL"
    assert any(item["category"] == "BUSINESS_RECORD" for item in qd["document_checklist"])
    assert any(item["category"] == "GST_RETURN" and item["required"] is True for item in qd["document_checklist"])
    assert "ITR-4" in (qd["tax_summary"]["recommended_itr_form"] if qd["tax_summary"] else "")

    # Upload Kirana sales register, GSTR-3B & SBI bank statement
    sales_pdf = _pdf_from_lines([
        "RAMESH KIRANA STORE SALES REGISTER",
        "Total Turnover: Rs. 42,00,000.00",
        "Digital / UPI Receipts: Rs. 25,00,000.00",
        "Cash Receipts: Rs. 17,00,000.00",
        "Net Profit: Rs. 3,10,000.00",
    ])
    gst_pdf = _pdf_from_lines([
        "GSTR-3B ANNUAL RETURN SUMMARY",
        f"GSTIN: 27{pan}1Z5",
        "Total Taxable Turnover: Rs. 42,00,000.00",
    ])
    bank_pdf = _pdf_from_lines([
        "STATE BANK OF INDIA STATEMENT",
        "Bank Name: State Bank of India",
        "IFSC Code: SBIN0000300",
        "Total Credits: Rs. 42,00,000.00",
        "Savings Bank Interest: Rs. 12,000.00",
    ])

    for fname, cat, blob in [
        ("Kirana_Sales.pdf", "BUSINESS_RECORD", sales_pdf),
        ("Kirana_GSTR3B.pdf", "GST_RETURN", gst_pdf),
        ("Kirana_Bank.pdf", "BANK_STATEMENT", bank_pdf),
    ]:
        up = client.post(
            f"/api/portal/cases/{case_id}/documents",
            headers=_hdr(c_tok, ip),
            data={"category": cat},
            files={"file": (fname, io.BytesIO(blob), "application/pdf")},
        )
        assert up.status_code == 200, up.text
        doc_id = up.json()["id"]
        assert client.patch(
            f"/api/documents/{doc_id}/status",
            headers=_hdr(s_tok, ip),
            json={"ca_review_status": "VERIFIED", "review_notes": "Verified retail evidence."},
        ).status_code == 200

    rec = client.post(
        f"/api/reconcile/client/{cli_id}/run",
        headers=_hdr(s_tok, ip),
        json={"case_id": case_id, "assessment_year": "2025-26"},
    )
    assert rec.status_code == 200, rec.text
    assert any(r["id"] == "row-44ad-profit" and r["simple_explanation"] for r in rec.json()["rows"])

    # Workbench & Official CBDT ITR-4 Schema Validation
    val = client.post(f"/api/workbench/cases/{case_id}/validate-package", headers=_hdr(s_tok, ip))
    assert val.status_code == 200, val.text
    assert val.json()["official_schema_verified"] is True, val.json()["validation_report"]
    assert val.json()["validation_report"]["passed"] is True
    assert "ITR-4" in val.json()["governance"]["selected_itr_form"]


def test_private_storage_encryption_tamper_detection_backup_restore_and_retention(tmp_path, monkeypatch):
    vault_dir = tmp_path / "encrypted_vault"
    monkeypatch.setenv("STORAGE_ROOT", str(vault_dir))
    monkeypatch.setenv("DOCUMENT_ENCRYPTION_KEY", Fernet.generate_key().decode("utf-8"))

    ctx = _setup_firm_with_staff_and_client(uuid.uuid4().hex[:6], "SALARIED", "Encrypted Vault Client")
    p_tok, c_tok = ctx["partner_tok"], ctx["client_tok"]
    case_id, ip = ctx["case_id"], ctx["ip"]

    sample_pdf = _pdf_from_lines(["FORM NO. 16", f"PAN: {ctx['pan']}", "Salary: Rs. 12,00,000.00"])
    up = client.post(
        f"/api/portal/cases/{case_id}/documents",
        headers=_hdr(c_tok, ip),
        data={"category": "FORM_16"},
        files={"file": ("Encrypted_F16.pdf", io.BytesIO(sample_pdf), "application/pdf")},
    )
    assert up.status_code == 200, up.text
    doc_id = up.json()["id"]

    # Check disk artifact is truly encrypted (not plaintext PDF)
    files_on_disk = [p for p in vault_dir.rglob("*") if p.is_file() and not p.name.startswith(".")]
    assert len(files_on_disk) >= 1
    assert not files_on_disk[0].read_bytes().startswith(b"%PDF-")

    # Authenticated CA download decrypts & returns original plaintext PDF
    dl = client.get(f"/api/documents/{doc_id}/download", headers=_hdr(p_tok, ip))
    assert dl.status_code == 200, dl.text
    assert dl.content == sample_pdf

    # Path traversal attack rejected (403)
    try:
        PrivateStorageService.read_private_file(storage_path=str(vault_dir / "../../etc/passwd"), is_encrypted=False)
        assert False, "Expected StorageIntegrityError for traversal path"
    except StorageIntegrityError as exc:
        assert exc.status_code == 403

    # Storage health & integrity pass before tamper
    hl = client.get("/api/storage/health", headers=_hdr(p_tok, ip))
    assert hl.status_code == 200 and hl.json()["encryption_at_rest_configured"] is True

    vi = client.get("/api/storage/verify-integrity", headers=_hdr(p_tok, ip))
    assert vi.status_code == 200 and vi.json()["status"] == "HEALTHY" and vi.json()["verified_ok"] >= 1

    # Apply legal hold (blocks deletion with 423 Locked)
    lh = client.patch(
        f"/api/storage/retention/cases/{case_id}",
        headers=_hdr(p_tok, ip),
        json={"legal_hold": True, "retention_years": 10, "reason": "Sec 148 reassessment defense hold."},
    )
    assert lh.status_code == 200, lh.text
    del_attempt = client.delete(f"/api/documents/{doc_id}", headers=_hdr(p_tok, ip))
    assert del_attempt.status_code == 423

    # Export portable firm backup ZIP -> verify -> restore into isolated DB & storage dir
    bkp = client.post("/api/storage/backup", headers=_hdr(p_tok, ip))
    assert bkp.status_code == 200, bkp.text
    assert bkp.headers.get("X-Backup-Archive-SHA256")
    archive_bytes = bkp.content

    v_bkp = client.post(
        "/api/storage/backup/verify",
        headers=_hdr(p_tok, ip),
        files={"file": ("backup.zip", io.BytesIO(archive_bytes), "application/zip")},
    )
    assert v_bkp.status_code == 200 and v_bkp.json()["status"] == "VERIFIED"

    restored_db_file = tmp_path / "restored.sqlite3"
    restored_vault = tmp_path / "restored_vault"
    restore_res = BackupRecoveryService.restore_recovery_archive(
        archive_bytes=archive_bytes,
        target_db_url=f"sqlite:///{restored_db_file.as_posix()}",
        target_storage_root=str(restored_vault),
    )
    assert restore_res["status"] == "RESTORED"
    assert restore_res["restored_files"] >= 1

    eng = create_engine(f"sqlite:///{restored_db_file.as_posix()}", connect_args={"check_same_thread": False})
    SessionLocal = sessionmaker(bind=eng)
    with monkeypatch.context() as mp_rec:
        mp_rec.setenv("STORAGE_ROOT", str(restored_vault))
        with SessionLocal() as rdb:
            restored_doc = rdb.query(DBUploadedDocument).filter(DBUploadedDocument.id == doc_id).first()
            assert restored_doc is not None
            assert restored_doc.legal_hold is True
            restored_plain = PrivateStorageService.read_private_file(
                storage_path=restored_doc.storage_path,
                expected_sha256=restored_doc.file_hash_sha256,
                is_encrypted=bool(restored_doc.storage_encrypted),
            )
            assert restored_plain == sample_pdf
    eng.dispose()

    # Tamper disk bytes -> integrity check flags mismatch (409)
    raw = files_on_disk[0].read_bytes()
    files_on_disk[0].write_bytes(raw[:-8] + b"TAMPERED")
    tamper_dl = client.get(f"/api/documents/{doc_id}/download", headers=_hdr(p_tok, ip))
    assert tamper_dl.status_code == 409


def test_security_hardening_headers_cors_strict_mode_and_rbac_boundaries(tmp_path, monkeypatch):
    monkeypatch.setenv("STORAGE_ROOT", str(tmp_path / "vault_sec"))
    ctx_a = _setup_firm_with_staff_and_client(uuid.uuid4().hex[:6], "SALARIED", "Firm A Client")
    ctx_b = _setup_firm_with_staff_and_client(uuid.uuid4().hex[:6], "SALARIED", "Firm B Client")

    # 1. Security response headers + non-wildcard CORS rejection on untrusted origin
    health = client.get("/health", headers={"Origin": "https://evil-attacker.example"})
    assert health.status_code == 200
    assert health.headers.get("X-Content-Type-Options") == "nosniff"
    assert health.headers.get("X-Frame-Options") == "SAMEORIGIN"
    assert health.headers.get("Referrer-Policy") == "strict-origin-when-cross-origin"
    assert health.headers.get("access-control-allow-origin") != "*"
    assert health.headers.get("access-control-allow-origin") != "https://evil-attacker.example"

    # 2. CLIENT gets 403 on CA operational queue, storage & audit endpoints; Firm B gets 403 on Firm A audit export
    assert client.get("/api/firm/operations/queue", headers=_hdr(ctx_a["client_tok"], ctx_a["ip"])).status_code == 403
    assert client.get("/api/storage/health", headers=_hdr(ctx_a["staff_tok"], ctx_a["ip"])).status_code == 403
    assert client.post("/api/storage/backup", headers=_hdr(ctx_a["staff_tok"], ctx_a["ip"])).status_code == 403
    assert client.get(f"/api/audit/export/{ctx_a['case_id']}", headers=_hdr(ctx_a["client_tok"], ctx_a["ip"])).status_code == 403
    assert client.get(f"/api/audit/export/{ctx_a['case_id']}", headers=_hdr(ctx_b["partner_tok"], ctx_b["ip"])).status_code == 403

    # 3. Strict Production Security blocks prototype auth & rejects weak/missing SESSION_SECRET_KEY
    with monkeypatch.context() as mp:
        mp.setenv("STRICT_PRODUCTION_SECURITY", "true")
        mp.setenv("ENABLE_LEADERSHIP_DEMO_AUTH", "true")
        mp.setenv("SESSION_SECRET_KEY", "short-weak-key")
        demo_res = client.post(
            "/api/auth/session",
            headers={"X-Forwarded-For": "10.99.1.1"},
            json={"username": "ca.partner@cabharat.demo", "credential": "DemoPartner!2026"},
        )
        assert demo_res.status_code == 403

        mp.setenv("SESSION_SECRET_KEY", "short")
        weak_login = client.get("/api/firm/operations/queue", headers=_hdr(ctx_a["partner_tok"], ctx_a["ip"]))
        assert weak_login.status_code == 503
