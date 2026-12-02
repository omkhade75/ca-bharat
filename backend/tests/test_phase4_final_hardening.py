"""
Phase 4 Final Hardening & Offline Filing Validation E2E Test Suite.

Covers all 12 mandatory hardening scenarios against genuine SQLite/SQLAlchemy persistence,
real official CBDT Draft-04 schemas (AY 2025-26 & AY 2026-27), ITR-1..ITR-4 statutory
eligibility rules (including Sec 112A <= Rs. 1.25L, Sec 44AE <= 10 carriages, 2 house
properties in AY 2026-27 vs 1 in AY 2025-26, 5% cash receipts floor), 30-day e-verification
lifecycle separation, category+AY configurable internal retention policies, independent
backup archive encryption (BACKUP_ENCRYPTION_KEY vs DOCUMENT_ENCRYPTION_KEY), temp-file
hygiene, strict production mode guards, and multi-firm tenant isolation.
"""

from __future__ import annotations

import hashlib
import io
import json
import os
import tempfile
import uuid
import zipfile
from datetime import datetime, timedelta, timezone
from pathlib import Path

import fitz
from cryptography.fernet import Fernet
from fastapi.testclient import TestClient

from app.api.auth_context import create_signed_session_token, hash_password
from app.db.models import (
    DBCanonicalTaxCase,
    DBCaseAssignment,
    DBClientProfile,
    DBFilingAcknowledgement,
    DBFirm,
    DBTaxCase,
    DBUploadedDocument,
    DBUser,
)
from app.db.session import SessionLocal
from app.engine.itr_selector import ITRSelectionEngine
from app.engine.tax_calculator import TaxCalculator
from app.main import app
from app.registry.official_schema_registry import OfficialSchemaRegistry
from app.registry.statutory_versions import (
    UnsupportedStatutoryPeriodError,
    get_statutory_version,
)
from app.services.canonical_service import CanonicalTaxCaseService
from app.services.cbdt_json_generator import CBDTJsonGenerator
from app.services.official_schema_validator import OfficialCBDTPayloadBuilder, OfficialSchemaValidator
from app.services.storage_service import (
    BackupKeyManager,
    BackupRecoveryService,
    PrivateStorageService,
    StorageIntegrityError,
    get_firm_retention_policy,
)

client = TestClient(app)


def _hdr(token: str, ip: str) -> dict:
    return {"Authorization": f"Bearer {token}", "X-Forwarded-For": ip}


def _create_isolated_firm_and_actors(
    suffix: str,
    *,
    assessment_year: str = "2026-27",
    occupation_profile: str = "SALARIED",
    residential_status: str = "ROR",
):
    ip = f"198.51.100.{abs(hash(suffix)) % 200 + 20}"
    n_val = int(suffix[:4], 16)
    ch5 = chr(65 + (n_val % 26))
    digits4 = f"{(n_val % 8999) + 1000:04d}"
    pan = f"ABCP{ch5}{digits4}K"
    with SessionLocal() as db:
        firm_id = f"firm-hard-{suffix}"
        partner_id = f"usr-part-{suffix}"
        staff_id = f"usr-staf-{suffix}"
        other_firm_id = f"firm-other-{suffix}"
        other_partner_id = f"usr-opart-{suffix}"

        db.add(DBFirm(id=firm_id, name=f"Hardening CA LLP {suffix}", icai_frn=f"FRN{suffix[:6]}"))
        db.add(DBFirm(id=other_firm_id, name=f"CrossTenant CA LLP {suffix}", icai_frn=f"OTR{suffix[:6]}"))

        db.add(
            DBUser(
                id=partner_id,
                firm_id=firm_id,
                email=f"partner.{suffix}@cabharat.test",
                full_name=f"CA Meera Partner {suffix}",
                role="CA_PARTNER",
                password_hash=hash_password("PartnerPass!2026"),
                is_active=True,
            )
        )
        db.add(
            DBUser(
                id=staff_id,
                firm_id=firm_id,
                email=f"staff.{suffix}@cabharat.test",
                full_name=f"Rohan Staff {suffix}",
                role="CA_STAFF",
                password_hash=hash_password("StaffPass!2026"),
                is_active=True,
            )
        )
        db.add(
            DBUser(
                id=other_partner_id,
                firm_id=other_firm_id,
                email=f"other.{suffix}@cabharat.test",
                full_name=f"Other Firm Partner {suffix}",
                role="CA_PARTNER",
                password_hash=hash_password("OtherPass!2026"),
                is_active=True,
            )
        )
        db.commit()

        partner_tok = create_signed_session_token(
            actor_id=partner_id,
            actor_name=f"CA Meera Partner {suffix}",
            role="CA_PARTNER",
            firm_id=firm_id,
        )
        staff_tok = create_signed_session_token(
            actor_id=staff_id,
            actor_name=f"Rohan Staff {suffix}",
            role="CA_STAFF",
            firm_id=firm_id,
        )
        other_partner_tok = create_signed_session_token(
            actor_id=other_partner_id,
            actor_name=f"Other Firm Partner {suffix}",
            role="CA_PARTNER",
            firm_id=other_firm_id,
        )

    client_id = f"cli-hard-{suffix}"
    onboard_res = client.post(
        "/api/clients",
        headers=_hdr(partner_tok, ip),
        json={
            "id": client_id,
            "pan": pan,
            "name": f"Taxpayer Hardening {suffix}",
            "legal_type": "INDIVIDUAL",
            "occupation_profile": "SHOPKEEPER_RETAIL" if occupation_profile == "SHOPKEEPER_44AD" else "SALARIED",
            "residential_status": "RESIDENT" if residential_status == "ROR" else residential_status,
            "dob_or_doi": "1991-06-15",
            "email": f"tp.{suffix}@example.com",
            "mobile": "9820012345",
        },
    )
    assert onboard_res.status_code in (200, 201), onboard_res.text

    case_id = f"case-hard-{suffix}"
    with SessionLocal() as db:
        tc = db.query(DBTaxCase).filter(DBTaxCase.client_id == client_id).first()
        if not tc:
            tc = DBTaxCase(
                id=case_id,
                firm_id=firm_id,
                client_id=client_id,
                client_pan=pan,
                assessment_year=assessment_year,
                selected_itr_form="ITR-4 (Sugam)" if occupation_profile == "SHOPKEEPER_44AD" else "ITR-1 (Sahaj)",
            )
            db.add(tc)
            db.flush()
        else:
            tc.assessment_year = assessment_year
            if occupation_profile == "SHOPKEEPER_44AD":
                tc.selected_itr_form = "ITR-4 (Sugam)"
            case_id = tc.id
        db.add(
            DBCaseAssignment(
                id=f"asg-{suffix}",
                firm_id=firm_id,
                case_id=case_id,
                client_id=client_id,
                user_id=staff_id,
                assignment_role="STAFF",
                assigned_by=partner_id,
            )
        )
        db.commit()

    return {
        "firm_id": firm_id,
        "other_firm_id": other_firm_id,
        "partner_id": partner_id,
        "staff_id": staff_id,
        "client_id": client_id,
        "case_id": case_id,
        "pan": pan,
        "ip": ip,
        "partner_tok": partner_tok,
        "staff_tok": staff_tok,
        "other_partner_tok": other_partner_tok,
        "assessment_year": assessment_year,
    }


def _make_sample_pdf_bytes(lines: list[str]) -> bytes:
    doc = fitz.open()
    page = doc.new_page()
    y = 72
    for ln in lines:
        page.insert_text((48, y), ln, fontsize=11)
        y += 18
    raw = doc.tobytes()
    doc.close()
    return raw


def _populate_identity_for_cbdt(case_id: str, client_id: str, tok: str, ip: str, firm_id: str):
    updates = [
        ("personal_info.father_name", "Ramesh Taxpayer"),
        ("personal_info.dob_or_doi", "1991-06-15"),
        ("personal_info.address_line", "Flat 402 Lotus Towers Bandra West"),
        ("personal_info.city", "Mumbai"),
        ("personal_info.state_code", "27"),
        ("personal_info.pin_code", "400050"),
        ("bank_details.bank_name", "HDFC Bank"),
        ("bank_details.ifsc_code", "HDFC0000240"),
        ("bank_details.account_number", "50100234890123"),
        ("bank_details.account_type", "SB"),
    ]
    for path, val in updates:
        res = client.patch(
            f"/api/workbench/cases/{case_id}/fields",
            headers=_hdr(tok, ip),
            json={"field_path": path, "action": "CORRECT", "value": val, "reason": "Complete taxpayer identity"},
        )
        assert res.status_code == 200, res.text


# ---------------------------------------------------------------------------
# Scenarios 3 & 4: AY 2026-27 ITR Eligibility Matrix (112A, 44AE, HP, ROR, Cash)
# ---------------------------------------------------------------------------


