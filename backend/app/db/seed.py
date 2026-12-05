"""
Database Seeding for CA Bharat AI
Idempotently seeds Firm, Users (CA Partner, CA Staff, Clients), Statutory Personas (Sec 2(31)),
Tax Cases, Case Assignments, Documents, Reconciliations, Tax Computations & DPDP Consents.
"""

import json
import os
from datetime import datetime, timezone
import bcrypt
from sqlalchemy.orm import Session
from .models import (
    DBFirm,
    DBUser,
    DBClientProfile,
    DBTaxCase,
    DBCaseAssignment,
    DBUploadedDocument,
    DBReconciliationItem,
    DBTaxComputation,
    DBDPDPConsent,
    DBAuditLog,
)


def _hash_seed_pw(raw: str) -> str:
    return bcrypt.hashpw(raw.encode("utf-8"), bcrypt.gensalt(rounds=12)).decode("utf-8")


def _ensure_default_firm_users_and_cases(db: Session) -> None:
    """Idempotently ensures default firm, demo users, and case assignments exist even on migrated DBs."""
    default_firm = db.query(DBFirm).filter(DBFirm.id == "firm-sharma-01").first()
    if not default_firm:
        default_firm = DBFirm(
            id="firm-sharma-01",
            name="Sharma & Co. Chartered Accountants (Demo)",
            icai_frn="DEMO012984N",
            pan="AADFS1234K",
            head_office_address="Suite 408, Demo Financial Centre, Nariman Point, Mumbai - 400001",
            is_active=True,
        )
        db.add(default_firm)
        db.flush()

    partner_secret = os.getenv("LEADERSHIP_DEMO_PARTNER_SECRET") or os.getenv("DEV_CA_PARTNER_SECRET", "DemoPartner!2026")
    staff_secret = os.getenv("LEADERSHIP_DEMO_STAFF_SECRET") or os.getenv("DEV_CA_STAFF_SECRET", "DemoStaff!2026")
    arun_secret = os.getenv("LEADERSHIP_DEMO_ARUN_SECRET") or os.getenv("DEV_CLIENT_ARUN_SECRET", "DemoArun!2026")
    radhika_secret = os.getenv("LEADERSHIP_DEMO_RADHIKA_SECRET") or os.getenv("DEV_CLIENT_RADHIKA_SECRET", "DemoRadhika!2026")

    seed_users = [
        {
            "id": "staff-partner-01",
            "firm_id": "firm-sharma-01",
            "email": "ca.partner@cabharat.demo",
            "full_name": "CA Rajesh Sharma (Partner)",
            "password": partner_secret,
            "role": "CA_PARTNER",
            "icai_membership_no": "FCA #DEMO049281",
            "phone": "+91 90000 00010",
            "linked_client_id": None,
        },
        {
            "id": "staff-assoc-01",
            "firm_id": "firm-sharma-01",
            "email": "ca.staff@cabharat.demo",
            "full_name": "Ananya Joshi (Senior Associate)",
            "password": staff_secret,
            "role": "CA_STAFF",
            "icai_membership_no": "ACA #DEMO089124",
            "phone": "+91 90000 00020",
            "linked_client_id": None,
        },
        {
            "id": "usr-client-arun-01",
            "firm_id": "firm-sharma-01",
            "email": "arun.verma@demo.in",
            "full_name": "Arun Kumar Verma",
            "password": arun_secret,
            "role": "CLIENT",
            "icai_membership_no": None,
            "phone": "+91 98200 12345",
            "linked_client_id": "client-arun-01",
        },
        {
            "id": "usr-client-radhika-02",
            "firm_id": "firm-sharma-01",
            "email": "dr.radhika@senclinic.in",
            "full_name": "Dr. Radhika Sen",
            "password": radhika_secret,
            "role": "CLIENT",
            "icai_membership_no": None,
            "phone": "+91 98450 67890",
            "linked_client_id": "client-radhika-02",
        },
    ]

    include_demo_clients = os.getenv("SEED_DEMO_TAXPAYERS", "false").strip().lower() == "true"
    for su in seed_users:
        if su["linked_client_id"]:
            if not include_demo_clients:
                continue
            if not db.query(DBClientProfile).filter(DBClientProfile.id == su["linked_client_id"]).first():
                continue
        existing_u = db.query(DBUser).filter(DBUser.id == su["id"]).first() or db.query(DBUser).filter(DBUser.email == su["email"]).first()
        if not existing_u:
            db.add(
                DBUser(
                    id=su["id"],
                    firm_id=su["firm_id"],
                    email=su["email"],
                    full_name=su["full_name"],
                    password_hash=_hash_seed_pw(su["password"]),
                    role=su["role"],
                    icai_membership_no=su["icai_membership_no"],
                    phone=su["phone"],
                    linked_client_id=su["linked_client_id"],
                    is_active=True,
                )
            )
    db.flush()

    # Seed Tax Cases & Staff Assignments for existing clients
    default_cases = [
        {
            "id": "case-arun-ay2526",
            "firm_id": "firm-sharma-01",
            "client_id": "client-arun-01",
            "client_pan": "ABCPA1092F",
            "assessment_year": "2025-26",
            "selected_itr_form": "ITR-1 (Sahaj)",
            "workflow_status": "READY_FOR_CA_REVIEW",
            "ca_review_status": "CA_APPROVED",
        },
        {
            "id": "case-radhika-ay2526",
            "firm_id": "firm-sharma-01",
            "client_id": "client-radhika-02",
            "client_pan": "ABCPR5491M",
            "assessment_year": "2025-26",
            "selected_itr_form": "ITR-4 (Sugam)",
            "workflow_status": "DOCUMENTS_PENDING",
            "ca_review_status": "PENDING_CA_REVIEW",
        },
    ]
    for dc in default_cases:
        if not db.query(DBClientProfile).filter(DBClientProfile.id == dc["client_id"]).first():
            continue
        existing_case = db.query(DBTaxCase).filter(DBTaxCase.id == dc["id"]).first()
        if not existing_case:
            db.add(
                DBTaxCase(
                    id=dc["id"],
                    firm_id=dc["firm_id"],
                    client_id=dc["client_id"],
                    client_pan=dc["client_pan"],
                    assessment_year=dc["assessment_year"],
                    period_type="ASSESSMENT_YEAR",
                    statutory_version_id="1961_AY2025_26",
                    selected_itr_form=dc["selected_itr_form"],
                    workflow_status=dc["workflow_status"],
                    ca_review_status=dc["ca_review_status"],
                    assigned_partner_id="staff-partner-01",
                    assigned_staff_id="staff-assoc-01",
                )
            )
            db.flush()

        for uid, arole in (("staff-partner-01", "PARTNER"), ("staff-assoc-01", "STAFF")):
            if db.query(DBUser).filter(DBUser.id == uid).first():
                exists_assign = (
                    db.query(DBCaseAssignment)
                    .filter(DBCaseAssignment.case_id == dc["id"], DBCaseAssignment.user_id == uid)
                    .first()
                )
                if not exists_assign:
                    db.add(
                        DBCaseAssignment(
                            id=f"assign-{dc['id']}-{uid}",
                            firm_id=dc["firm_id"],
                            case_id=dc["id"],
                            client_id=dc["client_id"],
                            user_id=uid,
                            assignment_role=arole,
                            assigned_by="System Seed",
                        )
                    )


