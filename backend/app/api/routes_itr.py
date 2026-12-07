"""
Deterministic ITR Selection API Routes
Governed by Rule 12 of the Income-tax Rules, 1962 and CBDT AY 2025-26 Return Instructions
Zero-LLM statutory rule engine with CA confirmation & review flags.
"""

from datetime import datetime, timezone
import json
from typing import Optional, Dict, Any
from fastapi import APIRouter, HTTPException, Depends, Query
from pydantic import BaseModel
from sqlalchemy.orm import Session

from ..db.session import get_db
from ..db.repository import TaxpayerRepository
from ..engine.itr_selector import ITRSelectionEngine, ITRSelectionResult
from ..registry.statutory_versions import UnsupportedStatutoryPeriodError
from ..services.case_manager import case_manager
from ..services.document_validation import derive_validated_tax_inputs_from_db
from ..services.tenant_resolver import resolve_authorized_client
from .auth_context import (
    ActorContext,
    require_authenticated_actor,
    assert_client_case_access,
)

router = APIRouter(prefix="/api/itr", tags=["Deterministic ITR Selection"])


class EvaluateITRRequest(BaseModel):
    case_id: Optional[str] = None
    entity_type: Optional[str] = None
    residential_status: Optional[str] = None
    income_overrides: Optional[Dict[str, Any]] = None
    disclosure_overrides: Optional[Dict[str, Any]] = None


class ConfirmITRRequest(BaseModel):
    case_id: Optional[str] = None
    confirmed_form: str
    ca_notes: str


def _build_evaluation_inputs(db: Session, client, case_id: Optional[str] = None):
    repo = TaxpayerRepository(db)
    db_recon_rows = repo.get_reconciliation_items_by_client_id(client.id, case_id=case_id, firm_id=getattr(client, "firm_id", None))
    if not db_recon_rows:
        db_recon_rows = repo.get_reconciliation_items_by_pan(client.pan, case_id=case_id, firm_id=getattr(client, "firm_id", None))

    from ..db.models import DBTaxCase
    from ..services.canonical_service import CanonicalTaxCaseService
    resolved_ay = None
    if case_id:
        tc_hit = db.query(DBTaxCase).filter(DBTaxCase.id == case_id).first()
        if tc_hit and getattr(tc_hit, "assessment_year", None):
            resolved_ay = str(tc_hit.assessment_year)
    if not resolved_ay:
        tc_def = CanonicalTaxCaseService.resolve_tax_case(
            db=db, firm_id=getattr(client, "firm_id", "firm-sharma-01"), client_id=client.id, case_id=case_id
        )
        if tc_def and getattr(tc_def, "assessment_year", None):
            resolved_ay = str(tc_def.assessment_year)
    if not resolved_ay and getattr(client, "assessment_year", None):
        resolved_ay = str(client.assessment_year)
    ay = (resolved_ay or case_manager.get_client_assessment_year(client.pan, case_id)).replace("AY ", "").strip()
    occ = client.occupation_profile.value if getattr(client, "occupation_profile", None) else None

    derived = derive_validated_tax_inputs_from_db(
        db=db,
        client_id=client.id,
        client_pan=client.pan,
        case_id=case_id,
        assessment_year=ay,
        occupation_profile=occ,
        reconciled_rows=db_recon_rows,
    )

    inc = derived["income"]
    intake = getattr(client, "intake_discovery", {}) or {}
    disclosures = intake.get("specialDisclosures", {}) or {}
    hp_info = intake.get("houseProperty", {}) or {}
    bp_info = intake.get("businessProfession", {}) or {}
    cg_info = intake.get("capitalGains", {}) or {}

    hp_count_from_intake = (
        len(hp_info.get("properties") or [])
        if hp_info.get("hasIncome") == "YES"
        else 0
    )
    effective_hp_count = max(hp_count_from_intake, 1 if inc.income_house_property != 0 else 0)

    has_business_intake = bp_info.get("hasIncome") == "YES"
    bundle = derived.get("bundle") or {}
    biz_doc = bundle.get("business_data") or {}
    gst_doc = bundle.get("gst_data") or {}
    occ_val = occ or ""
    bp_turnover = float(
        bp_info.get("grossTurnoverOrReceipts")
        or biz_doc.get("gross_turnover")
        or gst_doc.get("taxable_turnover")
        or 0.0
    )
    dig_rc = float(bp_info.get("digitalReceipts") or biz_doc.get("digital_upi_receipts") or 0.0)
    cash_rc = bp_info.get("cashReceipts") if bp_info.get("cashReceipts") is not None else biz_doc.get("cash_receipts")
    goods_list = bp_info.get("goodsCarriages") or []
    goods_count = int(bp_info.get("goodsCarriagesCount") or len(goods_list) or 0)
    has_cg_intake = cg_info.get("hasIncome") == "YES"
    has_actual_books = bool((derived.get("business_financials") or {}).get("has_actual_books"))
    inferred_presumptive = bp_info.get("presumptiveElection")
    if inc.is_presumptive_44ada and (not inferred_presumptive or inferred_presumptive == "NONE"):
        inferred_presumptive = "44ADA"
    elif (not inferred_presumptive or inferred_presumptive == "NONE") and (
        biz_doc.get("presumptive_income_44ad") is not None
        or (occ_val == "SHOPKEEPER_RETAIL" and not has_actual_books)
    ):
        inferred_presumptive = "44AD"

    agri_fin = derived.get("agricultural_financials") or {}
    agri_net_inc = float(
        agri_fin.get("net_agricultural_income")
        or disclosures.get("agriculturalIncomeAmount")
        or intake.get("otherSources", {}).get("agriculturalIncome")
        or 0.0
    )

    incomes_dict = {
        "salary": inc.income_salaries,
        "house_property": inc.income_house_property,
        "house_property_count": effective_hp_count,
        "business_profession": inc.income_pgbp,
        "has_business_profession": (
            inc.income_pgbp > 0
            or inc.is_presumptive_44ada
            or has_business_intake
            or bool(biz_doc)
            or bool(gst_doc)
            or (occ_val == "SHOPKEEPER_RETAIL")
            or inferred_presumptive in ("44AD", "44ADA", "44AE")
        ) and occ_val != "FARMER",
        "presumptive_election": inferred_presumptive,
        "turnover": bp_turnover,
        "digital_receipts": dig_rc,
        "cash_receipts": float(cash_rc) if cash_rc is not None else None,
        "professional_receipts": inc.gross_professional_receipts or bp_turnover,
        "goods_carriages": goods_list,
        "goods_carriages_count": goods_count,
        "capital_gains_stcg": inc.stcg_111a + inc.stcg_slab,
        "capital_gains_ltcg": inc.ltcg_112a + inc.ltcg_112,
        "capital_gains_ltcg_112a": inc.ltcg_112a,
        "capital_gains_ltcg_112": inc.ltcg_112,
        "capital_gains": inc.total_capital_gains,
        "has_capital_gains": inc.total_capital_gains > 0 or has_cg_intake,
        "other_sources": inc.total_other_sources,
        "savings_interest": inc.savings_interest,
        "dividend_income": inc.dividend_income,
        "agricultural_income": agri_net_inc,
    }

    has_unlisted = (
        disclosures.get("holdsUnlistedShares") == "YES"
        or disclosures.get("hasUnlistedEquityShares") == "YES"
    )
    disclosures_dict = {
        "is_director_in_company": disclosures.get("hasDirectorship") == "YES",
        "holds_unlisted_equity": has_unlisted,
        "has_foreign_assets_or_income": disclosures.get("hasForeignAssetsOrIncome") == "YES",
        "has_crypto_or_vda": disclosures.get("hasCryptoOrVDA") == "YES",
        "confirmed_no_directorship": disclosures.get("hasDirectorship") == "NO",
        "confirmed_no_unlisted_equity": (
            disclosures.get("holdsUnlistedShares") == "NO"
            or disclosures.get("hasUnlistedEquityShares") == "NO"
        ),
        "confirmed_no_foreign_assets": disclosures.get("hasForeignAssetsOrIncome") == "NO",
    }

    entity_type = client.legal_type.value if getattr(client, "legal_type", None) else "INDIVIDUAL"
    residential_status = client.residential_status.value if getattr(client, "residential_status", None) else "RESIDENT"

    return entity_type, residential_status, incomes_dict, disclosures_dict, ay