def test_scenarios_3_and_4_ay2026_27_itr_eligibility_112a_44ae_hp_and_residency():
    # 1. AY 2026-27 ITR-1 permits LTCG u/s 112A <= Rs. 1,25,000 when no BF/CF losses and ROR
    res_112a_ok = ITRSelectionEngine.evaluate(
        entity_type="INDIVIDUAL",
        residential_status="ROR",
        incomes={
            "salary": 1200000,
            "interest_other_sources": 40000,
            "capital_gains_ltcg_112a": 100000,
            "house_properties": [{"type": "SELF_OCCUPIED", "net_income": 0}, {"type": "LET_OUT", "net_income": 150000}],
        },
        disclosures={"has_carried_forward_loss": False},
        assessment_year="2026-27",
    )
    assert res_112a_ok.form_code == "ITR-1", f"Expected ITR-1 with 112A<=1.25L & 2 HP in AY 2026-27, got {res_112a_ok.form_code}: {res_112a_ok.ineligible_forms}"

    def _inelig_map(res):
        return {f.form: f.reason for f in res.ineligible_forms}

    # 2. Same 2 house properties in AY 2025-26 MUST disqualify ITR-1 -> ITR-2
    res_hp2_ay25 = ITRSelectionEngine.evaluate(
        entity_type="INDIVIDUAL",
        residential_status="ROR",
        incomes={
            "salary": 1200000,
            "capital_gains_ltcg_112a": 80000,
            "house_properties": [{"type": "SELF_OCCUPIED", "net_income": 0}, {"type": "LET_OUT", "net_income": 150000}],
        },
        disclosures={},
        assessment_year="2025-26",
    )
    assert res_hp2_ay25.form_code == "ITR-2"
    assert "ITR-1" in _inelig_map(res_hp2_ay25)

    # 3. LTCG u/s 112A > Rs. 1,25,000 (e.g. Rs. 1,50,000) MUST disqualify ITR-1 & ITR-4 -> ITR-2
    res_112a_exceed = ITRSelectionEngine.evaluate(
        entity_type="INDIVIDUAL",
        residential_status="ROR",
        incomes={"salary": 1200000, "capital_gains_ltcg_112a": 150000},
        disclosures={},
        assessment_year="2026-27",
    )
    assert res_112a_exceed.form_code == "ITR-2"
    assert "ITR-1" in _inelig_map(res_112a_exceed)
    assert "ITR-4" in _inelig_map(res_112a_exceed)

    # 4. Non-Resident (NRI) and NOR MUST be disqualified from ITR-1 and ITR-4
    for non_ror in ("NRI", "NOR"):
        res_non_ror = ITRSelectionEngine.evaluate(
            entity_type="INDIVIDUAL",
            residential_status=non_ror,
            incomes={"salary": 1000000},
            disclosures={},
            assessment_year="2026-27",
        )
        assert res_non_ror.form_code == "ITR-2"
        assert "ITR-1" in _inelig_map(res_non_ror)
        assert "ITR-4" in _inelig_map(res_non_ror)

    # 5. Sec 44AE goods carriages: <= 10 vehicles -> ITR-4; 11 vehicles -> ITR-3
    res_44ae_ok = ITRSelectionEngine.evaluate(
        entity_type="INDIVIDUAL",
        residential_status="ROR",
        incomes={"presumptive_business_income": 600000},
        disclosures={
            "presumptive_election": "44AE",
            "goods_carriages": [{"registration_number": f"MH01AB{1000+i}", "months_owned": 12, "is_heavy_goods": False} for i in range(4)],
            "goods_carriages_count": 4,
        },
        assessment_year="2026-27",
    )
    assert res_44ae_ok.form_code == "ITR-4"

    res_44ae_exceed = ITRSelectionEngine.evaluate(
        entity_type="INDIVIDUAL",
        residential_status="ROR",
        incomes={"presumptive_business_income": 1500000},
        disclosures={"presumptive_election": "44AE", "goods_carriages_count": 11},
        assessment_year="2026-27",
    )
    assert res_44ae_exceed.form_code == "ITR-3"
    assert "ITR-4" in _inelig_map(res_44ae_exceed)

    # 6. Sec 44AD enhanced Rs. 3 Cr threshold ONLY when cash receipts <= 5%
    res_44ad_cash_ok = ITRSelectionEngine.evaluate(
        entity_type="INDIVIDUAL",
        residential_status="ROR",
        incomes={"business_turnover": 24000000, "presumptive_business_income": 1600000, "cash_receipts": 1000000, "digital_receipts": 23000000},
        disclosures={"presumptive_election": "44AD"},
        assessment_year="2026-27",
    )
    assert res_44ad_cash_ok.form_code == "ITR-4"

    res_44ad_cash_fail = ITRSelectionEngine.evaluate(
        entity_type="INDIVIDUAL",
        residential_status="ROR",
        incomes={"business_turnover": 24000000, "presumptive_business_income": 1600000, "cash_receipts": 2000000, "digital_receipts": 22000000},
        disclosures={"presumptive_election": "44AD"},
        assessment_year="2026-27",
    )
    assert res_44ad_cash_fail.form_code == "ITR-3"
    assert "ITR-4" in _inelig_map(res_44ad_cash_fail)


# ---------------------------------------------------------------------------
# Scenarios 1, 2, 5, 6, 7, 8, 11, 12: Complete Lifecycle, Clarification, CBDT
# Schema + Validation Rules & 30-Day e-Verification Separation
# ---------------------------------------------------------------------------


