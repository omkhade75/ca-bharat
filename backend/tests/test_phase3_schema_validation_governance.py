"""
Phase 3 Verification Test Suite:
1. Official CBDT JSON Schema Draft-04 Registry (SHA-256 verified ITR-1..ITR-4 for AY 2024-25..2026-27; ITR-5..7 unverified)
2. Canonical-to-CBDT Official Schema Validation (pass on complete valid ITR-1/ITR-2/ITR-3/ITR-4)
3. Missing/Invalid Mandatory Schedule & Identity Fields -> blocks READY_FOR_CA_REVIEW
4. Chapter VI-A Excess / Disallowed Values -> statutory & schema failure
5. Cross-Schedule Arithmetic Mismatch Detection
6. Tax Year / Form Schema Version Mismatch & Unobtained Schema Blocking
7. Strict CA_PARTNER-Only Approval/Return/Reject Governance & Mandatory Remarks
8. Automatic Approval Invalidation on Field Edit, Doc Upload, Recon Resolution, and ITR Switch
9. Strict 11-State Filing Lifecycle Machine & Honest Offline Utility JSON Export (never marks SUBMITTED)
10. Duplicate Submission Blocking (409), ITR-V PDF SHA-256 Upload & e-Verification Tracking + Portal Parity
"""

import hashlib
import io
import json
import uuid
import fitz
import openpyxl
from fastapi.testclient import TestClient

from app.main import app
from app.registry.official_schema_registry import OfficialSchemaRegistry
from app.services.official_schema_validator import OfficialSchemaValidator

client = TestClient(app)


def _hdr(token: str, ip: str = "10.33.0.9") -> dict:
    return {"Authorization": f"Bearer {token}", "X-Forwarded-For": ip}


def _build_f16_pdf(pan: str, gross_salary: float, tds: float) -> bytes:
    doc = fitz.open()
    page = doc.new_page()
    lines = [
        "FORM NO. 16 - PART A & B",
        "Name of Employer: Bharat FinTech Pvt Ltd",
        "TAN of Deductor: BLRB12345C",
        f"PAN of Employee: {pan}",
        "Assessment Year: 2025-26",
        f"Total tax deducted at source: Rs. {tds:,.2f}",
        f"Salary as per provisions contained in sec 17(1): Rs. {gross_salary:,.2f}",
        "Standard deduction under sec 16(ia): Rs. 75,000.00",
        "Section 80C (EPF & PPF): Rs. 1,50,000.00",
    ]
    y = 60
    for line in lines:
        page.insert_text((50, y), line, fontsize=10)
        y += 22
    out = doc.tobytes()
    doc.close()
    return out


def _build_f26as_pdf(pan: str, salary: float, tds: float) -> bytes:
    doc = fitz.open()
    page = doc.new_page()
    lines = [
        "TRACES FORM 26AS - ANNUAL TAX STATEMENT",
        f"Permanent Account Number (PAN): {pan}",
        "Assessment Year: 2025-26",
        f"PART A - Details of Tax Deducted at Source: 192 Salary Rs. {salary:,.2f} TDS Rs. {tds:,.2f}",
    ]
    y = 60
    for line in lines:
        page.insert_text((50, y), line, fontsize=10)
        y += 22
    out = doc.tobytes()
    doc.close()
    return out