def seed_initial_data(db: Session):
    _ensure_default_firm_users_and_cases(db)

    # Keep live workspace database empty until user/test explicitly enables sample taxpayers
    if os.getenv("SEED_DEMO_TAXPAYERS", "false").strip().lower() != "true":
        db.commit()
        return

    # Only seed taxpayer records if database has no taxpayers yet
    if db.query(DBClientProfile).count() > 0:
        db.commit()
        return

    # 1. Taxpayer: Arun Kumar Verma (Salaried Individual)
    arun = DBClientProfile(
        id="client-arun-01",
        firm_id="firm-sharma-01",
        pan="ABCPA1092F",
        name="Arun Kumar Verma",
        legal_type="INDIVIDUAL",
        occupation_profile="SALARIED",
        residential_status="RESIDENT",
        category="Individual - Salaried",
        tier="Gold",
        recommended_itr="ITR-1 (Sahaj)",
        email="arun.verma@demo.in",
        mobile="+91 98200 12345",
        employer_or_trade_name="Tata Consultancy Services Ltd",
        tan="BLRT01928F",
        bank_account_no="50100294819281",
        bank_ifsc="HDFC0000060",
        bank_name="HDFC Bank Ltd",
        status="READY_FOR_CA_REVIEW",
    )
    db.add(arun)

    # Arun's Documents
    doc1 = DBUploadedDocument(
        id="doc-arun-f16",
        firm_id="firm-sharma-01",
        client_id="client-arun-01",
        client_pan="ABCPA1092F",
        case_id="case-arun-ay2526",
        assessment_year="AY 2025-26",
        filename="Form16_Arun_TCS_AY2025-26.pdf",
        category="FORM_16",
        checklist_item_ids_json=json.dumps(["salary-form16", "ded-80c-receipts"]),
        page_count=4,
        status="PARSED",
        processing_status="PARSED",
        ca_review_status="VERIFIED",
        file_size_bytes=342100,
        file_type="application/pdf",
        extraction_engine="DETERMINISTIC_PDF",
        evidence_score=1.0,
        extracted_data_json=json.dumps({
            "gross_salary": 1450000.0,
            "exemptions_us_10": 48000.0,
            "standard_deduction": 75000.0,
            "professional_tax": 2400.0,
            "deductions_80c": 150000.0,
            "deductions_80ccd_1b": 50000.0,
            "deductions_80d": 25000.0,
            "total_tds": 128450.0,
        }),
        citations_json=json.dumps({
            "gross_salary": {"page": 2, "box": [72.0, 140.0, 520.0, 160.0]},
            "total_tds": {"page": 1, "box": [72.0, 310.0, 520.0, 330.0]},
            "standard_deduction": {"page": 2, "box": [72.0, 210.0, 520.0, 230.0]},
        }),
    )
    doc2 = DBUploadedDocument(
        id="doc-arun-26as",
        firm_id="firm-sharma-01",
        client_id="client-arun-01",
        client_pan="ABCPA1092F",
        case_id="case-arun-ay2526",
        assessment_year="AY 2025-26",
        filename="Form26AS_TRACES_ABCPA1092F.pdf",
        category="FORM_26AS",
        checklist_item_ids_json=json.dumps(["tax-26as-traces"]),
        page_count=2,
        status="PARSED",
        processing_status="PARSED",
        ca_review_status="VERIFIED",
        file_size_bytes=184500,
        file_type="application/pdf",
        extraction_engine="DETERMINISTIC_PDF",
        evidence_score=1.0,
        extracted_data_json=json.dumps({
            "total_tds_salary": 128450.0,
            "total_tds_non_salary": 0.0,
            "total_advance_tax": 0.0,
            "total_tax_credit": 128450.0,
        }),
        citations_json=json.dumps({
            "total_tax_credit": {"page": 1, "box": [72.0, 180.0, 520.0, 200.0]}
        }),
    )
    doc3 = DBUploadedDocument(
        id="doc-arun-ais",
        firm_id="firm-sharma-01",
        client_id="client-arun-01",
        client_pan="ABCPA1092F",
        case_id="case-arun-ay2526",
        assessment_year="AY 2025-26",
        filename="AIS_TIS_ABCPA1092F_AY2025-26.pdf",
        category="AIS",
        checklist_item_ids_json=json.dumps(["tax-ais-tis", "os-bank-interest"]),
        page_count=3,
        status="PARSED",
        processing_status="PARSED",
        ca_review_status="VERIFIED",
        file_size_bytes=219400,
        file_type="application/pdf",
        extraction_engine="DETERMINISTIC_PDF",
        evidence_score=1.0,
        extracted_data_json=json.dumps({
            "savings_interest": 18450.0,
            "dividend_income": 4200.0,
            "tds_reported": 128450.0,
        }),
        citations_json=json.dumps({
            "savings_interest": {"page": 1, "box": [72.0, 250.0, 520.0, 270.0]}
        }),
    )
    db.add_all([doc1, doc2, doc3])

    # Arun's Reconciliation Items
    recon1 = DBReconciliationItem(
        id="recon-arun-1",
        firm_id="firm-sharma-01",
        client_id="client-arun-01",
        case_id="case-arun-ay2526",
        row_key="row-tds-192",
        category="Tax Deducted at Source",
        client_pan="ABCPA1092F",
        source_a="Form 16 Part A",
        source_b="Form 26AS Part I",
        field_name="TCS Salary TDS Credit",
        amount_a=128450.0,
        amount_b=128450.0,
        ais_value=128450.0,
        variance=0.0,
        status="MATCH",
        match_status="MATCHED",
        notice_risk="LOW",
        statutory_rule="Rule 37BA & Section 143(1)(a) CPC TDS Credit Match",
        explanation="100% matched across employer Form 16 certificate and TRACES Form 26AS database.",
        resolution_action="NO_ACTION",
        resolved_value=128450.0,
        ca_notes="100% matched across employer certificate and TRACES database.",
        is_accepted=True,
    )
    recon2 = DBReconciliationItem(
        id="recon-arun-2",
        firm_id="firm-sharma-01",
        client_id="client-arun-01",
        case_id="case-arun-ay2526",
        row_key="row-ais-savings-interest",
        category="Income from Other Sources",
        client_pan="ABCPA1092F",
        source_a="AIS (SFT-005)",
        source_b="Bank Interest Computation",
        field_name="HDFC & SBI Savings Bank Interest",
        amount_a=None,
        amount_b=None,
        ais_value=18450.0,
        variance=0.0,
        status="MATCH",
        match_status="MATCHED",
        notice_risk="LOW",
        statutory_rule="Section 56(2) & Section 80TTA Deduction Rule",
        explanation="Declared under Income from Other Sources u/s 56. Eligible for 80TTA deduction up to ₹10,000 under Old Regime.",
        resolution_action="ADD_TO_OTHER_SOURCES",
        resolved_value=18450.0,
        ca_notes="Declared under Income from Other Sources u/s 56. Eligible for 80TTA deduction of ₹10,000 under Old Regime.",
        is_accepted=True,
    )
    db.add_all([recon1, recon2])

    # Arun's Tax Computation
    comp1 = DBTaxComputation(
        id="tax-arun-01",
        firm_id="firm-sharma-01",
        client_id="client-arun-01",
        case_id="case-arun-ay2526",
        client_pan="ABCPA1092F",
        ay="2025-26",
        gross_total_income=1472650.0,
        old_regime_tax=132840.0,
        new_regime_tax=122450.0,
        recommended_regime="New Regime",
        tds_credits=128450.0,
        refund_due=6000.0,
        balance_payable=0.0,
        computation_json=json.dumps({
            "recommended": "New Regime (Sec 115BAC)",
            "tax_savings": 10390.0,
            "standard_deduction": 75000.0,
            "net_taxable_income_new": 1397650.0,
            "net_taxable_income_old": 1217650.0,
        }),
        is_ca_approved=True,
        ca_approver="CA Rajesh Sharma (Partner) (CA_PARTNER)",
        ca_sign_off_hash="f292fd9e4e0b22269397a63e73f6a99bf3a99613",
        ca_notes="Assessee benefits by ₹10,390 under New Tax Regime (Section 115BAC) post Finance Act 2024 revisions. Return ready for ITR-1 e-filing.",
        approved_at=datetime.now(timezone.utc),
    )
    db.add(comp1)

    # Arun's DPDP Consent
    consent1 = DBDPDPConsent(
        id="dpdp-arun-01",
        firm_id="firm-sharma-01",
        client_id="client-arun-01",
        case_id="case-arun-ay2526",
        pan="ABCPA1092F",
        client_name="Arun Kumar Verma",
        purpose="Direct Tax Return Preparation, TRACES/AIS Verification & Annual Advisory",
        granted_at="2024-06-12T10:00:00Z",
        expires_at="2027-03-31",
        ip_address="192.168.1.102",
        status="ACTIVE",
        verification_mode="DIGITAL_OTP",
        token_hash="e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
    )
    db.add(consent1)

    # 2. Taxpayer: Dr. Radhika Sen (Professional Sec 44ADA)
    radhika = DBClientProfile(
        id="client-radhika-02",
        firm_id="firm-sharma-01",
        pan="ABCPR5491M",
        name="Dr. Radhika Sen",
        legal_type="INDIVIDUAL",
        occupation_profile="PROFESSIONAL",
        residential_status="RESIDENT",
        category="Individual - Professional (Sec 44ADA)",
        tier="Platinum",
        recommended_itr="ITR-4 (Sugam)",
        email="dr.radhika@senclinic.in",
        mobile="+91 98450 67890",
        employer_or_trade_name="Sen Super Speciality Dental Clinic",
        tan="DELF09281G",
        bank_account_no="000201004912",
        bank_ifsc="ICIC0000002",
        bank_name="ICICI Bank Ltd",
        status="DOCUMENTS_PENDING",
    )
    db.add(radhika)
    db.flush()

    # Now create users linked to Arun & Radhika plus cases & assignments
    _ensure_default_firm_users_and_cases(db)

    # Audit Logs
    log1 = DBAuditLog(
        id="log-001",
        firm_id="firm-sharma-01",
        case_id="case-arun-ay2526",
        timestamp=datetime.now(timezone.utc),
        actor="CA Rajesh Sharma (Demo Partner)",
        action="CASE_APPROVAL",
        client_name="Arun Kumar Verma",
        pan="ABCPA1092F",
        details="Completed 3-way cross-reconciliation and approved ITR-1 return under Section 115BAC. Refund of ₹6,000 verified.",
        ip_address="192.168.1.10",
        category="Approval (Demo)",
    )
    log2 = DBAuditLog(
        id="log-002",
        firm_id="firm-sharma-01",
        timestamp=datetime.now(timezone.utc),
        actor="System (Deterministic Database)",
        action="DB_INITIALIZATION",
        client_name="Firm Master",
        pan=None,
        details="Initialized canonical multi-firm relational schema and seeded statutory personas.",
        ip_address="127.0.0.1",
        category="System",
    )
    db.add_all([log1, log2])

    db.commit()