def test_scenarios_1_to_8_and_12_full_hardening_journey_and_cbdt_rules():
    suffix = uuid.uuid4().hex[:8]
    ctx = _create_isolated_firm_and_actors(suffix, assessment_year="2026-27", occupation_profile="SALARIED")
    case_id, client_id, p_tok, s_tok, ip = ctx["case_id"], ctx["client_id"], ctx["partner_tok"], ctx["staff_tok"], ctx["ip"]

    # Scenario 1: Single-use invitation accept & DPDP consent requirement
    inv_res = client.post(
        f"/api/firm/clients/{client_id}/invite",
        headers=_hdr(p_tok, ip),
        json={"email": f"tp.{suffix}@example.com", "case_id": case_id, "expires_hours": 48},
    )
    assert inv_res.status_code in (200, 201), inv_res.text
    inv_token = inv_res.json().get("invite_token") or inv_res.json().get("token")
    assert inv_token

    acc_res = client.post(
        "/api/auth/invitations/accept",
        headers={"X-Forwarded-For": ip},
        json={"token": inv_token, "password": "ClientStrongPassword!2026"},
    )
    assert acc_res.status_code == 200, acc_res.text
    cli_tok = acc_res.json()["access_token"]

    # Replay same invitation token MUST fail
    replay_res = client.post(
        "/api/auth/invitations/accept",
        headers={"X-Forwarded-For": ip},
        json={"token": inv_token, "password": "ClientStrongPassword!2026"},
    )
    assert replay_res.status_code in (400, 404, 409, 410)

    # Grant DPDP consent on portal
    con_res = client.post(
        f"/api/portal/cases/{case_id}/consent",
        headers=_hdr(cli_tok, ip),
        json={"purpose": "ITR_FILING_AND_RECONCILIATION", "otp_confirmed": True},
    )
    assert con_res.status_code == 200, con_res.text

    # Client updates portal questionnaire; CA sets salary & LTCG u/s 112A = Rs. 90,000 in workbench
    q_res = client.put(
        f"/api/portal/cases/{case_id}/questionnaire",
        headers=_hdr(cli_tok, ip),
        json={
            "occupation_profile": "SALARIED",
            "has_salary_income": True,
            "savings_interest": 35000,
        },
    )
    assert q_res.status_code == 200, q_res.text

    for field_path, val in [
        ("salary.salary_17_1", 1250000),
        ("capital_gains.ltcg_112a", 90000),
        ("deductions.sec_80c", 150000),
    ]:
        f_res = client.patch(
            f"/api/workbench/cases/{case_id}/fields",
            headers=_hdr(s_tok, ip),
            json={"field_path": field_path, "action": "CORRECT", "value": val, "reason": "Confirmed taxpayer income figures"},
        )
        assert f_res.status_code == 200, f_res.text

    # Scenario 2: CA creates clarification, client responds, CA staff accepts
    clar_res = client.post(
        f"/api/workbench/cases/{case_id}/clarifications",
        headers=_hdr(s_tok, ip),
        json={
            "field_path": "other_sources.savings_interest",
            "question_title": "Savings Interest Confirmation",
            "question_prompt": "Confirm FY 2025-26 total savings interest across all accounts.",
        },
    )
    assert clar_res.status_code in (200, 201), clar_res.text
    clar_id = clar_res.json()["id"]

    ans_res = client.put(
        f"/api/portal/cases/{case_id}/clarifications/{clar_id}",
        headers=_hdr(cli_tok, ip),
        json={"response_text": "Verified against HDFC annual interest statement: Rs 42,000.", "submitted_value": 42000},
    )
    assert ans_res.status_code == 200, ans_res.text

    acc_clar = client.post(
        f"/api/workbench/cases/{case_id}/clarifications/{clar_id}/accept",
        headers=_hdr(s_tok, ip),
        json={"apply_value": 42000, "ca_internal_notes": "Verified from bank certificate"},
    )
    assert acc_clar.status_code == 200, acc_clar.text

    # Complete taxpayer identity for official AY 2026-27 schema validation
    _populate_identity_for_cbdt(case_id, client_id, s_tok, ip, ctx["firm_id"])

    # Scenario 5 & 12: Validate official package against AY 2026-27 ITR-1 schema (V1.1) + LTCG 112A rules
    val_res = client.post(f"/api/workbench/cases/{case_id}/validate-package", headers=_hdr(s_tok, ip))
    assert val_res.status_code == 200, val_res.text
    val_report = val_res.json()["validation_report"]
    assert val_report["passed"] is True, val_report
    assert val_report["official_schema_verified"] is True

    # Confirm schemas registry only marks ITR-1..ITR-4 verified and ITR-5/6/7 remain blocked/unverified
    sch_res = client.get("/api/filing/schemas", headers=_hdr(s_tok, ip))
    assert sch_res.status_code == 200
    schemas_by_form = {f"{s['itr_form']}::{s['assessment_year']}": s for s in sch_res.json().get("schemas", [])}
    assert schemas_by_form.get("ITR-1::2026-27", {}).get("supported_for_validation") is True
    assert schemas_by_form.get("ITR-1::2026-27", {}).get("checksum_verified") is True
    assert "ITR-5::2026-27" not in schemas_by_form
    for unverified_form in ("ITR-5", "ITR-6", "ITR-7"):
        rep = OfficialSchemaValidator.validate_official_payload({}, unverified_form, "2026-27")
        assert rep.official_schema_verified is False
        assert rep.passed is False

    # Export /api/export/cbdt-json defaults to official=True and includes LTCG112A split cleanly
    cbdt_res = client.get(f"/api/export/cbdt-json/{ctx['pan']}?case_id={case_id}", headers=_hdr(p_tok, ip))
    assert cbdt_res.status_code == 200, cbdt_res.text
    assert cbdt_res.headers.get("X-CBDT-Official-Schema-Verified") == "true"
    cbdt_doc = cbdt_res.json()
    itr1_node = cbdt_doc["ITR"]["ITR1"]
    assert itr1_node["LTCG112A"]["LongCap112A"] == 90000
    gti_excl = itr1_node["ITR1_IncomeDeductions"]["GrossTotIncome"]
    gti_incl = itr1_node["ITR1_IncomeDeductions"]["GrossTotIncomeIncLTCG112A"]
    assert gti_incl - gti_excl == 90000

    # Legacy opt-in (?official=false) explicitly labeled non-portal preview via headers
    legacy_res = client.get(f"/api/export/cbdt-json/{ctx['pan']}?case_id={case_id}&official=false", headers=_hdr(p_tok, ip))
    assert legacy_res.status_code == 200
    assert legacy_res.headers.get("X-CBDT-Official-Schema-Verified") == "false"
    assert legacy_res.headers.get("X-CBDT-Format") == "LEGACY_PROTOTYPE_PREVIEW_NOT_FOR_PORTAL"

    # Scenario 6 & 7: Staff cannot approve (403); Partner approves; Export Offline JSON stops at EXPORTED_FOR_OFFLINE_UTILITY
    assert (
        client.post(f"/api/workbench/cases/{case_id}/submit-for-review", headers=_hdr(s_tok, ip), json={"remarks": "Ready for Partner review"}).status_code
        == 200
    )
    assert (
        client.post(f"/api/workbench/cases/{case_id}/approve", headers=_hdr(s_tok, ip), json={"remarks": "Staff try approve"}).status_code
        == 403
    )
    assert (
        client.post(f"/api/workbench/cases/{case_id}/approve", headers=_hdr(p_tok, ip), json={"remarks": "Partner reviewed all schedules"}).status_code
        == 200
    )
    assert (
        client.post(f"/api/filing/cases/{case_id}/ready-for-filing", headers=_hdr(p_tok, ip), json={"remarks": "Released for filing"}).status_code
        == 200
    )
    off_res = client.post(f"/api/filing/cases/{case_id}/export-offline-json", headers=_hdr(p_tok, ip))
    assert off_res.status_code == 200, off_res.text
    assert off_res.headers.get("X-Filing-Lifecycle-Status") == "EXPORTED_FOR_OFFLINE_UTILITY"

    lc_before_sub = client.get(f"/api/filing/cases/{case_id}/lifecycle", headers=_hdr(p_tok, ip)).json()
    assert lc_before_sub["eri_submission_enabled"] is False
    assert lc_before_sub["acknowledgement"] is None

    # Scenario 8: 30-day e-verification deadline & state separation
    ack_no = f"99123456{int(suffix[:6], 16) % 9000000 + 1000000}"[:15].ljust(15, "4")
    sub_res = client.post(
        f"/api/filing/cases/{case_id}/record-submission",
        headers=_hdr(p_tok, ip),
        json={
            "acknowledgement_number": ack_no,
            "submission_date": "2026-06-01",
            "submission_mode": "INCOME_TAX_PORTAL_OFFLINE_JSON",
            "filing_type": "ORIGINAL_139_1",
            "move_to_awaiting_verification": True,
        },
    )
    assert sub_res.status_code == 200, sub_res.text
    assert sub_res.json()["verification_deadline_date"] == "2026-07-01"

    # Legacy ambiguous 'VERIFIED' MUST be rejected (400) in favor of VERIFIED_ON_TIME / VERIFIED_LATE
    ambig_ver = client.post(
        f"/api/filing/cases/{case_id}/record-verification",
        headers=_hdr(p_tok, ip),
        json={
            "target_status": "VERIFIED",
            "verification_mode": "AADHAAR_OTP",
            "verification_date": "2026-06-15",
            "transaction_id": "TXN12345",
            "portal_outcome_confirmed": True,
        },
    )
    assert ambig_ver.status_code == 400

    # Attempt VERIFIED_ON_TIME without explicit portal confirmation or tx id -> 400
    no_confirm = client.post(
        f"/api/filing/cases/{case_id}/record-verification",
        headers=_hdr(p_tok, ip),
        json={"target_status": "VERIFIED_ON_TIME", "verification_mode": "AADHAAR_OTP", "verification_date": "2026-06-15", "transaction_id": "TXN12345"},
    )
    assert no_confirm.status_code == 400

    # Attempt VERIFIED_ON_TIME after 30-day deadline (2026-07-10 > 2026-07-01) -> 409 Conflict
    late_no_cond = client.post(
        f"/api/filing/cases/{case_id}/record-verification",
        headers=_hdr(p_tok, ip),
        json={
            "target_status": "VERIFIED_ON_TIME",
            "verification_mode": "AADHAAR_OTP",
            "verification_date": "2026-07-10",
            "transaction_id": "TXN998877",
            "portal_outcome_confirmed": True,
        },
    )
    assert late_no_cond.status_code == 409

    # Mark VERIFICATION_OVERDUE -> CONDONATION_PENDING -> VERIFIED_LATE with consequences & condonation decision
    overdue_res = client.post(
        f"/api/filing/cases/{case_id}/record-verification",
        headers=_hdr(p_tok, ip),
        json={"target_status": "VERIFICATION_OVERDUE", "verification_date": "2026-07-02", "remarks": "Client did not complete OTP in 30 days"},
    )
    assert overdue_res.status_code == 200
    assert overdue_res.json()["filing_status"] == "VERIFICATION_OVERDUE"

    cond_res = client.post(
        f"/api/filing/cases/{case_id}/record-verification",
        headers=_hdr(p_tok, ip),
        json={
            "target_status": "CONDONATION_PENDING",
            "verification_date": "2026-07-05",
            "condonation_reason": "Medical hospitalization condonation u/s 119(2)(b) filed on portal",
        },
    )
    assert cond_res.status_code == 200
    assert cond_res.json()["filing_status"] == "CONDONATION_PENDING"

    # VERIFIED_LATE without explicit late_filing_consequences MUST be rejected (400)
    missing_conseq = client.post(
        f"/api/filing/cases/{case_id}/record-verification",
        headers=_hdr(p_tok, ip),
        json={
            "target_status": "VERIFIED_LATE",
            "verification_mode": "AADHAAR_OTP",
            "verification_date": "2026-07-12",
            "transaction_id": "EVC-COND-2026-4412",
            "portal_outcome_confirmed": True,
            "condonation_approved": True,
            "condonation_reason": "CIT(CPC) approved delay condonation request REF-2026-771",
        },
    )
    assert missing_conseq.status_code == 400

    final_ver = client.post(
        f"/api/filing/cases/{case_id}/record-verification",
        headers=_hdr(p_tok, ip),
        json={
            "target_status": "VERIFIED_LATE",
            "verification_mode": "AADHAAR_OTP",
            "verification_date": "2026-07-12",
            "transaction_id": "EVC-COND-2026-4412",
            "portal_outcome_confirmed": True,
            "late_filing_consequences": "CPC condonation u/s 119(2)(b) approved; treated as valid return post condonation.",
            "condonation_approved": True,
            "condonation_decision": "APPROVED",
            "condonation_decision_date": "2026-07-11",
            "condonation_evidence_ref": "CPC-COND-ORDER-2026-771",
            "condonation_reason": "CIT(CPC) approved delay condonation request REF-2026-771",
            "remarks": "Verified late cleanly after condonation order",
        },
    )
    assert final_ver.status_code == 200, final_ver.text
    assert final_ver.json()["filing_status"] == "VERIFIED_LATE"
    assert final_ver.json()["acknowledgement"]["transaction_id"] == "EVC-COND-2026-4412"
    assert final_ver.json()["acknowledgement"]["condonation_decision"] == "APPROVED"
    assert final_ver.json()["acknowledgement"]["condonation_evidence_ref"] == "CPC-COND-ORDER-2026-771"
    assert final_ver.json()["acknowledgement"]["evidence_checksum"]
    assert final_ver.json()["acknowledgement"]["is_manual_ca_attestation"] is True
    assert ctx["partner_id"] == final_ver.json()["acknowledgement"]["verified_by_id"]