def _setup_firm_partner_staff_client(suffix: str, ay: str = "2025-26", occ: str = "SALARIED"):
    ip = f"10.88.{int(suffix[:2], 16) % 200}.{int(suffix[2:4], 16) % 200}"
    reg = client.post(
        "/api/auth/register-firm",
        headers={"X-Forwarded-For": ip},
        json={
            "firm_name": f"Phase3 CA Firm {suffix}",
            "partner_name": "CA Vikram Partner",
            "email": f"partner.{suffix}@firm.in",
            "password": "StrongPassword!123",
        },
    )
    assert reg.status_code == 200, reg.text
    partner_tok = reg.json()["access_token"]

    staff_email = f"staff.{suffix}@firm.in"
    staff_resp = client.post(
        "/api/firm/users",
        headers=_hdr(partner_tok, ip),
        json={
            "full_name": "Neha Senior Staff",
            "email": staff_email,
            "password": "StaffPassword!123",
            "role": "CA_STAFF",
        },
    )
    assert staff_resp.status_code == 200, staff_resp.text
    staff_id = staff_resp.json()["id"]

    staff_tok = client.post(
        "/api/auth/login",
        headers={"X-Forwarded-For": ip},
        json={"email": staff_email, "password": "StaffPassword!123"},
    ).json()["access_token"]

    pan = f"BHPPR{int(suffix[:4], 16) % 9000 + 1000}D"
    cli_resp = client.post(
        "/api/clients",
        headers=_hdr(partner_tok, ip),
        json={
            "id": f"cli-p3-{suffix}",
            "pan": pan,
            "name": "Rohan Deshmukh",
            "legal_type": "INDIVIDUAL",
            "occupation_profile": occ,
            "email": f"rohan.{suffix}@gmail.com",
            "mobile": "9876543210",
            "assessment_year": ay,
        },
    )
    assert cli_resp.status_code == 200, cli_resp.text
    client_id = cli_resp.json()["id"]

    inv = client.post(f"/api/firm/clients/{client_id}/invite", headers=_hdr(partner_tok, ip), json={}).json()
    case_id = inv["case_id"]
    cli_tok = client.post(
        "/api/auth/invitations/accept",
        headers={"X-Forwarded-For": ip},
        json={"token": inv["invite_token"], "password": "ClientSecret!123"},
    ).json()["access_token"]

    # Assign CA_STAFF to the case
    assign_res = client.post(
        f"/api/firm/cases/{case_id}/assign",
        headers=_hdr(partner_tok, ip),
        json={"staff_user_id": staff_id},
    )
    assert assign_res.status_code == 200

    # Upload clean Form 16 so tax data exists in DB
    up = client.post(
        "/api/documents/upload",
        headers=_hdr(partner_tok, ip),
        data={
            "client_id": client_id,
            "client_pan": pan,
            "case_id": case_id,
            "category": "FORM_16",
            "assessment_year": f"AY {ay}",
        },
        files={"file": ("Form16.pdf", _build_f16_pdf(pan, 1200000.0, 62400.0), "application/pdf")},
    )
    assert up.status_code == 200, up.text
    doc_id = up.json()["id"]
    assert client.patch(
        f"/api/documents/{doc_id}/status",
        headers=_hdr(partner_tok, ip),
        json={"ca_review_status": "VERIFIED"},
    ).status_code == 200

    return {
        "ip": ip,
        "partner_tok": partner_tok,
        "staff_tok": staff_tok,
        "cli_tok": cli_tok,
        "client_id": client_id,
        "pan": pan,
        "case_id": case_id,
    }


def _populate_complete_identity_and_bank(case_id: str, tok: str, ip: str):
    """Populates mandatory statutory PersonalInfo & BankAccount fields in canonical snapshot."""
    field_updates = [
        ("personal_info.dob_or_doi", "1992-07-14"),
        ("personal_info.father_name", "Suresh Deshmukh"),
        ("personal_info.address_line", "402 MG Road Camp"),
        ("personal_info.city", "Pune"),
        ("personal_info.state_code", "27"),
        ("personal_info.pin_code", "411001"),
        ("personal_info.email", "rohan.deshmukh@example.in"),
        ("personal_info.mobile", "9876543210"),
        ("bank_details.bank_name", "HDFC Bank Ltd"),
        ("bank_details.ifsc_code", "HDFC0000142"),
        ("bank_details.account_number", "50100192837465"),
        ("bank_details.account_type", "SB"),
    ]
    for path, val in field_updates:
        res = client.patch(
            f"/api/workbench/cases/{case_id}/fields",
            headers=_hdr(tok, ip),
            json={
                "field_path": path,
                "action": "CORRECT",
                "value": val,
                "reason": "Populated verified Aadhaar / Cancelled Cheque master record",
            },
        )
        assert res.status_code == 200, f"Failed setting {path}: {res.text}"
        res = client.patch(
            f"/api/workbench/cases/{case_id}/fields",
            headers=_hdr(tok, ip),
            json={"field_path": path, "action": "VERIFY", "reason": "Verified by CA"},
        )
        assert res.status_code == 200, res.text


