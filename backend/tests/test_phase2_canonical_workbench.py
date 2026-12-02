"""
Phase 2 Backend Test Suite:
- Canonical Tax Data Model creation, immutable original preservation, and field audit history
- Version-Controlled Multi-AY Statutory Rules (AY 2024-25, 2025-26, 2026-27) & ITR Schedule Mapping Registry
- Different ITR Forms (ITR-1, ITR-2, ITR-3, ITR-4) schedule compilation & validation
- CA Workbench corrections, mandatory audit reason & automatic schedule/tax recalculation
- Client Clarification & Portal Separation (CLIENT blocked from Workbench & ca_internal_notes stripped)
- Cross-tenant (Firm A vs Firm B) and CA_STAFF assignment isolation on Workbench
- Single Canonical Snapshot Export Integrity across Workbench, Filing Package JSON, CBDT JSON & Excel Workpaper
"""

import io
import uuid
import fitz
import openpyxl
from fastapi.testclient import TestClient

from app.main import app
from app.registry.statutory_versions import get_statutory_version
from app.registry.itr_schedule_registry import ITRScheduleRegistry
from app.engine.tax_calculator import TaxCalculator
from app.models.tax_models import IncomeHeadDetails, DeductionsDetail

client = TestClient(app)


def _hdr(token: str, ip: str = "10.22.0.5") -> dict:
    return {"Authorization": f"Bearer {token}", "X-Forwarded-For": ip}