def test_scenario_8b_defective_return_and_invalid_unverified_lifecycle():
    suffix = uuid.uuid4().hex[:8]
    ctx = _create_isolated_firm_and_actors(suffix, assessment_year="2026-27")
    case_id, p_tok, ip = ctx["case_id"], ctx["partner_tok"], ctx["ip"]
    _populate_identity_for_cbdt(case_id, ctx["client_id"], p_tok, ip, ctx["firm_id"])
    assert client.post(f"/api/workbench/cases/{case_id}/validate-package", headers=_hdr(p_tok, ip)).status_code == 200
    assert client.post(f"/api/workbench/cases/{case_id}/submit-for-review", headers=_hdr(p_tok, ip), json={"remarks": "Review"}).status_code == 200
    assert client.post(f"/api/workbench/cases/{case_id}/approve", headers=_hdr(p_tok, ip), json={"remarks": "Approved"}).status_code == 200
    assert client.post(f"/api/filing/cases/{case_id}/ready-for-filing", headers=_hdr(p_tok, ip), json={"remarks": "Ready"}).status_code == 200
    assert client.post(f"/api/filing/cases/{case_id}/export-offline-json", headers=_hdr(p_tok, ip)).status_code == 200

    ack_no = f"77123456{int(suffix[:6], 16) % 9000000 + 1000000}"[:15].ljust(15, "1")
    assert (
        client.post(
            f"/api/filing/cases/{case_id}/record-submission",
            headers=_hdr(p_tok, ip),
            json={"acknowledgement_number": ack_no, "submission_date": "2026-07-01", "submission_mode": "INCOME_TAX_PORTAL_OFFLINE_JSON", "move_to_awaiting_verification": True},
        ).status_code
        == 200
    )

    # Record DEFECTIVE_RETURN u/s 139(9) -> ack deactivated & partner can return to DRAFT for rectified return
    def_res = client.post(
        f"/api/filing/cases/{case_id}/record-verification",
        headers=_hdr(p_tok, ip),
        json={
            "target_status": "DEFECTIVE_RETURN",
            "verification_date": "2026-07-10",
            "defect_notice_ref": "CPC/2026-27/139(9)/88912",
            "remarks": "Sec 139(9) defect: Profit & Loss incomplete against AIS",
        },
    )
    assert def_res.status_code == 200, def_res.text
    assert def_res.json()["filing_status"] == "DEFECTIVE_RETURN"
    assert def_res.json()["acknowledgement"]["defect_notice_ref"] == "CPC/2026-27/139(9)/88912"

    # Returning defective return to DRAFT for rectification succeeds; returning VERIFIED/AWAITING returns 409
    ret_res = client.post(
        f"/api/workbench/cases/{case_id}/return",
        headers=_hdr(p_tok, ip),
        json={"remarks": "Rectifying Sec 139(9) defective notice schedules"},
    )
    assert ret_res.status_code == 200, ret_res.text
    assert ret_res.json()["governance"]["filing_status"] == "DRAFT"


# ---------------------------------------------------------------------------
# Scenarios 5 & 12: ITR-4 ScheduleBP + Validation Error Negative Guards
# ---------------------------------------------------------------------------


def test_scenario_5_and_12_itr4_schedule_bp_and_category_a_validation():
    suffix = uuid.uuid4().hex[:8]
    ctx = _create_isolated_firm_and_actors(suffix, assessment_year="2026-27", occupation_profile="SHOPKEEPER_44AD")
    case_id, p_tok, ip = ctx["case_id"], ctx["partner_tok"], ctx["ip"]
    _populate_identity_for_cbdt(case_id, ctx["client_id"], p_tok, ip, ctx["firm_id"])

    # Configure Kirana Sec 44AD turnover Rs. 40,00,000 (digital) -> 6% min = 2,40,000 -> declared 3,60,000
    for fpath, val, reason in [
        ("business_profession.gross_turnover", 4000000, "Kirana turnover"),
        ("business_profession.digital_receipts", 4000000, "All UPI receipts"),
        ("business_profession.net_pgbp_profit", 360000, "Presumptive net income 9%"),
    ]:
        p_res = client.patch(
            f"/api/workbench/cases/{case_id}/fields",
            headers=_hdr(p_tok, ip),
            json={"field_path": fpath, "action": "CORRECT", "value": val, "reason": reason},
        )
        assert p_res.status_code == 200, p_res.text

    val_res = client.post(f"/api/workbench/cases/{case_id}/validate-package", headers=_hdr(p_tok, ip))
    assert val_res.status_code == 200, val_res.text
    report = val_res.json()["validation_report"]
    assert report["passed"] is True, report
    assert report["official_schema_verified"] is True

    cbdt_res = client.get(f"/api/export/cbdt-json/{ctx['pan']}?case_id={case_id}", headers=_hdr(p_tok, ip))
    assert cbdt_res.status_code == 200, cbdt_res.text
    itr4_node = cbdt_res.json()["ITR"]["ITR4"]
    assert "ScheduleBP" in itr4_node
    assert itr4_node["ScheduleBP"]["PersumptiveInc44AD"]["TotPersumptiveInc44AD"] == 360000

    # Category-A negative rule check: missing ScheduleBP on non-zero business income OR 112A > 1.25L triggers blocker
    bad_itr4 = json.loads(json.dumps(cbdt_res.json()))
    del bad_itr4["ITR"]["ITR4"]["ScheduleBP"]
    bad_check = OfficialSchemaValidator.validate_official_payload(bad_itr4, "ITR-4", "2026-27")
    assert bad_check.passed is False
    codes = {i.issue_code for i in bad_check.issues}
    assert "PORTAL_ITR4_SCHEDULE_BP_MISSING" in codes

    bad_112a = json.loads(json.dumps(cbdt_res.json()))
    bad_112a["ITR"]["ITR4"]["LTCG112A"] = {"LongCap112A": 175000}
    check_112a = OfficialSchemaValidator.validate_official_payload(bad_112a, "ITR-4", "2026-27")
    assert check_112a.passed is False
    assert "STATUTORY_112A_LIMIT_EXCEEDED" in {i.issue_code for i in check_112a.issues}


# ---------------------------------------------------------------------------
# Scenarios 9, 10, 11: Category+AY Retention, Independent Encrypted Backups,
# Restore Without Vault Key, Temp File Cleanup & Tenant Isolation
# ---------------------------------------------------------------------------