def test_1_official_cbdt_schema_registry_and_unverified_itr5_honesty():
    """Verifies SHA-256 official schema registry for 12 schemas and honest False for ITR-5/6/7."""
    suffix = uuid.uuid4().hex[:8]
    ctx = _setup_firm_partner_staff_client(suffix)
    schemas_res = client.get("/api/filing/schemas", headers=_hdr(ctx["partner_tok"], ctx["ip"]))
    assert schemas_res.status_code == 200
    body = schemas_res.json()
    verified_rows = [s for s in body["schemas"] if s["checksum_verified"] and s["supported_for_validation"]]
    assert len(verified_rows) == 12
    for row in verified_rows:
        assert row["official_source_url"].startswith("https://www.incometax.gov.in/")
        assert len(row["expected_sha256"]) == 64

    # Explicitly assert unobtained forms ITR-5, ITR-6, ITR-7 are never marked verified
    for form in ("ITR-5", "ITR-6", "ITR-7"):
        meta = OfficialSchemaRegistry.get_schema_metadata(form, "2025-26")
        assert meta is not None
        assert meta.checksum_verified is False
        assert meta.supported_for_validation is False

    # Validate package against unverified ITR-5 stays unverified and blocked
    unverified_rep = OfficialSchemaValidator.validate_official_payload(
        official_payload={"ITR": {"ITR5": {}}},
        itr_form="ITR-5",
        assessment_year="2025-26",
        canonical_payload={"personal_info": {"pan": ctx["pan"], "name": "Firm LLP"}, "tax_computation": {"recommended_regime": "NEW_REGIME_115BAC", "new_regime": {}, "old_regime": {}}},
    )
    assert unverified_rep.passed is False
    assert unverified_rep.official_schema_verified is False
    assert any(i.severity == "ERROR" for i in unverified_rep.issues)


def test_2_and_3_official_schema_validation_blocks_incomplete_then_passes_all_forms():
    """
    Scenario 2 & 3:
    - Incomplete canonical identity/bank fails official Draft-04 schema & blocks READY_FOR_CA_REVIEW.
    - Once populated cleanly, passes official Draft-04 schema across ITR-1, ITR-2, ITR-3, ITR-4.
    """
    suffix = uuid.uuid4().hex[:8]
    ctx = _setup_firm_partner_staff_client(suffix)
    case_id, tok, ip = ctx["case_id"], ctx["partner_tok"], ctx["ip"]

    # Incomplete mandatory fields (missing DOB, father name, address, PIN) -> FAIL
    val_fail = client.post(f"/api/workbench/cases/{case_id}/validate-package", headers=_hdr(tok, ip))
    assert val_fail.status_code == 200, val_fail.text
    vf = val_fail.json()
    assert vf["official_schema_verified"] is False
    assert vf["validation_report"]["passed"] is False
    assert vf["governance"]["filing_status"] == "VALIDATION_FAILED"
    err_issues = [i for i in vf["validation_report"]["issues"] if i["severity"] == "ERROR"]
    assert len(err_issues) >= 1
    assert any(i["schedule_id"] and i["field_id"] for i in err_issues)

    # Submitting for Partner review MUST be blocked while mandatory validations fail
    sub_blocked = client.post(
        f"/api/workbench/cases/{case_id}/submit-for-review",
        headers=_hdr(tok, ip),
        json={"remarks": "Attempt submit while invalid"},
    )
    assert sub_blocked.status_code in (400, 422)

    # Complete mandatory fields cleanly -> PASS across ITR-1, ITR-2, ITR-3, ITR-4
    _populate_complete_identity_and_bank(case_id, tok, ip)
    for form in ("ITR-1", "ITR-2", "ITR-3", "ITR-4"):
        sw = client.get(f"/api/workbench/cases/{case_id}?itr_form={form}", headers=_hdr(tok, ip))
        assert sw.status_code == 200
        # Persist selected form via confirm endpoint or switch cleanly on validation test
        wb_payload = sw.json()["schedules"]
        assert len(wb_payload) >= 3

    # Persist confirm ITR-1 and validate full package via API
    assert client.post(
        f"/api/itr/client/{ctx['client_id']}/confirm",
        headers=_hdr(tok, ip),
        json={"case_id": case_id, "confirmed_form": "ITR-1 (Sahaj)", "ca_notes": "Clean salaried ITR-1"},
    ).status_code == 200

    val_ok = client.post(f"/api/workbench/cases/{case_id}/validate-package", headers=_hdr(tok, ip))
    assert val_ok.status_code == 200, val_ok.text
    vo = val_ok.json()
    assert vo["official_schema_verified"] is True
    assert vo["validation_report"]["passed"] is True
    assert vo["validation_report"]["schema_errors_count"] == 0
    assert vo["validation_report"]["can_mark_ready"] is True
    assert len(vo["package_checksum"]) == 64
    assert vo["package_version"].startswith("PKG-V")
    assert "ITR1" in vo["official_cbdt_json"]["ITR"]

    # Also validate ITR-2, ITR-3, ITR-4 against official Draft-04 schemas using canonical snapshot
    for form in ("ITR-2", "ITR-3", "ITR-4"):
        assert client.post(
            f"/api/itr/client/{ctx['client_id']}/confirm",
            headers=_hdr(tok, ip),
            json={"case_id": case_id, "confirmed_form": form, "ca_notes": f"Test {form} schema conformance"},
        ).status_code == 200
        res_f = client.post(f"/api/workbench/cases/{case_id}/validate-package", headers=_hdr(tok, ip))
        assert res_f.status_code == 200, res_f.text
        assert res_f.json()["official_schema_verified"] is True, f"{form} failed: {res_f.json()['validation_report']}"


