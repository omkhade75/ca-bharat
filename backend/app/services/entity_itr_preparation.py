"""
Phase 11 Entity ITR Preparation Deliverables Builder (ITR-5, ITR-6, ITR-7)
Generates deterministic local workpapers in customer `07_itr_preparation/`:
- ITR_<N>_Prepared.pdf (Entity statutory computation & schedule summary, strictly NOT an official gazette PDF)
- ITR_<N>_Preparation.json (Structured internal statutory schedules & null-clean metadata; NOT an official CBDT schema JSON)
- ITR_<N>_Filing_Worksheet.xlsx (Executive summary, entity statutory computations, partner/MAT/trust schedules & blockers)
- ITR_<N>_Validation_Report.json (Explicitly marks official_schema_verified=False, portal export blocked pending official CBDT schema)
- ITR_<N>_CA_Preparation_Report.md (Comprehensive CA working & sign-off checklist)
"""

from __future__ import annotations

from datetime import datetime, timezone
import hashlib
import io
import json
from typing import Any, Dict, List

import fitz
from openpyxl import Workbook
from openpyxl.styles import Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from sqlalchemy.orm import Session

from ..db.models import DBClientProfile, DBTaxCase
from ..db.repository import TaxpayerRepository
from ..engine.tax_calculator import TaxCalculator
from ..models.tax_models import TaxComputationResult
from ..parsers.structured_doc_extractor import sanitize_excel_formula_injection
from ..registry.statutory_versions import assert_statutory_period_supported
from ..services.document_validation import derive_validated_tax_inputs_from_db
from ..services.financial_persistence_service import json_dumps_strict, strict_null_clean
from ..services.storage_service import PrivateStorageService


_HDR_FILL = PatternFill(start_color="0F2B46", end_color="0F2B46", fill_type="solid")
_SUB_FILL = PatternFill(start_color="E8EEF5", end_color="E8EEF5", fill_type="solid")
_HDR_FONT = Font(name="Calibri", size=11, bold=True, color="FFFFFF")
_BOLD_FONT = Font(name="Calibri", size=10, bold=True, color="0F172A")
_REG_FONT = Font(name="Calibri", size=10, color="1E293B")
_THIN = Side(border_style="thin", color="CBD5E1")
_BORDER = Border(left=_THIN, right=_THIN, top=_THIN, bottom=_THIN)


def _safe(v: Any) -> Any:
    if v is None or isinstance(v, (bool, int, float)):
        return v
    return sanitize_excel_formula_injection(str(v))