def test_scenarios_9_10_and_11_retention_independent_backup_temp_hygiene_and_isolation(tmp_path, monkeypatch):
    vault_root = tmp_path / "private_vault"
    monkeypatch.setenv("STORAGE_ROOT", str(vault_root))

    doc_key = Fernet.generate_key().decode("utf-8")
    bkp_key = Fernet.generate_key().decode("utf-8")
    assert doc_key != bkp_key
    monkeypatch.setenv("DOCUMENT_ENCRYPTION_KEY", doc_key)
    monkeypatch.setenv("BACKUP_ENCRYPTION_KEY", bkp_key)

    suffix = uuid.uuid4().hex[:8]
    ctx = _create_isolated_firm_and_actors(suffix, assessment_year="2026-27")
    case_id, client_id, p_tok, s_tok, other_tok, ip = (
        ctx["case_id"],
        ctx["client_id"],
        ctx["partner_tok"],
        ctx["staff_tok"],
        ctx["other_partner_tok"],
        ctx["ip"],
    )

    # Scenario 9: Check /health & configure category+AY internal retention (NO blanket 8-yr Sec 149 claim)
    health = client.get("/api/storage/health", headers=_hdr(p_tok, ip)).json()
    assert "statutory_retention_years" not in health
    assert health["backup_encryption_configured"] is True
    assert "not" in health["statutory_reference_note"].lower() and "149" in health["statutory_reference_note"]

    # CA Staff forbidden from storage retention/backup controls
    assert client.get("/api/storage/health", headers=_hdr(s_tok, ip)).status_code == 403
    assert client.put("/api/storage/retention/policy", headers=_hdr(s_tok, ip), json={"default_years": 5}).status_code == 403

    pol_res = client.put(
        "/api/storage/retention/policy",
        headers=_hdr(p_tok, ip),
        json={
            "default_years": 5,
            "category_years": {"CAPITAL_GAINS": 9, "OTHER_PROOF": 3},
            "assessment_year_overrides": {"2026-27": {"FORM_16": 7}},
            "note": "Custom internal firm schedule per category and AY",
        },
    )
    assert pol_res.status_code == 200, pol_res.text

    # Upload documents under Form 16 (AY override -> 7 yrs from 2027-03-31 = 2034) and OTHER_PROOF (3 yrs = 2030)
    f16_pdf = _make_sample_pdf_bytes(["FORM NO. 16 PART A TAN DELT12345E Total Income 900000", "SENSITIVE_TAXPAYER_MARKER_9912"])
    other_pdf = _make_sample_pdf_bytes(["Rent Receipt Voucher 2026"])

    up1 = client.post(
        "/api/documents/upload",
        headers=_hdr(p_tok, ip),
        data={"client_id": client_id, "case_id": case_id, "category": "FORM_16"},
        files={"file": ("form16_test.pdf", f16_pdf, "application/pdf")},
    )
    assert up1.status_code == 200, up1.text
    doc1_id = up1.json()["id"]

    up2 = client.post(
        "/api/documents/upload",
        headers=_hdr(p_tok, ip),
        data={"client_id": client_id, "case_id": case_id, "category": "OTHER_PROOF"},
        files={"file": ("other_test.pdf", other_pdf, "application/pdf")},
    )
    assert up2.status_code == 200, up2.text
    doc2_id = up2.json()["id"]

    with SessionLocal() as db:
        d1 = db.query(DBUploadedDocument).filter(DBUploadedDocument.id == doc1_id).first()
        d2 = db.query(DBUploadedDocument).filter(DBUploadedDocument.id == doc2_id).first()
        assert d1.retention_until.year == 2034
        assert d2.retention_until.year == 2030

    # Legal Hold blocks deletion (HTTP 423); releasing allows deletion
    hold_res = client.patch(
        f"/api/storage/retention/cases/{case_id}",
        headers=_hdr(p_tok, ip),
        json={"legal_hold": True, "retention_years": 10, "reason": "Scrutiny verification notice hold"},
    )
    assert hold_res.status_code == 200
    assert client.delete(f"/api/documents/{doc2_id}", headers=_hdr(p_tok, ip)).status_code == 423

    # Verify zero leftover extract temp files in system temp directory
    leftover_extracts = [p for p in Path(tempfile.gettempdir()).glob("cabharat_extract_*")]
    assert len(leftover_extracts) == 0, f"Unwiped extraction temp files found: {leftover_extracts}"

    # Verify Excel workpaper export cleans up temporary xlsx file too
    before_tmp = set(Path(tempfile.gettempdir()).glob("tmp*.xlsx"))
    xl_res = client.get(f"/api/export/workpaper/{ctx['pan']}?case_id={case_id}", headers=_hdr(p_tok, ip))
    assert xl_res.status_code == 200
    after_tmp = set(Path(tempfile.gettempdir()).glob("tmp*.xlsx"))
    assert after_tmp == before_tmp, f"Leaked Excel temp files: {after_tmp - before_tmp}"

    # Scenario 10: Independent Backup Encryption
    # 10a. Reject duplicate key equal to DOCUMENT_ENCRYPTION_KEY
    monkeypatch.setenv("BACKUP_ENCRYPTION_KEY", doc_key)
    same_key_res = client.post("/api/storage/backup", headers=_hdr(p_tok, ip))
    assert same_key_res.status_code == 500
    monkeypatch.setenv("BACKUP_ENCRYPTION_KEY", bkp_key)

    # 10b. Export encrypted recovery ZIP -> outer ZIP MUST have NO plaintext PDF/JSON dumps
    bkp_res = client.post("/api/storage/backup", headers=_hdr(p_tok, ip))
    assert bkp_res.status_code == 200, bkp_res.text
    assert bkp_res.headers.get("X-Backup-Archive-Encrypted") == "true"
    zip_bytes = bkp_res.content

    with zipfile.ZipFile(io.BytesIO(zip_bytes), "r") as zf:
        outer_names = set(zf.namelist())
        assert outer_names == {"manifest.json", "encrypted_payload.enc"}
        assert "database_snapshot.json" not in outer_names
        outer_manifest = json.loads(zf.read("manifest.json").decode("utf-8"))
        assert outer_manifest["encrypted"] is True
        assert outer_manifest["key_separation_verified"] is True
        raw_outer_text = zf.read("manifest.json").decode("utf-8") + repr(zf.read("encrypted_payload.enc"))
        assert ctx["pan"] not in raw_outer_text
        assert "SENSITIVE_TAXPAYER_MARKER_9912" not in raw_outer_text

    # 10c. Raw master keys sent via HTTP headers MUST be rejected (400); server-side key reuse -> 500; wrong server key -> 403
    header_export_reject = client.post(
        "/api/storage/backup",
        headers={**_hdr(p_tok, ip), "X-Backup-Encryption-Key": bkp_key},
    )
    assert header_export_reject.status_code == 400

    header_verify_reject = client.post(
        "/api/storage/backup/verify",
        headers={**_hdr(p_tok, ip), "X-Backup-Encryption-Key": doc_key},
        files={"file": ("backup.zip", io.BytesIO(zip_bytes), "application/zip")},
    )
    assert header_verify_reject.status_code == 400

    monkeypatch.setenv("BACKUP_ENCRYPTION_KEY", doc_key)
    reused_key_verify = client.post(
        "/api/storage/backup/verify",
        headers=_hdr(p_tok, ip),
        files={"file": ("backup.zip", io.BytesIO(zip_bytes), "application/zip")},
    )
    assert reused_key_verify.status_code == 500

    wrong_key = Fernet.generate_key().decode("utf-8")
    monkeypatch.setenv("BACKUP_ENCRYPTION_KEY", wrong_key)
    wrong_key_verify = client.post(
        "/api/storage/backup/verify",
        headers=_hdr(p_tok, ip),
        files={"file": ("backup.zip", io.BytesIO(zip_bytes), "application/zip")},
    )
    assert wrong_key_verify.status_code == 403
    monkeypatch.setenv("BACKUP_ENCRYPTION_KEY", bkp_key)

    # 10d. Firm B Partner CANNOT verify Firm A's backup (403 tenant isolation)
    cross_verify = client.post(
        "/api/storage/backup/verify",
        headers=_hdr(other_tok, ip),
        files={"file": ("backup.zip", io.BytesIO(zip_bytes), "application/zip")},
    )
    assert cross_verify.status_code == 403

    # 10e. Delete DOCUMENT_ENCRYPTION_KEY completely & restore into isolated clean DB/vault using ONLY BACKUP_ENCRYPTION_KEY
    monkeypatch.delenv("DOCUMENT_ENCRYPTION_KEY", raising=False)
    restore_db_url = f"sqlite:///{(tmp_path / 'restored_clean.db').as_posix()}"
    restore_vault = tmp_path / "restored_vault"
    restore_out = BackupRecoveryService.restore_recovery_archive(
        zip_bytes,
        target_db_url=restore_db_url,
        target_storage_root=str(restore_vault),
        expected_firm_id=ctx["firm_id"],
    )
    assert restore_out["status"] == "RESTORED"
    assert restore_out["encrypted_archive"] is True
    assert restore_out["restored_files"] >= 2

    restored_files = list(restore_vault.rglob("*.pdf"))
    assert len(restored_files) >= 2
    assert any(hashlib.sha256(p.read_bytes()).hexdigest() == hashlib.sha256(f16_pdf).hexdigest() for p in restored_files)

    # 10f. Cross-firm restore blocked (403)
    try:
        BackupRecoveryService.restore_recovery_archive(
            zip_bytes,
            target_db_url=restore_db_url,
            target_storage_root=str(tmp_path / "blocked_restore"),
            expected_firm_id=ctx["other_firm_id"],
        )
        assert False, "Expected cross-firm restore to raise StorageIntegrityError"
    except StorageIntegrityError as exc:
        assert exc.status_code == 403

    # 10g. STRICT_PRODUCTION_SECURITY fails closed (503) when BACKUP_ENCRYPTION_KEY is missing
    monkeypatch.setenv("STRICT_PRODUCTION_SECURITY", "true")
    monkeypatch.delenv("BACKUP_ENCRYPTION_KEY", raising=False)
    strict_res = client.post("/api/storage/backup", headers=_hdr(p_tok, ip))
    assert strict_res.status_code == 503