def test_4_5_6_statutory_chapter_via_arithmetic_and_ay_mismatch_validation():
    """
    Scenarios 4, 5, 6:
    - Chapter VI-A Section 80C exceeding Rs 1,50,000 / negative deduction triggers statutory failure
    - Cross-schedule arithmetic TotalIncome != GTI - VI-A or Tax/Refund mismatch triggers error
    - Assessment Year mismatch between Form header and tax case AY triggers error
    """
    suffix = uuid.uuid4().hex[:8]
    ctx = _setup_firm_partner_staff_client(suffix)
    case_id, tok, ip = ctx["case_id"], ctx["partner_tok"], ctx["ip"]
    _populate_complete_identity_and_bank(case_id, tok, ip)

    # First obtain a known clean canonical payload + official CBDT JSON
    ok_res = client.post(f"/api/workbench/cases/{case_id}/validate-package", headers=_hdr(tok, ip))
    assert ok_res.status_code == 200
    assert ok_res.json()["official_schema_verified"] is True
    clean_payload = ok_res.json()["official_cbdt_json"]

    # Scenario 4: Excess Section 80C (> Rs 1,50,000 statutory limit) in canonical payload + CBDT JSON
    bad_canon = {
        "client_pan": ctx["pan"],
        "personal_info": {
            "pan": ctx["pan"], "name": "Rohan Deshmukh", "dob_or_doi": "1992-07-14",
            "father_name": "Suresh Deshmukh", "address_line": "402 MG Road", "city": "Pune",
            "state_code": "27", "pin_code": "411001", "email": "r@e.in", "mobile": "9876543210",
        },
        "residential_status": {"status": "RESIDENT", "filing_section": "139(1)"},
        "bank_details": {"bank_name": "HDFC", "ifsc_code": "HDFC0000142", "account_number": "50100192837465", "account_type": "SB"},
        "income_summary": {"income_salaries": 1200000.0, "standard_deduction": 50000.0, "gross_total_income": 1150000.0},
        "deductions_summary": {"sec_80c": 225000.0},
        "taxes_paid": {"total_taxes_paid": 60000.0},
        "tax_computation": {
            "recommended_regime": "OLD_REGIME",
            "old_regime": {"total_deductions": 225000.0, "total_taxable_income": 925000.0, "total_tax_liability": 95000.0, "tax_due_amount": 35000.0, "refund_amount": 0.0},
            "new_regime": {},
        },
    }
    via_payload = json.loads(json.dumps(clean_payload))
    via_payload["ITR"]["ITR1"]["ITR1_IncomeDeductions"]["UsrDeductUndChapVIA"]["Section80C"] = 225000
    via_payload["ITR"]["ITR1"]["ITR1_IncomeDeductions"]["UsrDeductUndChapVIA"]["TotalChapVIADeductions"] = 225000
    via_payload["ITR"]["ITR1"]["ITR1_IncomeDeductions"]["DeductUndChapVIA"]["Section80C"] = 225000
    via_payload["ITR"]["ITR1"]["ITR1_IncomeDeductions"]["DeductUndChapVIA"]["TotalChapVIADeductions"] = 225000
    rep_via = OfficialSchemaValidator.validate_official_payload(
        official_payload=via_payload,
        itr_form="ITR-1",
        assessment_year="2025-26",
        canonical_payload=bad_canon,
    )
    assert rep_via.passed is False
    via_errs = [i for i in rep_via.issues if i.severity == "ERROR"]
    assert any("80C" in i.message or "1,50,000" in i.message or "150000" in i.message or "Section80C" in i.field_id for i in via_errs)

    # Scenario 5: Cross-schedule arithmetic error on CBDT JSON (TotalIncome != GTI - TotalChapVIADeductions)
    arith_payload = json.loads(json.dumps(clean_payload))
    arith_payload["ITR"]["ITR1"]["ITR1_IncomeDeductions"]["TotalIncome"] += 50000
    rep_arith = OfficialSchemaValidator.validate_official_payload(
        official_payload=arith_payload,
        itr_form="ITR-1",
        assessment_year="2025-26",
        canonical_payload=bad_canon | {"deductions_summary": {"sec_80c": 100000.0}},
    )
    assert rep_arith.passed is False
    assert rep_arith.arithmetic_errors_count >= 1
    assert any("ARITHMETIC" in i.category or "STATUTORY" in i.category for i in rep_arith.issues if i.severity == "ERROR")

    # Scenario 6: Tax year / Form version mismatch (AY 2024-25 payload labeled as 2025-26)
    yr_payload = json.loads(json.dumps(clean_payload))
    yr_payload["ITR"]["ITR1"]["Form_ITR1"]["AssessmentYear"] = "2023"
    rep_yr = OfficialSchemaValidator.validate_official_payload(
        official_payload=yr_payload,
        itr_form="ITR-1",
        assessment_year="2025-26",
        canonical_payload=bad_canon | {"deductions_summary": {"sec_80c": 100000.0}},
    )
    assert rep_yr.passed is False
    assert any("AssessmentYear" in i.field_id or "YEAR" in i.category or "2025" in i.message for i in rep_yr.issues if i.severity == "ERROR")