def _render_entity_pdf(
    form_code: str,
    ay: str,
    client_name: str,
    pan: str,
    comp: TaxComputationResult,
    blockers: List[str],
) -> bytes:
    doc = fitz.open()
    page = doc.new_page(width=595, height=842)
    y = 42
    page.insert_text((42, y), f"CA BHARAT AI — {form_code} LOCAL PREPARATION DRAFT (AY {ay})", fontsize=13, fontname="helv")
    y += 18
    page.insert_text((42, y), f"Taxpayer: {client_name[:60]}   |   PAN: {pan}   |   Law: {comp.statutory_version_id}", fontsize=9, fontname="helv")
    y += 16
    page.insert_text((42, y), "NOTICE: Internal CA statutory working & preparation sheet. Official CBDT JSON schema not bundled locally.", fontsize=8.5, fontname="helv")
    y += 22

    ed = dict(comp.entity_tax_details or {})
    rows: List[tuple[str, Any]] = [
        ("Selected ITR Form", form_code),
        ("Gross Total Income (INR)", f"{comp.gross_total_income:,.2f}"),
        ("Total Deductions / Exemptions (INR)", f"{comp.total_deductions:,.2f}"),
        ("Total Taxable Income (INR)", f"{comp.total_taxable_income:,.2f}"),
        ("Basic / Normal + Special Tax (INR)", f"{comp.basic_tax:,.2f}"),
        ("Surcharge (INR)", f"{comp.surcharge:,.2f}"),
        ("Health & Education Cess 4% (INR)", f"{comp.health_and_education_cess:,.2f}"),
        ("MAT / AMT Liability Computed (INR)", f"{comp.amt_115jc_tax:,.2f}"),
        ("MAT / AMT Triggered?", "YES" if comp.amt_115jc_applicable else "NO"),
        ("Total Tax Liability Rounded (INR)", f"{comp.total_tax_liability:,.2f}"),
        ("Total Prepaid Taxes TDS/TCS/Adv (INR)", f"{comp.total_prepaid_tax:,.2f}"),
        ("Net Payable / (Refund) Balance (INR)", f"{comp.net_tax_payable_or_refund:,.2f}"),
    ]
    if form_code == "ITR-5":
        s40b = ed.get("sec_40b") or {}
        rows.extend([
            ("Sec 40(b) Book Profit (INR)", f"{float(s40b.get('book_profit_40b') or 0):,.2f}"),
            ("Sec 40(b) Allowable Remuneration (INR)", f"{float(s40b.get('allowable_remuneration') or 0):,.2f}"),
            ("Sec 40(b)(iv) Allowable Partner Int (INR)", f"{float(s40b.get('allowable_partner_interest') or 0):,.2f}"),
            ("Sec 115JD AMT Credit C/F (INR)", f"{comp.amt_credit_carried_forward_115jd:,.2f}"),
        ])
    elif form_code == "ITR-6":
        mat = ed.get("mat_115jb") or {}
        rows.extend([
            ("Corporate Tax Regime", ed.get("corporate_regime")),
            ("Base Corporate Rate", f"{float(ed.get('corporate_base_rate') or 0)*100:.1f}%"),
            ("MAT Book Profit u/s 115JB (INR)", f"{float(mat.get('book_profit_115jb') or 0):,.2f}"),
            ("Sec 115JAA MAT Credit C/F (INR)", f"{float(mat.get('mat_credit_cf_115jaa') or 0):,.2f}"),
        ])
    elif form_code == "ITR-7":
        rows.extend([
            ("Registration Section / URN", f"{ed.get('registration_section')} / {ed.get('registration_number') or 'MISSING'}"),
            ("15% Unconditional Accumulation (INR)", f"{float(ed.get('unconditional_15pct_accumulation') or 0):,.2f}"),
            ("Total Applied + Form 10/9A (INR)", f"{float(ed.get('total_applied_and_accumulated') or 0):,.2f}"),
            ("Sec 115BBC Anonymous Tax (INR)", f"{float(ed.get('tax_115bbc_30pct') or 0):,.2f}"),
            ("Audit Form / UDIN", f"{ed.get('audit_form_type') or 'N/A'} / {ed.get('audit_udin') or 'MISSING'}"),
        ])

    for label, val in rows:
        page.insert_text((42, y), str(label)[:46], fontsize=9.5, fontname="helv")
        page.insert_text((320, y), str(val)[:42], fontsize=9.5, fontname="helv")
        y += 16
        if y > 760:
            break

    if blockers:
        y += 12
        page.insert_text((42, y), "FINALIZATION BLOCKERS REQUIRING CA ACTION:", fontsize=10, fontname="helv")
        y += 15
        for blk in blockers[:8]:
            page.insert_text((48, y), f"- {str(blk)[:88]}", fontsize=8.5, fontname="helv")
            y += 13

    out = doc.tobytes()
    doc.close()
    return out