@router.get("/client/{client_id}", response_model=ITRSelectionResult)
def get_client_itr_selection(
    client_id: str,
    case_id: Optional[str] = Query(None),
    actor: ActorContext = Depends(require_authenticated_actor),
    db: Session = Depends(get_db),
):
    """Evaluates and returns deterministic ITR selection and eligibility breakdown from validated DB data."""
    client = resolve_authorized_client(
        db=db,
        actor=actor,
        client_id=client_id,
        case_id=case_id,
        require_ca_role=False,
    )
    if not client:
        raise HTTPException(status_code=404, detail=f"Client {client_id} not found.")

    entity_type, res_status, incomes_dict, disclosures_dict, ay = _build_evaluation_inputs(
        db, client, case_id
    )

    try:
        result = ITRSelectionEngine.evaluate(
            entity_type=entity_type,
            residential_status=res_status,
            incomes=incomes_dict,
            disclosures=disclosures_dict,
            assessment_year=ay,
        )
    except UnsupportedStatutoryPeriodError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    # Check if CA has already confirmed or overridden form in DB
    repo = TaxpayerRepository(db)
    comp = (
        repo.get_tax_computation_by_client_id(client.id, firm_id=actor.firm_id, case_id=case_id)
        or repo.get_tax_computation_by_pan(client.pan, firm_id=actor.firm_id, case_id=case_id)
    )
    if comp and comp.itr_selection_json:
        try:
            persisted = json.loads(comp.itr_selection_json)
            if persisted.get("is_ca_confirmed"):
                result.is_ca_confirmed = True
                result.confirmed_by = persisted.get("confirmed_by")
                result.confirmed_at = persisted.get("confirmed_at")
                result.confirmation_notes = persisted.get("confirmation_notes")
                if persisted.get("recommended_form"):
                    result.recommended_form = persisted.get("recommended_form")
                    result.form_code = persisted.get("form_code", result.form_code)
        except Exception:
            pass

    return result