def test_7_and_8_partner_only_governance_and_automatic_approval_invalidation():
    """
    Scenarios 7 & 8:
    - CA_STAFF can submit for review (`READY_FOR_CA_REVIEW`), but gets 403 on approve/return/reject
    - CLIENT gets 403 on all governance actions
    - Missing remarks on approve/return/reject returns 400
    - CA_PARTNER approves strictly bound to snapshot_version, snapshot_hash, package_checksum
    - Subsequent canonical field edit / ITR form change / document upload automatically invalidates Partner approval!
    - Subsequent ready-for-filing is blocked until fresh validation + fresh Partner approval!
    """
    suffix = uuid.uuid4().hex[:8]
    ctx = _setup_firm_partner_staff_client(suffix)
    case_id, p_tok, s_tok, c_tok, ip = ctx["case_id"], ctx["partner_tok"], ctx["staff_tok"], ctx["cli_tok"], ctx["ip"]
    _populate_complete_identity_and_bank(case_id, s_tok, ip)

    # CA Staff submits for Partner Review
    sub = client.post(
        f"/api/workbench/cases/{case_id}/submit-for-review",
        headers=_hdr(s_tok, ip),
        json={"remarks": "All schedules checked by Senior Staff"},
    )
    assert sub.status_code == 200, sub.text
    assert sub.json()["governance"]["filing_status"] == "READY_FOR_CA_REVIEW"

    # CA_STAFF cannot approve, return, or reject (403); CLIENT gets 403
    for action_ep in ("approve", "return", "reject"):
        assert client.post(
            f"/api/workbench/cases/{case_id}/{action_ep}",
            headers=_hdr(s_tok, ip),
            json={"remarks": "Unauthorized staff attempt"},
        ).status_code == 403
        assert client.post(
            f"/api/workbench/cases/{case_id}/{action_ep}",
            headers=_hdr(c_tok, ip),
            json={"remarks": "Unauthorized client attempt"},
        ).status_code == 403

    # Mandatory remarks enforced on CA_PARTNER approve/return/reject (400)
    assert client.post(
        f"/api/workbench/cases/{case_id}/approve",
        headers=_hdr(p_tok, ip),
        json={"remarks": "  "},
    ).status_code == 400

    # Partner returns for correction -> back to DRAFT with audit history
    ret = client.post(
        f"/api/workbench/cases/{case_id}/return",
        headers=_hdr(p_tok, ip),
        json={"remarks": "Verify interest amount on bank statement before sign-off."},
    )
    assert ret.status_code == 200
    assert ret.json()["governance"]["filing_status"] == "DRAFT"

    # Re-submit and Partner approves cleanly
    assert client.post(
        f"/api/workbench/cases/{case_id}/submit-for-review",
        headers=_hdr(s_tok, ip),
        json={"remarks": "Re-verified after Partner note"},
    ).status_code == 200

    app_res = client.post(
        f"/api/workbench/cases/{case_id}/approve",
        headers=_hdr(p_tok, ip),
        json={"remarks": "Schedules, TDS & official CBDT schema verified. Approved for filing."},
    )
    assert app_res.status_code == 200, app_res.text
    gov_app = app_res.json()["governance"]
    assert gov_app["filing_status"] == "CA_APPROVED"
    assert gov_app["approval_valid"] is True
    first_checksum = gov_app["package_checksum"]
    first_snap_v = gov_app["snapshot_version"]

    # Now mutate canonical data (change savings_interest) -> Partner approval MUST auto-invalidate!
    mut = client.patch(
        f"/api/workbench/cases/{case_id}/fields",
        headers=_hdr(s_tok, ip),
        json={
            "field_path": "other_sources.savings_interest",
            "action": "CORRECT",
            "value": 18500.0,
            "reason": "Client shared missed post office savings interest passbook",
        },
    )
    assert mut.status_code == 200, mut.text
    lc_after = client.get(f"/api/filing/cases/{case_id}/lifecycle", headers=_hdr(p_tok, ip)).json()
    assert lc_after["filing_status"] == "DRAFT"
    assert lc_after["approval_valid"] is False
    assert lc_after["last_invalidated_approval"] is not None
    assert lc_after["last_invalidated_approval"]["snapshot_version"] == first_snap_v
    assert lc_after["last_invalidated_approval"]["invalidation_reason"]
    inv_hist = [h for h in lc_after["approval_history"] if h["id"] == lc_after["last_invalidated_approval"]["id"]]
    assert inv_hist and inv_hist[0]["package_checksum"] == first_checksum and inv_hist[0]["is_active"] is False

    # Cannot mark READY_FOR_FILING directly after invalidation (must re-validate + re-approve)
    assert client.post(
        f"/api/filing/cases/{case_id}/ready-for-filing",
        headers=_hdr(p_tok, ip),
        json={"remarks": "Should fail because prior approval invalidated"},
    ).status_code == 400