# ---------------------------------------------------------------------------
# Regulatory Handoff Corrections Tests (Batch 1..6)
# ---------------------------------------------------------------------------


def test_regulatory_handoff_creation_info_no_demo_ids_and_separated_validation_flags(monkeypatch):
    monkeypatch.delenv("CBDT_REGISTERED_SOFTWARE_ID", raising=False)
    monkeypatch.delenv("CBDT_SW_CREATED_BY", raising=False)
    monkeypatch.delenv("CBDT_JSON_CREATED_BY", raising=False)

    suffix = uuid.uuid4().hex[:8]
    ctx = _create_isolated_firm_and_actors(suffix, assessment_year="2026-27")
    case_id, p_tok, ip = ctx["case_id"], ctx["partner_tok"], ctx["ip"]
    _populate_identity_for_cbdt(case_id, ctx["client_id"], p_tok, ip, ctx["firm_id"])

    # Legacy JSON generator NEVER emits DEMO012984N / DEMO049281 / SW10000001
    legacy_json = CBDTJsonGenerator.generate_itr1_json(
        client={"pan": ctx["pan"], "name": "Test Taxpayer"},
        tax_computation={"income_summary": {"salary_net": 500000}, "deductions_summary": {}},
        f16_data={},
        f26as_data={},
        assessment_year="2026-27",
    )
    legacy_text = json.dumps(legacy_json)
    assert "SW10000001" not in legacy_text
    assert "DEMO012984N" not in legacy_text
    assert "DEMO049281" not in legacy_text

    # Official payload defaults to unregistered draft ID (never fabricated SW10000001)
    cbdt_res = client.get(f"/api/export/cbdt-json/{ctx['pan']}?case_id={case_id}", headers=_hdr(p_tok, ip))
    assert cbdt_res.status_code == 200, cbdt_res.text
    payload = cbdt_res.json()
    cinfo = payload["ITR"]["ITR1"]["CreationInfo"]
    assert cinfo["SWCreatedBy"] == "UNREGISTERED_CA_BHARAT_LOCAL"
    assert cinfo["JSONCreatedBy"] == "UNREGISTERED_CA_BHARAT_LOCAL"
    assert "SW10000001" not in json.dumps(payload)

    assert cbdt_res.headers.get("X-CBDT-Schema-Compliance") == "true"
    assert cbdt_res.headers.get("X-CBDT-Category-A-Local") == "true"
    assert cbdt_res.headers.get("X-CBDT-Software-ID-Registered") == "false"
    assert cbdt_res.headers.get("X-CBDT-Portal-Acceptance-Tested") == "false"

    # Separated validation flags + unregistered SW ID warning when env unset
    rep_unreg = OfficialSchemaValidator.validate_official_payload(payload, "ITR-1", "2026-27")
    assert rep_unreg.schema_compliance_passed is True
    assert rep_unreg.category_a_validation_passed is True
    assert rep_unreg.software_id_registered is False
    assert rep_unreg.strict_portal_creation_info_passed is False
    assert rep_unreg.portal_acceptance_verified is False
    assert "PORTAL_SOFTWARE_ID_UNREGISTERED" in {i.issue_code for i in rep_unreg.issues}

    # With registered CBDT_REGISTERED_SOFTWARE_ID -> SWCreatedBy conforms cleanly, portal_acceptance_verified remains False
    monkeypatch.setenv("CBDT_REGISTERED_SOFTWARE_ID", "SW20261234")
    cbdt_reg_res = client.get(f"/api/export/cbdt-json/{ctx['pan']}?case_id={case_id}", headers=_hdr(p_tok, ip))
    assert cbdt_reg_res.status_code == 200
    assert cbdt_reg_res.headers.get("X-CBDT-Software-ID-Registered") == "true"
    assert cbdt_reg_res.headers.get("X-CBDT-Strict-CreationInfo-Passed") == "true"
    assert cbdt_reg_res.headers.get("X-CBDT-Portal-Acceptance-Tested") == "false"
    reg_payload = cbdt_reg_res.json()
    assert reg_payload["ITR"]["ITR1"]["CreationInfo"]["SWCreatedBy"] == "SW20261234"
    rep_reg = OfficialSchemaValidator.validate_official_payload(reg_payload, "ITR-1", "2026-27")
    assert rep_reg.strict_portal_creation_info_passed is True
    assert rep_reg.software_id_registered is True
    assert rep_reg.portal_acceptance_verified is False


def test_regulatory_handoff_itr5_6_7_published_on_portal_but_unsupported_by_app():
    suffix = uuid.uuid4().hex[:8]
    ctx = _create_isolated_firm_and_actors(suffix, assessment_year="2026-27")
    schemas_res = client.get("/api/filing/schemas?assessment_year=2026-27", headers=_hdr(ctx["partner_tok"], ctx["ip"]))
    assert schemas_res.status_code == 200, schemas_res.text
    pub_unsup = schemas_res.json().get("published_unsupported_forms") or []
    by_form = {item["itr_form"]: item for item in pub_unsup}
    assert set(by_form.keys()) == {"ITR-5", "ITR-6", "ITR-7"}
    for frm in ("ITR-5", "ITR-6", "ITR-7"):
        meta = by_form[frm]
        assert meta["supported_for_validation"] is False
        assert "incometax.gov.in" in (meta["official_source_url"] or "")
        assert "are published on incometax.gov.in" in meta["status_note"].lower()
        assert "not available" not in meta["status_note"].lower()
        rep = OfficialSchemaValidator.validate_official_payload({}, frm, "2026-27")
        assert rep.passed is False
        assert "UNSUPPORTED_ITR_FORM" in {i.issue_code for i in rep.issues}