def _render_entity_excel(
    form_code: str,
    ay: str,
    client_name: str,
    pan: str,
    comp: TaxComputationResult,
    blockers: List[str],
) -> bytes:
    wb = Workbook()
    ws = wb.active
    ws.title = f"{form_code} Summary"
    ws.cell(1, 1, f"{form_code} Statutory Preparation Workbook — {client_name} ({pan}) — AY {ay}").font = _BOLD_FONT
    rows = [
        ("ITR Form Code", form_code),
        ("Statutory Version", comp.statutory_version_id),
        ("Gross Total Income", comp.gross_total_income),
        ("Total Deductions / Exemptions", comp.total_deductions),
        ("Total Taxable Income", comp.total_taxable_income),
        ("Basic Tax", comp.basic_tax),
        ("Surcharge", comp.surcharge),
        ("Health & Education Cess (4%)", comp.health_and_education_cess),
        ("MAT / AMT Computed", comp.amt_115jc_tax),
        ("MAT / AMT Triggered", "YES" if comp.amt_115jc_applicable else "NO"),
        ("MAT / AMT Credit C/F", comp.amt_credit_carried_forward_115jd),
        ("Total Tax Liability (Rounded)", comp.total_tax_liability),
        ("Total Prepaid Taxes", comp.total_prepaid_tax),
        ("Net Payable / (Refund)", comp.net_tax_payable_or_refund),
        ("Official CBDT Portal Schema Verified", "FALSE (NOT BUNDLED LOCALLY — CA PREPARATION WORKPAPER ONLY)"),
    ]
    for r_i, (k, v) in enumerate(rows, start=3):
        c1 = ws.cell(r_i, 1, _safe(k))
        c1.font = _BOLD_FONT
        c1.fill = _SUB_FILL
        c1.border = _BORDER
        c2 = ws.cell(r_i, 2, _safe(v))
        c2.font = _REG_FONT
        c2.border = _BORDER
    ws.column_dimensions["A"].width = 42
    ws.column_dimensions["B"].width = 56

    ws_det = wb.create_sheet("Entity Schedule Details")
    ws_det.cell(1, 1, "Key / Item").fill = _HDR_FILL
    ws_det.cell(1, 1).font = _HDR_FONT
    ws_det.cell(1, 2, "Value").fill = _HDR_FILL
    ws_det.cell(1, 2).font = _HDR_FONT
    r_idx = 2
    for k, v in (comp.entity_tax_details or {}).items():
        if isinstance(v, (dict, list)):
            ws_det.cell(r_idx, 1, _safe(k)).font = _BOLD_FONT
            ws_det.cell(r_idx, 2, _safe(json.dumps(v, ensure_ascii=False))).font = _REG_FONT
        else:
            ws_det.cell(r_idx, 1, _safe(k)).font = _BOLD_FONT
            ws_det.cell(r_idx, 2, _safe(v)).font = _REG_FONT
        r_idx += 1
    for b in blockers:
        ws_det.cell(r_idx, 1, "BLOCKER").font = _BOLD_FONT
        ws_det.cell(r_idx, 2, _safe(b)).font = _REG_FONT
        r_idx += 1
    ws_det.column_dimensions["A"].width = 36
    ws_det.column_dimensions["B"].width = 78

    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def prepare_entity_itr_deliverables(
    *,
    db: Session,
    client_row: DBClientProfile,
    case_obj: DBTaxCase,
    canon_payload: Dict[str, Any],
    eff_form: str,
    norm_ay: str,
    firm_id: str,
    actor_label: str,
    snap_ver: int = 1,
    snap_hash: str = "",
) -> Dict[str, Any]:
    """Prepares local statutory computations & artifacts for ITR-5, ITR-6, and ITR-7."""
    assert_statutory_period_supported(norm_ay)
    repo = TaxpayerRepository(db)
    derived = derive_validated_tax_inputs_from_db(
        db=db,
        client_id=client_row.id,
        client_pan=client_row.pan,
        case_id=case_obj.id,
        assessment_year=norm_ay,
        occupation_profile=getattr(client_row, "occupation_profile", None),
        client_profile={"name": client_row.name, "pan": client_row.pan, "legal_type": client_row.legal_type},
    )
    inc = derived["income"]
    ent_in = dict(canon_payload.get("entity_inputs") or {})
    inc.entity_inputs = ent_in
    bp_c = dict(canon_payload.get("business_profession") or {})
    if bp_c.get("net_pgbp_profit") is not None:
        inc.income_pgbp = float(bp_c["net_pgbp_profit"])
    if bp_c.get("gross_turnover") is not None:
        inc.gross_turnover = float(bp_c["gross_turnover"])

    prepaid = float(derived.get("prepaid_tax") or 0.0)
    adv_t = float(derived.get("advance_tax") or 0.0)
    sa_t = float((canon_payload.get("taxes_paid") or {}).get("self_assessment_tax") or 0.0)

    if eff_form == "ITR-5":
        comp = TaxCalculator.compute_firm_llp_tax(
            entity_type=str(client_row.legal_type or "PARTNERSHIP_FIRM"),
            income=inc,
            assessment_year=norm_ay,
            prepaid_tax=prepaid,
            advance_tax=adv_t,
            self_assessment_tax=sa_t,
            deductions_vi_a_profit_linked=float(ent_in.get("deductions_vi_a_profit_linked") or 0.0),
            deduction_35ad=float(ent_in.get("deduction_35ad") or 0.0),
            deduction_10aa=float(ent_in.get("deduction_10aa") or 0.0),
            amt_credit_bf_115jd=float(ent_in.get("amt_credit_bf_115jd") or 0.0),
        )
    elif eff_form == "ITR-6":
        comp = TaxCalculator.compute_corporate_tax(
            income=inc,
            assessment_year=norm_ay,
            corporate_regime=str(ent_in.get("corporate_regime") or "115BAA"),
            gross_turnover_prior_2yr=float(ent_in.get("gross_turnover_prior_2yr") or inc.gross_turnover or 0.0),
            book_profit_115jb=ent_in.get("book_profit_115jb"),
            mat_credit_bf_115jaa=float(ent_in.get("mat_credit_bf_115jaa") or 0.0),
            prepaid_tax=prepaid,
            advance_tax=adv_t,
            self_assessment_tax=sa_t,
            deduction_80jjiaa_or_80m=float(ent_in.get("deduction_80jjiaa_or_80m") or 0.0),
        )
    else:  # ITR-7
        comp = TaxCalculator.compute_trust_itr7_tax(
            trust_inputs=ent_in.get("trust_inputs") or ent_in,
            assessment_year=norm_ay,
            prepaid_tax=prepaid,
            advance_tax=adv_t,
            self_assessment_tax=sa_t,
        )

    ed = dict(comp.entity_tax_details or {})
    blockers = list(ed.get("blockers") or [])
    blockers.append(
        f"Official CBDT Draft-04 portal JSON schema for {eff_form} is NOT bundled locally in CA Bharat AI; export JSON is structured preparation-only."
    )

    prep_json_obj = strict_null_clean({
        "preparation_schema_version": "11.0.0",
        "itr_form": eff_form,
        "assessment_year": norm_ay,
        "statutory_version_id": comp.statutory_version_id,
        "client": {"name": client_row.name, "pan": client_row.pan, "legal_type": client_row.legal_type},
        "official_cbdt_schema_verified": False,
        "can_export_official_json": False,
        "can_mark_ready": False,
        "computation_summary": comp.model_dump(mode="json"),
        "entity_tax_details": ed,
        "blockers": blockers,
        "prepared_at": datetime.now(timezone.utc).isoformat(),
    })

    val_rep_obj = {
        "itr_form": eff_form,
        "assessment_year": norm_ay,
        "statutory_version_id": comp.statutory_version_id,
        "official_schema_verified": False,
        "schema_compliance_passed": False,
        "can_mark_ready": False,
        "can_export_filing_json": False,
        "blockers": blockers,
        "scope_note": f"{eff_form} statutory computation and CA workpaper completed locally; official portal JSON schema is pending local release integration.",
    }

    md_lines = [
        f"# {eff_form} CA Preparation & Statutory Working Report — {client_row.name} (`{client_row.pan}`)",
        "",
        f"- **Assessment Year:** {norm_ay} (`{comp.statutory_version_id}`)",
        f"- **Gross Total Income:** ₹{comp.gross_total_income:,.2f}",
        f"- **Total Taxable Income:** ₹{comp.total_taxable_income:,.2f}",
        f"- **Total Tax Liability (Rounded):** ₹{comp.total_tax_liability:,.2f}",
        f"- **Official Portal Schema Status:** `NOT BUNDLED LOCALLY (CA PREP WORKPAPER ONLY)`",
        "",
        "## Blockers & CA Review Checklist",
        *[f"- {b}" for b in blockers],
    ]
    md_bytes = "\n".join(md_lines).encode("utf-8")
    prep_bytes = json_dumps_strict(prep_json_obj).encode("utf-8")
    val_bytes = json_dumps_strict(val_rep_obj).encode("utf-8")
    pdf_bytes = _render_entity_pdf(eff_form, norm_ay, client_row.name, client_row.pan, comp, blockers)
    xlsx_bytes = _render_entity_excel(eff_form, norm_ay, client_row.name, client_row.pan, comp, blockers)

    f_num = eff_form.split("-")[-1]
    f_tok = eff_form.replace("-", "")
    files_spec = [
        (f"{f_tok}_PREPARED_PDF", f"ITR_{f_num}_Prepared.pdf", pdf_bytes),
        (f"{f_tok}_PREPARATION_JSON", f"ITR_{f_num}_Preparation.json", prep_bytes),
        (f"{f_tok}_FILING_WORKSHEET_EXCEL", f"ITR_{f_num}_Filing_Worksheet.xlsx", xlsx_bytes),
        (f"{f_tok}_VALIDATION_REPORT_JSON", f"ITR_{f_num}_Validation_Report.json", val_bytes),
        (f"{f_tok}_CA_PREPARATION_REPORT", f"ITR_{f_num}_CA_Preparation_Report.md", md_bytes),
    ]
    artifacts: Dict[str, Any] = {}
    for atype, fname, data in files_spec:
        info = PrivateStorageService.save_stage_artifact(
            data=data,
            firm_id=firm_id,
            client_id=client_row.id,
            case_id=case_obj.id,
            stage_folder="07_itr_preparation",
            filename=fname,
            assessment_year=norm_ay,
            customer_name=client_row.name,
            db=db,
        )
        art = repo.register_generated_artifact(
            firm_id=firm_id,
            client_id=client_row.id,
            case_id=case_obj.id,
            artifact_type=atype,
            stage_folder=info["stage_folder"],
            filename=info["filename"],
            storage_path=info["storage_path"],
            sha256=info["sha256"],
            size_bytes=info["size_bytes"],
            created_by=actor_label,
            canonical_snapshot_version=snap_ver,
            canonical_snapshot_hash=snap_hash,
        )
        artifacts[atype] = {
            "artifact_id": art.id,
            "filename": info["filename"],
            "storage_path": info["storage_path"],
            "sha256": info["sha256"],
            "size_bytes": info["size_bytes"],
        }
    db.commit()

    return {
        "preparation_schema_version": "11.0.0",
        "form_code": eff_form,
        "itr_form": eff_form,
        "assessment_year": norm_ay,
        "statutory_version_id": comp.statutory_version_id,
        "official_schema_verified": False,
        "official_export_allowed": False,
        "can_export_filing_json": False,
        "can_mark_ready": False,
        "blockers": blockers,
        "official_export_block_reasons": blockers,
        "computation": comp.model_dump(mode="json"),
        "artifacts": artifacts,
    }