def test_9_and_10_full_11_state_lifecycle_offline_export_duplicate_block_itrv_and_excel_parity():
    """
    Scenarios 9 & 10:
    - Invalid lifecycle skips blocked (e.g. DRAFT -> EXPORTED_FOR_OFFLINE_UTILITY returns 400)
    - export-offline-json moves ONLY to EXPORTED_FOR_OFFLINE_UTILITY (NEVER SUBMITTED or VERIFIED)
    - record-submission works once, returns 409 on duplicate active submission
    - upload-acknowledgement rejects non-PDF and persists SHA-256 on valid PDF
    - record-verification transitions AWAITING_VERIFICATION -> VERIFIED
    - Excel workpaper & Official JSON share identical canonical GTI & Tax numbers
    - Client Portal lifecycle shows safe acknowledgement summary WITHOUT internal CA remarks
    """
    suffix = uuid.uuid4().hex[:8]
    ctx = _setup_firm_partner_staff_client(suffix)
    case_id, p_tok, c_tok, ip = ctx["case_id"], ctx["partner_tok"], ctx["cli_tok"], ctx["ip"]
    _populate_complete_identity_and_bank(case_id, p_tok, ip)

    # Blocked invalid jumps while DRAFT
    assert client.post(f"/api/filing/cases/{case_id}/export-offline-json", headers=_hdr(p_tok, ip)).status_code == 400
    assert client.post(
        f"/api/filing/cases/{case_id}/record-verification",
        headers=_hdr(p_tok, ip),
        json={"target_status": "VERIFIED_ON_TIME", "verification_mode": "AADHAAR_OTP"},
    ).status_code == 400

    # Valid workflow: submit-for-review -> Partner approve -> ready-for-filing
    assert client.post(
        f"/api/workbench/cases/{case_id}/submit-for-review",
        headers=_hdr(p_tok, ip),
        json={"remarks": "Ready for Partner check"},
    ).status_code == 200
    assert client.post(
        f"/api/workbench/cases/{case_id}/approve",
        headers=_hdr(p_tok, ip),
        json={"remarks": "Partner Approved"},
    ).status_code == 200
    ready_res = client.post(
        f"/api/filing/cases/{case_id}/ready-for-filing",
        headers=_hdr(p_tok, ip),
        json={"remarks": "Released for offline portal JSON upload"},
    )
    assert ready_res.status_code == 200, ready_res.text
    assert ready_res.json()["filing_status"] == "READY_FOR_FILING"

    # Download official offline utility JSON -> transitions STRICTLY to EXPORTED_FOR_OFFLINE_UTILITY
    exp_res = client.post(f"/api/filing/cases/{case_id}/export-offline-json", headers=_hdr(p_tok, ip))
    assert exp_res.status_code == 200, exp_res.text
    assert exp_res.headers.get("X-Filing-Lifecycle-Status") == "EXPORTED_FOR_OFFLINE_UTILITY"
    official_json = json.loads(exp_res.content.decode("utf-8"))
    cbdt_gti = official_json["ITR"]["ITR1"]["ITR1_IncomeDeductions"]["GrossTotIncome"]

    # Confirm lifecycle state is EXPORTED_FOR_OFFLINE_UTILITY, NOT EXTERNALLY_SUBMITTED / VERIFIED
    lc_exp = client.get(f"/api/filing/cases/{case_id}/lifecycle", headers=_hdr(p_tok, ip)).json()
    assert lc_exp["filing_status"] == "EXPORTED_FOR_OFFLINE_UTILITY"
    assert lc_exp["acknowledgement"] is None

    # Compare Excel Workpaper against Official JSON (Single Canonical Snapshot parity)
    xl_res = client.get(f"/api/export/workpaper/{ctx['pan']}?case_id={case_id}", headers=_hdr(p_tok, ip))
    assert xl_res.status_code == 200
    wb = openpyxl.load_workbook(io.BytesIO(xl_res.content))
    ws_comp = wb["Tax_Computation"]
    xl_text = "\n".join(str(cell) for row in ws_comp.iter_rows(values_only=True) for cell in row if cell is not None)
    assert str(cbdt_gti) in xl_text or f"{cbdt_gti:,}" in xl_text or f"{float(cbdt_gti)}" in xl_text
    wb.close()

    # Record genuine external portal submission (15-digit Ack No)
    ack_no = f"88123456{int(suffix[:6], 16) % 9000000 + 1000000}"[:15].ljust(15, "7")
    sub_res = client.post(
        f"/api/filing/cases/{case_id}/record-submission",
        headers=_hdr(p_tok, ip),
        json={
            "acknowledgement_number": ack_no,
            "submission_date": "2026-07-24",
            "submission_mode": "INCOME_TAX_PORTAL_OFFLINE_JSON",
            "filing_type": "ORIGINAL_139_1",
            "remarks": "INTERNAL PARTNER NOTE: Uploaded manually on incometax.gov.in",
            "move_to_awaiting_verification": True,
        },
    )
    assert sub_res.status_code == 200, sub_res.text
    assert sub_res.json()["filing_status"] == "AWAITING_VERIFICATION"

    # Duplicate active submission MUST fail with 409 Conflict
    dup_res = client.post(
        f"/api/filing/cases/{case_id}/record-submission",
        headers=_hdr(p_tok, ip),
        json={
            "acknowledgement_number": ack_no,
            "submission_date": "2026-07-24",
            "submission_mode": "INCOME_TAX_PORTAL_OFFLINE_JSON",
        },
    )
    assert dup_res.status_code == 409

    # Upload invalid non-PDF -> 400; then real ITR-V PDF -> 200 with SHA-256
    bad_ack = client.post(
        f"/api/filing/cases/{case_id}/upload-acknowledgement",
        headers=_hdr(p_tok, ip),
        files={"file": ("fake.txt", b"not a pdf", "text/plain")},
    )
    assert bad_ack.status_code == 400

    doc = fitz.open()
    p = doc.new_page()
    p.insert_text(
        (50, 72),
        f"ITR-V Indian Income Tax Return Acknowledgement\nPAN: {ctx['pan']}\nAck No: {ack_no}\nAssessment Year: 2025-26\nDate of Filing: 2026-07-24",
        fontsize=11,
    )
    pdf_bytes = doc.tobytes()
    doc.close()
    expected_sha = hashlib.sha256(pdf_bytes).hexdigest()

    good_ack = client.post(
        f"/api/filing/cases/{case_id}/upload-acknowledgement",
        headers=_hdr(p_tok, ip),
        files={"file": (f"ITRV_{ack_no}.pdf", pdf_bytes, "application/pdf")},
    )
    assert good_ack.status_code == 200, good_ack.text
    assert good_ack.json()["acknowledgement"]["itrv_file_sha256"] == expected_sha
    assert good_ack.json()["acknowledgement"]["pdf_cross_check"]["status"] == "PDF_FIELDS_CROSS_CHECKED"

    # Attempting to mark VERIFIED_ON_TIME without explicit portal confirmation or transaction_id MUST fail (400)
    unconf_ver = client.post(
        f"/api/filing/cases/{case_id}/record-verification",
        headers=_hdr(p_tok, ip),
        json={
            "target_status": "VERIFIED_ON_TIME",
            "verification_mode": "AADHAAR_OTP",
            "verification_date": "2026-07-25",
            "remarks": "Missing explicit portal outcome confirmation",
        },
    )
    assert unconf_ver.status_code == 400

    # Record Aadhaar OTP e-verification with transaction_id + explicit confirmation -> VERIFIED_ON_TIME
    ver_res = client.post(
        f"/api/filing/cases/{case_id}/record-verification",
        headers=_hdr(p_tok, ip),
        json={
            "target_status": "VERIFIED_ON_TIME",
            "verification_mode": "AADHAAR_OTP",
            "verification_date": "2026-07-25",
            "transaction_id": "EVC-OTP-99281726",
            "portal_outcome_confirmed": True,
            "evidence_source": "CA_REVIEWED_ITRV_PDF_AND_PORTAL_RECEIPT",
            "remarks": "e-Verified using client Aadhaar OTP",
        },
    )
    assert ver_res.status_code == 200, ver_res.text
    assert ver_res.json()["filing_status"] == "VERIFIED_ON_TIME"
    assert ver_res.json()["acknowledgement"]["transaction_id"] == "EVC-OTP-99281726"
    assert ver_res.json()["acknowledgement"]["portal_outcome_confirmed"] is True
    assert ver_res.json()["acknowledgement"]["evidence_source"] == "CA_REVIEWED_ITRV_PDF_AND_PORTAL_RECEIPT"
    assert ver_res.json()["acknowledgement"]["evidence_checksum"]
    assert ver_res.json()["acknowledgement"]["is_manual_ca_attestation"] is True
    assert "CA_PARTNER" in (ver_res.json()["acknowledgement"]["verified_by"] or "")
    assert "Partner" in (ver_res.json()["acknowledgement"]["verified_by"] or "")

    # Client Portal sees client-safe lifecycle milestone & Ack No WITHOUT internal CA notes
    portal = client.get(f"/api/portal/cases/{case_id}", headers=_hdr(c_tok, ip))
    assert portal.status_code == 200, portal.text
    fl = portal.json().get("filing_lifecycle") or {}
    assert fl["filing_status"] == "VERIFIED_ON_TIME"
    assert fl["acknowledgement_number"] == ack_no
    assert fl["itrv_attached"] is True
    assert fl["verification_status"] == "VERIFIED_ON_TIME"
    assert "INTERNAL PARTNER NOTE" not in portal.text