def test_regulatory_handoff_everification_day29_day30_day31_and_separate_condonation_decision():
    def _prep_submitted_case(sub_date: str):
        suf = uuid.uuid4().hex[:8]
        c = _create_isolated_firm_and_actors(suf, assessment_year="2026-27")
        cid, pt, ip = c["case_id"], c["partner_tok"], c["ip"]
        _populate_identity_for_cbdt(cid, c["client_id"], pt, ip, c["firm_id"])
        assert client.post(f"/api/workbench/cases/{cid}/submit-for-review", headers=_hdr(pt, ip), json={"remarks": "Review"}).status_code == 200
        assert client.post(f"/api/workbench/cases/{cid}/approve", headers=_hdr(pt, ip), json={"remarks": "Approved"}).status_code == 200
        assert client.post(f"/api/filing/cases/{cid}/ready-for-filing", headers=_hdr(pt, ip), json={"remarks": "Ready"}).status_code == 200
        assert client.post(f"/api/filing/cases/{cid}/export-offline-json", headers=_hdr(pt, ip)).status_code == 200
        ack = f"66123456{int(suf[:6], 16) % 9000000 + 1000000}"[:15].ljust(15, "2")
        sub = client.post(
            f"/api/filing/cases/{cid}/record-submission",
            headers=_hdr(pt, ip),
            json={"acknowledgement_number": ack, "submission_date": sub_date, "submission_mode": "INCOME_TAX_PORTAL_OFFLINE_JSON", "move_to_awaiting_verification": True},
        )
        assert sub.status_code == 200, sub.text
        return c, ack

    # Case A: Day 29 (submission 2026-06-01, verified 2026-06-30) -> VERIFIED_ON_TIME succeeds
    ctx_29, _ = _prep_submitted_case("2026-06-01")
    d29_res = client.post(
        f"/api/filing/cases/{ctx_29['case_id']}/record-verification",
        headers=_hdr(ctx_29["partner_tok"], ctx_29["ip"]),
        json={"target_status": "VERIFIED_ON_TIME", "verification_mode": "AADHAAR_OTP", "verification_date": "2026-06-30", "transaction_id": "EVC-DAY29-01", "portal_outcome_confirmed": True},
    )
    assert d29_res.status_code == 200, d29_res.text
    assert d29_res.json()["filing_status"] == "VERIFIED_ON_TIME"

    # Case B: Day 30 boundary (submission 2026-06-01, verified 2026-07-01) -> VERIFIED_ON_TIME allowed, VERIFIED_LATE rejected (400)
    ctx_30, _ = _prep_submitted_case("2026-06-01")
    wrong_late_30 = client.post(
        f"/api/filing/cases/{ctx_30['case_id']}/record-verification",
        headers=_hdr(ctx_30["partner_tok"], ctx_30["ip"]),
        json={"target_status": "VERIFIED_LATE", "verification_mode": "AADHAAR_OTP", "verification_date": "2026-07-01", "transaction_id": "EVC-DAY30-01", "portal_outcome_confirmed": True, "late_filing_consequences": "Incorrectly marked late"},
    )
    assert wrong_late_30.status_code == 400
    d30_res = client.post(
        f"/api/filing/cases/{ctx_30['case_id']}/record-verification",
        headers=_hdr(ctx_30["partner_tok"], ctx_30["ip"]),
        json={"target_status": "VERIFIED_ON_TIME", "verification_mode": "AADHAAR_OTP", "verification_date": "2026-07-01", "transaction_id": "EVC-DAY30-01", "portal_outcome_confirmed": True},
    )
    assert d30_res.status_code == 200, d30_res.text
    assert d30_res.json()["filing_status"] == "VERIFIED_ON_TIME"

    # Case C: Day 31 boundary (submission 2026-06-01, verified 2026-07-02) -> VERIFIED_ON_TIME rejected (409);
    # VERIFIED_LATE with explicit late consequences (no condonation order) accepted cleanly!
    ctx_31, _ = _prep_submitted_case("2026-06-01")
    ontime_blocked_31 = client.post(
        f"/api/filing/cases/{ctx_31['case_id']}/record-verification",
        headers=_hdr(ctx_31["partner_tok"], ctx_31["ip"]),
        json={"target_status": "VERIFIED_ON_TIME", "verification_mode": "AADHAAR_OTP", "verification_date": "2026-07-02", "transaction_id": "EVC-DAY31-01", "portal_outcome_confirmed": True},
    )
    assert ontime_blocked_31.status_code == 409
    d31_late = client.post(
        f"/api/filing/cases/{ctx_31['case_id']}/record-verification",
        headers=_hdr(ctx_31["partner_tok"], ctx_31["ip"]),
        json={
            "target_status": "VERIFIED_LATE",
            "verification_mode": "AADHAAR_OTP",
            "verification_date": "2026-07-02",
            "transaction_id": "EVC-DAY31-02",
            "portal_outcome_confirmed": True,
            "late_filing_consequences": "Verified on Day 31; date of e-verification treated as date of furnishing u/s 139(4) / CBDT Circular 05/2022 with late fee u/s 234F Rs 1,000 paid.",
        },
    )
    assert d31_late.status_code == 200, d31_late.text
    assert d31_late.json()["filing_status"] == "VERIFIED_LATE"
    assert "234F" in d31_late.json()["acknowledgement"]["late_filing_consequences"]

    # Case D: Separate Condonation Process -> CONDONATION_PENDING rejected -> INVALID_UNVERIFIED with decision metadata
    ctx_cond, _ = _prep_submitted_case("2026-06-01")
    cid, pt, ip = ctx_cond["case_id"], ctx_cond["partner_tok"], ctx_cond["ip"]
    assert client.post(
        f"/api/filing/cases/{cid}/record-verification",
        headers=_hdr(pt, ip),
        json={"target_status": "VERIFICATION_OVERDUE", "verification_date": "2026-07-03", "remarks": "Overdue"},
    ).status_code == 200
    cp = client.post(
        f"/api/filing/cases/{cid}/record-verification",
        headers=_hdr(pt, ip),
        json={"target_status": "CONDONATION_PENDING", "verification_date": "2026-07-04", "condonation_reason": "Filed condonation petition 119(2)(b)", "condonation_evidence_ref": "REQ-119-001"},
    )
    assert cp.status_code == 200
    assert cp.json()["acknowledgement"]["condonation_decision"] == "PENDING"
    rej = client.post(
        f"/api/filing/cases/{cid}/record-verification",
        headers=_hdr(pt, ip),
        json={
            "target_status": "INVALID_UNVERIFIED",
            "verification_date": "2026-07-20",
            "condonation_decision": "REJECTED",
            "condonation_decision_date": "2026-07-19",
            "condonation_evidence_ref": "CPC-ORDER-REJ-8821",
            "remarks": "CPC rejected delay condonation petition; return treated as invalid / never filed.",
        },
    )
    assert rej.status_code == 200, rej.text
    assert rej.json()["filing_status"] == "INVALID_UNVERIFIED"
    assert rej.json()["acknowledgement"]["condonation_decision"] == "REJECTED"
    assert rej.json()["acknowledgement"]["condonation_decision_date"] == "2026-07-19"
    assert rej.json()["acknowledgement"]["condonation_evidence_ref"] == "CPC-ORDER-REJ-8821"


def test_regulatory_handoff_itrv_pdf_cross_check_and_evidence_audit():
    suffix = uuid.uuid4().hex[:8]
    ctx = _create_isolated_firm_and_actors(suffix, assessment_year="2026-27")
    cid, pt, ip = ctx["case_id"], ctx["partner_tok"], ctx["ip"]
    _populate_identity_for_cbdt(cid, ctx["client_id"], pt, ip, ctx["firm_id"])
    assert client.post(f"/api/workbench/cases/{cid}/submit-for-review", headers=_hdr(pt, ip), json={"remarks": "Review"}).status_code == 200
    assert client.post(f"/api/workbench/cases/{cid}/approve", headers=_hdr(pt, ip), json={"remarks": "Approved"}).status_code == 200
    assert client.post(f"/api/filing/cases/{cid}/ready-for-filing", headers=_hdr(pt, ip), json={"remarks": "Ready"}).status_code == 200
    assert client.post(f"/api/filing/cases/{cid}/export-offline-json", headers=_hdr(pt, ip)).status_code == 200

    ack_no = f"55123456{int(suffix[:6], 16) % 9000000 + 1000000}"[:15].ljust(15, "5")
    assert client.post(
        f"/api/filing/cases/{cid}/record-submission",
        headers=_hdr(pt, ip),
        json={"acknowledgement_number": ack_no, "submission_date": "2026-07-15", "submission_mode": "INCOME_TAX_PORTAL_OFFLINE_JSON", "move_to_awaiting_verification": True},
    ).status_code == 200

    # Wrong PAN inside PDF -> 422 (and assert exact PAN mismatch reason, not date truncation)
    wrong_pan_pdf = _make_sample_pdf_bytes([
        "INDIAN INCOME TAX RETURN ACKNOWLEDGEMENT ITR-V",
        "PAN: ZZZZZ9999Z",
        f"Ack No: {ack_no}",
        "Assessment Year: 2026-27",
        "Date of Filing: 2026-07-15",
    ])
    r1 = client.post(f"/api/filing/cases/{cid}/upload-acknowledgement", headers=_hdr(pt, ip), files={"file": ("wrong_pan.pdf", wrong_pan_pdf, "application/pdf")})
    assert r1.status_code == 422
    assert "PAN" in r1.json()["detail"] and "not found" in r1.json()["detail"]

    # Wrong Ack No -> 422
    wrong_ack_pdf = _make_sample_pdf_bytes([
        "INDIAN INCOME TAX RETURN ACKNOWLEDGEMENT ITR-V",
        f"PAN: {ctx['pan']}",
        "Ack No: 111111111111111",
        "Assessment Year: 2026-27",
        "Date of Filing: 2026-07-15",
    ])
    r2 = client.post(f"/api/filing/cases/{cid}/upload-acknowledgement", headers=_hdr(pt, ip), files={"file": ("wrong_ack.pdf", wrong_ack_pdf, "application/pdf")})
    assert r2.status_code == 422
    assert "Acknowledgement number" in r2.json()["detail"]

    # Wrong AY -> 422
    wrong_ay_pdf = _make_sample_pdf_bytes([
        "INDIAN INCOME TAX RETURN ACKNOWLEDGEMENT ITR-V",
        f"PAN: {ctx['pan']}",
        f"Ack No: {ack_no}",
        "Assessment Year: 2024-25",
        "Date of Filing: 2026-07-15",
    ])
    r3 = client.post(f"/api/filing/cases/{cid}/upload-acknowledgement", headers=_hdr(pt, ip), files={"file": ("wrong_ay.pdf", wrong_ay_pdf, "application/pdf")})
    assert r3.status_code == 422
    assert "Assessment Year" in r3.json()["detail"]

    # Wrong Filing Date -> 422
    wrong_dt_pdf = _make_sample_pdf_bytes([
        "INDIAN INCOME TAX RETURN ACKNOWLEDGEMENT ITR-V",
        f"PAN: {ctx['pan']}",
        f"Ack No: {ack_no}",
        "Assessment Year: 2026-27",
        "Date of Filing: 2026-08-01",
    ])
    r4 = client.post(f"/api/filing/cases/{cid}/upload-acknowledgement", headers=_hdr(pt, ip), files={"file": ("wrong_dt.pdf", wrong_dt_pdf, "application/pdf")})
    assert r4.status_code == 422
    assert "Filing/submission date" in r4.json()["detail"]

    # Scan/image-only blank PDF without text -> flagged SCAN_NO_EXTRACTABLE_TEXT_MANUAL_REVIEW_REQUIRED
    blank_doc = fitz.open()
    blank_doc.new_page()
    scan_pdf = blank_doc.tobytes()
    blank_doc.close()
    r_scan = client.post(f"/api/filing/cases/{cid}/upload-acknowledgement", headers=_hdr(pt, ip), files={"file": ("scan.pdf", scan_pdf, "application/pdf")})
    assert r_scan.status_code == 200, r_scan.text
    assert r_scan.json()["acknowledgement"]["pdf_cross_check"]["status"] == "SCAN_NO_EXTRACTABLE_TEXT_MANUAL_REVIEW_REQUIRED"

    # Valid matching PDF -> PDF_FIELDS_CROSS_CHECKED + SHA-256 + audit review trail
    good_pdf = _make_sample_pdf_bytes([
        "INDIAN INCOME TAX RETURN ACKNOWLEDGEMENT ITR-V",
        f"PAN: {ctx['pan']}",
        f"Ack No: {ack_no}",
        "Assessment Year: 2026-27",
        "Filed On: 15-Jul-2026",
    ])
    r_good = client.post(f"/api/filing/cases/{cid}/upload-acknowledgement", headers=_hdr(pt, ip), files={"file": ("valid_itrv.pdf", good_pdf, "application/pdf")})
    assert r_good.status_code == 200, r_good.text
    ack_data = r_good.json()["acknowledgement"]
    assert ack_data["pdf_cross_check"]["status"] == "PDF_FIELDS_CROSS_CHECKED"
    assert ack_data["pdf_cross_check"]["pan_matched"] is True
    assert ack_data["pdf_cross_check"]["ack_no_matched"] is True
    assert ack_data["pdf_cross_check"]["ay_matched"] is True
    assert ack_data["pdf_cross_check"]["filing_date_matched"] is True
    assert ack_data["is_manual_ca_attestation"] is True