@router.post("/client/{client_id}/evaluate", response_model=ITRSelectionResult)
def evaluate_custom_itr_selection(
    client_id: str,
    req: EvaluateITRRequest,
    actor: ActorContext = Depends(require_authenticated_actor),
    db: Session = Depends(get_db),
):
    """Evaluates ITR selection with optional what-if disclosures or income adjustments."""
    client = resolve_authorized_client(
        db=db,
        actor=actor,
        client_id=client_id,
        case_id=req.case_id,
        require_ca_role=False,
    )
    if not client:
        raise HTTPException(status_code=404, detail=f"Client {client_id} not found.")

    entity_type, res_status, incomes_dict, disclosures_dict, ay = _build_evaluation_inputs(
        db, client, req.case_id
    )

    if req.entity_type:
        entity_type = req.entity_type
    if req.residential_status:
        res_status = req.residential_status
    if req.income_overrides:
        incomes_dict.update(req.income_overrides)
    if req.disclosure_overrides:
        disclosures_dict.update(req.disclosure_overrides)

    try:
        return ITRSelectionEngine.evaluate(
            entity_type=entity_type,
            residential_status=res_status,
            incomes=incomes_dict,
            disclosures=disclosures_dict,
            assessment_year=ay,
        )
    except UnsupportedStatutoryPeriodError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.post("/client/{client_id}/confirm", response_model=ITRSelectionResult)
def confirm_client_itr_selection(
    client_id: str,
    req: ConfirmITRRequest,
    actor: ActorContext = Depends(require_authenticated_actor),
    db: Session = Depends(get_db),
):
    """Authorised CA confirmation of the statutory return form."""
    client = resolve_authorized_client(
        db=db,
        actor=actor,
        client_id=client_id,
        case_id=req.case_id,
        require_ca_role=True,
    )
    if not client:
        raise HTTPException(status_code=404, detail=f"Client {client_id} not found.")

    entity_type, res_status, incomes_dict, disclosures_dict, ay = _build_evaluation_inputs(
        db, client, req.case_id
    )

    try:
        result = ITRSelectionEngine.evaluate(
            entity_type=entity_type,
            residential_status=res_status,
            incomes=incomes_dict,
            disclosures=disclosures_dict,
            assessment_year=ay,
        )
    except UnsupportedStatutoryPeriodError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    # Apply CA confirmation
    now_iso = datetime.now(timezone.utc).isoformat()
    approver = f"{actor.actor_name} ({actor.role})"
    result.recommended_form = req.confirmed_form
    result.form_code = req.confirmed_form.split(" ")[0]
    result.is_ca_confirmed = True
    result.confirmed_by = approver
    result.confirmed_at = now_iso
    result.confirmation_notes = req.ca_notes

    repo = TaxpayerRepository(db)
    repo.update_itr_selection(
        pan=client.pan,
        selected_itr_form=result.form_code,
        itr_selection_data=result.model_dump(),
        client_id=client.id,
        ca_notes=req.ca_notes,
        confirmed_by=approver,
        firm_id=actor.firm_id,
        case_id=req.case_id,
    )
    # Keep active TaxCase and Canonical Snapshot in lockstep with CA-confirmed ITR form
    from ..db.models import DBTaxCase, DBCanonicalTaxCase
    tc_rows = db.query(DBTaxCase).filter(DBTaxCase.client_id == client.id, DBTaxCase.firm_id == actor.firm_id).all()
    for tc in tc_rows:
        if not req.case_id or tc.id == req.case_id or len(tc_rows) == 1:
            tc.selected_itr_form = result.form_code
    can_rows = db.query(DBCanonicalTaxCase).filter(DBCanonicalTaxCase.client_id == client.id, DBCanonicalTaxCase.firm_id == actor.firm_id).all()
    for cn in can_rows:
        if not req.case_id or cn.case_id == req.case_id or len(can_rows) == 1:
            if cn.selected_itr_form != result.form_code:
                cn.selected_itr_form = result.form_code
                from ..services.filing_lifecycle import invalidate_active_approvals_if_drifted
                invalidate_active_approvals_if_drifted(
                    db=db, canon=cn, actor_id=actor.actor_id, actor_name=actor.actor_name, actor_role=actor.role,
                    reason=f"Selected ITR form changed to {result.form_code}; prior approval invalidated.",
                )
    db.commit()

    # Sync client profile
    client.itr_form_type = req.confirmed_form

    details = f"CA confirmed return form {req.confirmed_form} for {client.name} ({client.pan}). Notes: {req.ca_notes}"
    repo.add_audit_log(
        firm_id=actor.firm_id,
        case_id=req.case_id,
        actor=approver,
        action="ITR_FORM_CONFIRMED",
        details=details,
        client_name=client.name,
        pan=client.pan,
        category="Statutory Compliance",
    )
    case_manager.log_event(
        actor=approver,
        action="ITR_FORM_CONFIRMED",
        details=details,
        pan=client.pan,
    )

    return result