def _build_f16_pdf(pan: str, gross_salary: float, tds: float) -> bytes:
    doc = fitz.open()
    page = doc.new_page()
    lines = [
        "FORM NO. 16 - PART A & B",
        "Name of Employer: Acme Systems India Pvt Ltd",
        "TAN of Deductor: BLRA99881C",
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


def test_multi_ay_statutory_versions_and_registry_schedules():
    """Never hardcodes AY 2025-26: AY 2024-25, 2025-26, and 2026-27 apply authentic Finance Act rules."""
    v24 = get_statutory_version("2024-25")
    v25 = get_statutory_version("2025-26")
    v26 = get_statutory_version("2026-27")
    assert v24.new_regime_standard_deduction == 50000.0
    assert v25.new_regime_standard_deduction == 75000.0
    assert v26.rebate_87a_new_threshold == 1200000.0

    sal_10l = IncomeHeadDetails(income_salaries=1000000.0, gross_total_income=1000000.0)
    res24 = TaxCalculator.compute_new_regime(sal_10l, assessment_year="2024-25")
    res25 = TaxCalculator.compute_new_regime(sal_10l, assessment_year="2025-26")
    res26 = TaxCalculator.compute_new_regime(sal_10l, assessment_year="2026-27")
    assert res24.total_deductions == 50000.0
    assert res25.total_deductions == 75000.0
    assert res26.total_tax_liability == 0.0  # Full 87A rebate up to 12L in AY 2026-27

    # Schedule Registry outputs distinct form schedules & honest schema verification flag
    spec1 = ITRScheduleRegistry.get_schema_spec("ITR-1", "2024-25")
    assert spec1.official_schema_version == "CBDT-ITR1-AY2024-25-STRUCT-V1"
    assert spec1.official_xsd_verified is False

    s1_ids = [s.schedule_id for s in ITRScheduleRegistry.get_schedules_for_form("ITR-1", "2025-26")]
    s2_ids = [s.schedule_id for s in ITRScheduleRegistry.get_schedules_for_form("ITR-2", "2025-26")]
    s4_ids = [s.schedule_id for s in ITRScheduleRegistry.get_schedules_for_form("ITR-4", "2025-26")]
    assert "Schedule_S" in s1_ids and "Schedule_CG" not in s1_ids
    assert "Schedule_CG" in s2_ids and "Schedule_FA_Disclosures" in s2_ids
    assert "Schedule_BP" in s4_ids and "Schedule_CG" not in s4_ids


def test_canonical_workbench_correction_recalc_and_export_consistency():
    """
    Full end-to-end verification of:
    - Canonical creation & document auto-population with page citations
    - CA correction preserving immutable original + appending field audit history
    - Deterministic tax/schedule recalculation after approved change
    - Single Canonical Snapshot consistency across Workbench, Filing Package JSON, CBDT JSON & Excel Workpaper
    """
    suffix = uuid.uuid4().hex[:6]
    reg = client.post(
        "/api/auth/register-firm",
        headers={"X-Forwarded-For": f"10.50.1.{int(suffix[:2], 16) % 200 + 10}"},
        json={
            "firm_name": f"Workbench LLP {suffix}",
            "partner_name": "CA Workbench Partner",
            "email": f"wb.partner.{suffix}@firm.in",
            "password": "StrongPassword!123",
        },
    ).json()
    p_tok = reg["access_token"]

    pan = f"AAAPW{int(suffix[:4], 16) % 9000 + 1000}E"
    cli = client.post(
        "/api/clients",
        headers=_hdr(p_tok),
        json={
            "id": f"cli-wb-{suffix}",
            "pan": pan,
            "name": "Karthik Nair",
            "legal_type": "INDIVIDUAL",
            "occupation_profile": "SALARIED",
            "email": f"karthik.{suffix}@example.com",
            "mobile": "+91 98111 22334",
            "bank_details": {
                "bank_name": "ICICI Bank",
                "ifsc_code": "ICIC0000042",
                "account_number": "004201928374",
            },
        },
    ).json()
    cli_id = cli["id"]

    # Create explicit AY 2025-26 case
    tc = client.post(
        "/api/firm/cases",
        headers=_hdr(p_tok),
        json={"client_id": cli_id, "assessment_year": "2025-26", "statutory_version_id": "1961_AY2025_26"},
    ).json()
    case_id = tc["id"]

    # Upload Form 16 (Salary 12,00,000, TDS 90,000)
    up = client.post(
        "/api/documents/upload",
        headers=_hdr(p_tok),
        data={"client_id": cli_id, "client_pan": pan, "case_id": case_id, "category": "FORM_16"},
        files={"file": ("Form16_Karthik.pdf", io.BytesIO(_build_f16_pdf(pan, 1200000.0, 90000.0)), "application/pdf")},
    )
    assert up.status_code == 200, up.text

    # Open CA Workbench -> Auto-populated Salary = 12,00,000 with source document citation
    wb1 = client.get(f"/api/workbench/cases/{case_id}", headers=_hdr(p_tok))
    assert wb1.status_code == 200, wb1.text
    wb1_data = wb1.json()
    assert wb1_data["official_xsd_verified"] is False
    assert any(s["schedule_id"] == "Schedule_S" for s in wb1_data["schedules"])

    sched_s = next(s for s in wb1_data["schedules"] if s["schedule_id"] == "Schedule_S")
    sal_field = next(f for f in sched_s["fields"] if f["field_path"] == "salary.salary_17_1")
    assert sal_field["effective_value"] == 1200000.0
    assert sal_field["source_document_name"] == "Form16_Karthik.pdf"
    assert sal_field["source_page_number"] == 1
    initial_tax = wb1_data["computation_summary"]["new_regime"]["total_tax_liability"]

    # Missing reason MUST fail (400)
    bad_corr = client.patch(
        f"/api/workbench/cases/{case_id}/fields",
        headers=_hdr(p_tok),
        json={"field_path": "salary.salary_17_1", "action": "CORRECT", "value": 1500000.0, "reason": ""},
    )
    assert bad_corr.status_code == 400

    # Valid CA correction: 12,00,000 -> 15,00,000 with mandatory reason
    corr = client.patch(
        f"/api/workbench/cases/{case_id}/fields",
        headers=_hdr(p_tok),
        json={
            "field_path": "salary.salary_17_1",
            "action": "CORRECT",
            "value": 1500000.0,
            "reason": "Included verified joining bonus from March supplementary Form 16.",
        },
    )
    assert corr.status_code == 200, corr.text
    wb2_data = corr.json()
    assert wb2_data["snapshot_version"] > wb1_data["snapshot_version"]

    sched_s2 = next(s for s in wb2_data["schedules"] if s["schedule_id"] == "Schedule_S")
    sal_field2 = next(f for f in sched_s2["fields"] if f["field_path"] == "salary.salary_17_1")
    assert sal_field2["original_value"] == 1200000.0  # Immutable original preserved!
    assert sal_field2["corrected_value"] == 1500000.0
    assert sal_field2["effective_value"] == 1500000.0
    assert sal_field2["field_status"] == "CA_CORRECTED"
    assert "March supplementary" in sal_field2["correction_reason"]

    # Recalculation increased tax liability automatically
    updated_gti = wb2_data["computation_summary"]["new_regime"]["gross_total_income"]
    updated_tax = wb2_data["computation_summary"]["new_regime"]["total_tax_liability"]
    assert updated_gti == 1500000.0
    assert updated_tax > initial_tax
    assert len(wb2_data["recent_field_audits"]) >= 1

    # EXPORT INTEGRITY CHECK: Filing Package JSON, CBDT JSON, and 7-Sheet Excel Workpaper MUST match canonical snapshot!
    pkg = client.get(f"/api/filing/client/{cli_id}/package?case_id={case_id}", headers=_hdr(p_tok)).json()
    assert pkg["itr_json_payload"]["_metadata"]["canonical_snapshot_version"] == wb2_data["snapshot_version"]
    assert pkg["itr_json_payload"]["_metadata"]["canonical_snapshot_hash"] == wb2_data["snapshot_hash"]
    assert pkg["schedules"]["Schedule_S"]["GrossSalary"] == 1500000.0
    assert pkg["schedules"]["PartB_TTI"]["TotalTaxLiability"] == round(updated_tax)

    cbdt_res = client.get(f"/api/export/cbdt-json/{pan}?case_id={case_id}", headers=_hdr(p_tok))
    cbdt = cbdt_res.json()
    itr1_node = cbdt["ITR"]["ITR1"]
    assert int(cbdt_res.headers["X-Canonical-Snapshot-Version"]) == wb2_data["snapshot_version"]
    assert cbdt_res.headers["X-Canonical-Snapshot-Hash"] == wb2_data["snapshot_hash"]
    assert cbdt_res.headers["X-CBDT-Schema-Version"].startswith("ITR-1_")
    assert cbdt_res.headers["X-CBDT-Official-Schema-Verified"] == "false"  # Incomplete taxpayer DOB/address in fixture
    assert itr1_node["ITR1_IncomeDeductions"]["GrossSalary"] == 1500000
    assert itr1_node["ITR1_TaxComputation"]["GrossTaxLiability"] == round(updated_tax)

    # Legacy preview format remains explicitly opt-in via official=false
    cbdt_leg = client.get(f"/api/export/cbdt-json/{pan}?case_id={case_id}&official=false", headers=_hdr(p_tok))
    assert cbdt_leg.headers.get("X-CBDT-Format") == "LEGACY_PROTOTYPE_PREVIEW_NOT_FOR_PORTAL"
    assert cbdt_leg.json()["ITR"]["ITR1"]["CreationInfo"]["CanonicalSnapshotVersion"] == wb2_data["snapshot_version"]

    xl_res = client.get(f"/api/export/workpaper/{pan}?case_id={case_id}", headers=_hdr(p_tok))
    assert xl_res.status_code == 200
    wb_xl = openpyxl.load_workbook(io.BytesIO(xl_res.content))
    ws_tc = wb_xl["Tax_Computation"]
    # Row 4 Column 3 is New Regime Gross Total Income; Row 13 Column 3 is Total Tax Liability
    assert ws_tc.cell(row=4, column=3).value == 1500000.0
    assert ws_tc.cell(row=13, column=3).value == float(updated_tax)
    wb_xl.close()


def test_clarifications_portal_separation_and_cross_tenant_workbench_isolation():
    """
    Verifies:
    - CA creates clarification task with ca_internal_notes
    - Client sees question & submits answer + income confirmation on /api/portal/*, NEVER seeing ca_internal_notes
    - CLIENT gets 403 on /api/workbench/* and cannot modify CA-locked computation fields
    - Cross-firm Partner gets 403 on Firm A's Workbench
    - CA_STAFF without case assignment gets 403 on Workbench; once assigned gets 200
    """
    suffix = uuid.uuid4().hex[:6]
    reg_a = client.post(
        "/api/auth/register-firm",
        headers={"X-Forwarded-For": f"10.60.1.{int(suffix[:2], 16) % 200 + 10}"},
        json={
            "firm_name": f"ClarifyA {suffix}",
            "partner_name": "Partner A",
            "email": f"clra.{suffix}@firm.in",
            "password": "StrongPassword!123",
        },
    ).json()
    reg_b = client.post(
        "/api/auth/register-firm",
        headers={"X-Forwarded-For": f"10.60.2.{int(suffix[:2], 16) % 200 + 10}"},
        json={
            "firm_name": f"ClarifyB {suffix}",
            "partner_name": "Partner B",
            "email": f"clrb.{suffix}@firm.in",
            "password": "StrongPassword!123",
        },
    ).json()

    tok_a = reg_a["access_token"]
    tok_b = reg_b["access_token"]

    # Create CA_STAFF in Firm A (initially unassigned)
    staff_email = f"staff.wb.{suffix}@firm.in"
    staff_created = client.post(
        "/api/firm/users",
        headers=_hdr(tok_a),
        json={"full_name": "Associate WB", "email": staff_email, "password": "StaffPassword!123", "role": "CA_STAFF"},
    ).json()
    staff_tok = client.post(
        "/api/auth/login",
        headers={"X-Forwarded-For": "10.60.3.10"},
        json={"email": staff_email, "password": "StaffPassword!123"},
    ).json()["access_token"]

    pan = f"AAAPC{int(suffix[:4], 16) % 9000 + 1000}B"
    cli_a = client.post(
        "/api/clients",
        headers=_hdr(tok_a),
        json={"id": f"cli-clra-{suffix}", "pan": pan, "name": "Priya Menon", "email": f"priya.{suffix}@gmail.com"},
    ).json()
    inv = client.post(f"/api/firm/clients/{cli_a['id']}/invite", headers=_hdr(tok_a), json={}).json()
    case_id = inv["case_id"]
    cli_tok = client.post(
        "/api/auth/invitations/accept",
        headers={"X-Forwarded-For": "10.60.4.10"},
        json={"token": inv["invite_token"], "password": "PriyaSecret!2026"},
    ).json()["access_token"]

    # Cross-tenant Firm B blocked (403); unassigned CA_STAFF blocked (403); CLIENT blocked (403)
    assert client.get(f"/api/workbench/cases/{case_id}", headers=_hdr(tok_b)).status_code == 403
    assert client.get(f"/api/workbench/cases/{case_id}", headers=_hdr(staff_tok)).status_code == 403
    assert client.get(f"/api/workbench/cases/{case_id}", headers=_hdr(cli_tok)).status_code == 403

    # Assign staff to case -> now staff can access Workbench (200)
    assert (
        client.post(
            f"/api/firm/cases/{case_id}/assign",
            headers=_hdr(tok_a),
            json={"staff_user_id": staff_created["id"]},
        ).status_code
        == 200
    )
    assert client.get(f"/api/workbench/cases/{case_id}", headers=_hdr(staff_tok)).status_code == 200

    # CA creates a clarification task WITH confidential internal note
    clar_res = client.post(
        f"/api/workbench/cases/{case_id}/clarifications",
        headers=_hdr(tok_a),
        json={
            "field_path": "other_sources.savings_interest",
            "question_title": "Confirm Savings Bank Interest Across Accounts",
            "question_prompt": "Please share exact total savings interest earned for FY 2024-25.",
            "ca_internal_notes": "PRIVATE CA NOTE: Check SFT-005 mismatch risk under Sec 143(1).",
        },
    )
    assert clar_res.status_code == 200, clar_res.text
    clar_id = clar_res.json()["id"]

    # Client sees clarification question WITHOUT ca_internal_notes
    portal_case = client.get(f"/api/portal/cases/{case_id}", headers=_hdr(cli_tok))
    assert portal_case.status_code == 200, portal_case.text
    p_body = portal_case.json()
    assert len(p_body["clarifications"]) == 1
    assert "ca_internal_notes" not in p_body["clarifications"][0]
    assert "PRIVATE CA NOTE" not in portal_case.text

    # Client responds to clarification
    ans = client.put(
        f"/api/portal/cases/{case_id}/clarifications/{clar_id}",
        headers=_hdr(cli_tok),
        json={"response_text": "Verified HDFC & ICICI savings interest is Rs 24,500.", "submitted_value": 24500.0},
    )
    assert ans.status_code == 200
    assert ans.json()["status"] == "CLIENT_ANSWERED"

    # Client cannot modify CA-locked tax computation fields via income-confirm -> 403
    bad_inc = client.put(
        f"/api/portal/cases/{case_id}/income-confirm",
        headers=_hdr(cli_tok),
        json={"updates": {"tax_computation.chosen_tax_liability": 0.0}},
    )
    assert bad_inc.status_code == 403

    # CA accepts client's clarification -> applied to canonical snapshot & recalculated
    acc = client.post(
        f"/api/workbench/cases/{case_id}/clarifications/{clar_id}/accept",
        headers=_hdr(tok_a),
        json={},
    )
    assert acc.status_code == 200, acc.text
    wb_after = acc.json()
    os_sched = next(s for s in wb_after["schedules"] if s["schedule_id"] == "Schedule_OS")
    sav_field = next(f for f in os_sched["fields"] if f["field_path"] == "other_sources.savings_interest")
    assert sav_field["effective_value"] == 24500.0
    assert sav_field["field_status"] == "CLIENT_CONFIRMED"
    assert wb_after["computation_summary"]["income_summary"]["total_other_sources"] == 24500.0