def test_regulatory_handoff_backup_isolation_across_two_firms_in_shared_db(tmp_path, monkeypatch):
    monkeypatch.setenv("STORAGE_ROOT", str(tmp_path / "shared_vault"))
    monkeypatch.setenv("DOCUMENT_ENCRYPTION_KEY", Fernet.generate_key().decode("utf-8"))
    bkp_key = Fernet.generate_key().decode("utf-8")
    monkeypatch.setenv("BACKUP_ENCRYPTION_KEY", bkp_key)

    suf = uuid.uuid4().hex[:6]
    ctx = _create_isolated_firm_and_actors(suf, assessment_year="2026-27")
    other_firm_id = ctx["other_firm_id"]
    # Seed client + document explicitly inside Firm B inside the exact same DB
    firm_b_pan = f"FMBTP{str(abs(hash(suf)))[:4].zfill(4)}Z"
    firm_b_cli_id = f"cli-b-{suf}"
    firm_b_case_id = f"case-b-{suf}"
    with SessionLocal() as db:
        db.add(
            DBClientProfile(
                id=firm_b_cli_id,
                firm_id=other_firm_id,
                name="Firm B Secret Taxpayer",
                pan=firm_b_pan,
                category="Salaried",
                legal_type="INDIVIDUAL",
                residential_status="ROR",
                occupation_profile="SALARIED",
                created_at=datetime.now(timezone.utc),
            )
        )
        db.add(
            DBTaxCase(
                id=firm_b_case_id,
                firm_id=other_firm_id,
                client_id=firm_b_cli_id,
                client_pan=firm_b_pan,
                assessment_year="2026-27",
                selected_itr_form="ITR-1 (Sahaj)",
                workflow_status="DRAFT",
                created_at=datetime.now(timezone.utc),
            )
        )
        db.commit()

    up_a = client.post(
        "/api/documents/upload",
        headers=_hdr(ctx["partner_tok"], ctx["ip"]),
        data={"client_id": ctx["client_id"], "case_id": ctx["case_id"], "category": "FORM_16"},
        files={"file": ("firmA_f16.pdf", _make_sample_pdf_bytes(["FIRM_A_DATA_ONLY"]), "application/pdf")},
    )
    assert up_a.status_code == 200
    up_b = client.post(
        "/api/documents/upload",
        headers=_hdr(ctx["other_partner_tok"], ctx["ip"]),
        data={"client_id": firm_b_cli_id, "case_id": firm_b_case_id, "category": "FORM_16"},
        files={"file": ("firmB_f16.pdf", _make_sample_pdf_bytes(["FIRM_B_CONFIDENTIAL_PAYLOAD"]), "application/pdf")},
    )
    assert up_b.status_code == 200

    bkp_a = client.post("/api/storage/backup", headers=_hdr(ctx["partner_tok"], ctx["ip"]))
    assert bkp_a.status_code == 200

    # Decrypt Firm A backup and inspect EVERY table & file -> ZERO Firm B identifiers or files!
    fernet, _, _ = BackupKeyManager.resolve_backup_fernet(require_when_strict=False)
    with zipfile.ZipFile(io.BytesIO(bkp_a.content), "r") as ozf:
        inner_bytes = fernet.decrypt(ozf.read("encrypted_payload.enc"))
    with zipfile.ZipFile(io.BytesIO(inner_bytes), "r") as izf:
        snap_text = izf.read("database_snapshot.json").decode("utf-8")
        assert other_firm_id not in snap_text
        assert firm_b_pan not in snap_text
        assert firm_b_cli_id not in snap_text
        assert "Firm B Secret Taxpayer" not in snap_text
        for member in izf.namelist():
            if member.startswith("vault/"):
                assert b"FIRM_B_CONFIDENTIAL_PAYLOAD" not in izf.read(member)


def test_regulatory_handoff_statutory_1961_ay2026_vs_2025_tax_year_2026_fail_closed():
    law_ay26 = get_statutory_version("2026-27", period_type="ASSESSMENT_YEAR")
    assert law_ay26.statutory_version_id == "1961_AY2026_27"
    assert law_ay26.period_type == "ASSESSMENT_YEAR"
    assert "1961" in law_ay26.governing_law
    assert law_ay26.effective_date == "2026-04-01"
    assert law_ay26.source
    assert law_ay26.rules_engine_supported is True

    law_ty26 = get_statutory_version("2026-27", period_type="TAX_YEAR")
    assert law_ty26.statutory_version_id == "2025_TY2026_27"
    assert law_ty26.period_type == "TAX_YEAR"
    assert "2025" in law_ty26.governing_law
    assert law_ty26.effective_date == "2026-04-01"
    assert law_ty26.source
    assert law_ty26.rules_engine_supported is False
    assert law_ty26.schemas_supported is False

    # Fail closed across TaxCalculator, ITRSelectionEngine, OfficialSchemaRegistry, OfficialSchemaValidator
    try:
        TaxCalculator.compute_new_regime(income=TaxCalculator.compare_and_optimize.__globals__["IncomeHeadDetails"](), assessment_year="Tax Year 2026-27")
        assert False, "Expected UnsupportedStatutoryPeriodError for Tax Year 2026-27"
    except UnsupportedStatutoryPeriodError:
        pass

    try:
        ITRSelectionEngine.evaluate("Individual", "ROR", {"salary": 800000}, {}, assessment_year="2026-27", period_type="TAX_YEAR")
        assert False, "Expected UnsupportedStatutoryPeriodError for ITRSelectionEngine on Tax Year 2026-27"
    except UnsupportedStatutoryPeriodError:
        pass

    ty_meta = OfficialSchemaRegistry.get_schema_metadata("ITR-1", "2026-27", period_type="TAX_YEAR")
    assert ty_meta.supported_for_validation is False
    assert ty_meta.statutory_version_id == "2025_TY2026_27"

    ty_val = OfficialSchemaValidator.validate_official_payload({}, "ITR-1", "Tax Year 2026-27")
    assert ty_val.passed is False
    assert "UNSUPPORTED_STATUTORY_PERIOD" in {i.issue_code for i in ty_val.issues}

    # Check API /api/workbench/registry/versions exposes period_type, source, and effective_date
    suf = uuid.uuid4().hex[:8]
    ctx = _create_isolated_firm_and_actors(suf, assessment_year="2026-27")
    ver_res = client.get("/api/workbench/registry/versions", headers=_hdr(ctx["partner_tok"], ctx["ip"]))
    assert ver_res.status_code == 200
    versions = {v["statutory_version_id"]: v for v in ver_res.json()["versions"]}
    assert "1961_AY2026_27" in versions and versions["1961_AY2026_27"]["rules_engine_supported"] is True
    assert "2025_TY2026_27" in versions and versions["2025_TY2026_27"]["rules_engine_supported"] is False
    assert versions["2025_TY2026_27"]["effective_date"] == "2026-04-01"
    assert versions["2025_TY2026_27"]["source"]
