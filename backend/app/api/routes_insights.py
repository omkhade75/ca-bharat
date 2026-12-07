"""
Engine 2 Financial Insights Agent API Routes
Exposes real, local-DB-derived personal finance intelligence, deduction headroom,
advance tax schedules, LTCG harvesting, and cash optimization insights, plus persisted
local report deliverables inside `08_financial_insights/`.
"""

import hashlib
from html import escape
import io
import os
from typing import Any, Dict, Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import Response
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from sqlalchemy.orm import Session

from ..db.repository import TaxpayerRepository
from ..db.session import get_db
from ..engine.insights_agent import FinancialInsightsAgent
from ..services.canonical_service import CanonicalTaxCaseService
from ..services.financial_persistence_service import (
    _next_artifact_version,
    json_dumps_strict,
)
from ..services.storage_service import PrivateStorageService, StorageIntegrityError, sanitize_filename
from ..services.tenant_resolver import resolve_authorized_client
from .auth_context import ActorContext, require_authenticated_actor

router = APIRouter(prefix="/api/insights", tags=["Financial Insights Agent (Engine 2)"])


def _fmt_inr(val: Any) -> str:
    if val is None or val == "":
        return "N/A"
    if isinstance(val, (int, float)):
        return f"INR {val:,.2f}"
    return str(val)


def _build_annual_insights_pdf_bytes(insights: Dict[str, Any], *, is_synthetic_demo: bool) -> bytes:
    buf = io.BytesIO()
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "InsTitle", parent=styles["Heading1"], fontSize=14, textColor=colors.HexColor("#10243E"), spaceAfter=4
    )
    sub_style = ParagraphStyle(
        "InsSub", parent=styles["Normal"], fontSize=8.5, textColor=colors.HexColor("#475569"), spaceAfter=8
    )
    sec_style = ParagraphStyle(
        "InsSec", parent=styles["Heading2"], fontSize=10.5, textColor=colors.HexColor("#10243E"), spaceBefore=8, spaceAfter=4
    )
    cell_style = ParagraphStyle("InsCell", parent=styles["Normal"], fontSize=8, leading=10.5, textColor=colors.HexColor("#0F172A"))
    warn_style = ParagraphStyle("InsWarn", parent=styles["Normal"], fontSize=8.5, textColor=colors.HexColor("#92400E"))

    def _on_page(canv, doc_obj):
        canv.saveState()
        if is_synthetic_demo:
            canv.setFont("Helvetica-Bold", 24)
            canv.setFillColorRGB(0.82, 0.85, 0.88)
            canv.translate(300, 420)
            canv.rotate(38)
            canv.drawCentredString(0, 0, "DEMO DATA — NOT FOR FILING")
            canv.rotate(-38)
            canv.translate(-300, -420)
        canv.setFont("Helvetica", 7.5)
        canv.setFillColorRGB(0.45, 0.5, 0.58)
        canv.drawString(16 * mm, 10 * mm, "CA Bharat AI — Local Financial Insights Summary (Generated from Local SQLite Records)")
        canv.drawRightString(A4[0] - 16 * mm, 10 * mm, f"Page {doc_obj.page}")
        canv.restoreState()

    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=16 * mm, rightMargin=16 * mm, topMargin=16 * mm, bottomMargin=18 * mm)
    story = []
    exec_sum = insights.get("executive_summary") or {}
    inc = insights.get("income_composition") or {}
    recon = insights.get("reconciliation_risk_brief") or {}
    src_counts = insights.get("source_counts") or {}

    story.append(Paragraph(escape(f"Annual Financial Insights — {insights.get('client_name', 'Taxpayer')}"), title_style))
    story.append(
        Paragraph(
            escape(
                f"PAN: {insights.get('pan', 'N/A')} | AY {insights.get('assessment_year', '2026-27')} | "
                f"Status: {insights.get('status', 'READY')} | CA Approved: {'Yes' if src_counts.get('ca_approved') else 'Pending'}"
            ),
            sub_style,
        )
    )
    if is_synthetic_demo:
        story.append(Paragraph("DEMO DATA — Synthetic profile report generated locally for CA verification.", warn_style))
        story.append(Spacer(1, 4))

    story.append(Paragraph("1. Executive Financial & Tax Summary", sec_style))
    summary_rows = [
        ["Metric", "Value", "Metric", "Value"],
        ["Gross Income", _fmt_inr(exec_sum.get("gross_income")), "Net Taxable Income", _fmt_inr(exec_sum.get("net_taxable_income"))],
        ["Old Regime Tax", _fmt_inr(exec_sum.get("old_regime_tax")), "New Regime Tax", _fmt_inr(exec_sum.get("new_regime_tax"))],
        ["Recommended Regime", str(exec_sum.get("recommended_regime") or "N/A"), "Regime Savings", _fmt_inr(exec_sum.get("regime_savings"))],
        ["TDS / Prepaid Paid", _fmt_inr(exec_sum.get("tds_and_advance_paid")), "Balance Payable / Refund", _fmt_inr(exec_sum.get("balance_payable") if (exec_sum.get("balance_payable") or 0) > 0 else exec_sum.get("refund_due"))],
        ["Selected ITR Form", str(exec_sum.get("selected_itr_form") or "N/A"), "Notice Risk / Unresolved", f"{exec_sum.get('notice_risk_level', 'LOW')} ({recon.get('unresolved_count', 0)} open)"],
    ]
    tbl = Table(summary_rows, colWidths=[38 * mm, 50 * mm, 42 * mm, 48 * mm])
    tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#10243E")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTSIZE", (0, 0), (-1, -1), 8),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#CBD5E1")),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F8FAFC")]),
                ("PADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    story.append(tbl)

    story.append(Paragraph("2. Income Composition", sec_style))
    inc_rows = [
        ["Income Head", "Amount"],
        ["Salary", _fmt_inr(inc.get("salary"))],
        ["House Property", _fmt_inr(inc.get("house_property"))],
        ["Business / Profession", _fmt_inr(inc.get("pgbp"))],
        ["Capital Gains", _fmt_inr(inc.get("capital_gains"))],
        ["Other Sources (FD + Savings)", _fmt_inr(inc.get("other_sources"))],
    ]
    inc_tbl = Table(inc_rows, colWidths=[90 * mm, 88 * mm])
    inc_tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#E8EEF5")),
                ("FONTSIZE", (0, 0), (-1, -1), 8),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#CBD5E1")),
                ("PADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    story.append(inc_tbl)

    key_insights = insights.get("key_insights") or []
    if key_insights:
        story.append(Paragraph("3. Key Financial & Advisory Findings", sec_style))
        for item in key_insights[:10]:
            story.append(
                Paragraph(
                    f"<b>{escape(str(item.get('title') or item.get('category') or 'Insight'))}:</b> "
                    f"{escape(str(item.get('detail') or item.get('summary') or item.get('narrative') or ''))}",
                    cell_style,
                )
            )
            story.append(Spacer(1, 3))

    talking_points = insights.get("ca_talking_points") or []
    if talking_points:
        story.append(Paragraph("4. CA Client Review Talking Points", sec_style))
        for pt in talking_points:
            story.append(Paragraph(f"- {escape(str(pt))}", cell_style))
            story.append(Spacer(1, 2))

    doc.build(story, onFirstPage=_on_page, onLaterPages=_on_page)
    return buf.getvalue()


def _persist_annual_insights_artifacts(
    *,
    db: Session,
    firm_id: str,
    client_id: str,
    case_id: Optional[str],
    actor_label: str,
) -> Dict[str, Any]:
    insights = FinancialInsightsAgent.generate_client_insights(
        db, firm_id=firm_id, client_id=client_id, case_id=case_id
    )
    resolved_tc = CanonicalTaxCaseService.resolve_tax_case(
        db=db, firm_id=firm_id, client_id=client_id, case_id=case_id
    )
    eff_case_id = resolved_tc.id if resolved_tc else insights.get("case_id") or case_id
    ay = str(insights.get("assessment_year") or "2026-27").replace("AY ", "").strip()
    ay_slug = ay.replace("-", "_")

    repo = TaxpayerRepository(db)
    client_row = repo.get_client_by_id(client_id, firm_id=firm_id)
    is_synth = bool(getattr(client_row, "is_synthetic_demo", False)) or str(insights.get("pan") or "").upper().startswith("ZZZ")
    customer_name = getattr(client_row, "name", None) or insights.get("client_name") or "Taxpayer"

    json_bytes = json_dumps_strict(insights).encode("utf-8")
    json_sha = hashlib.sha256(json_bytes).hexdigest()
    json_art = repo.get_latest_generated_artifact(
        firm_id=firm_id, client_id=client_id, artifact_type="ANNUAL_INSIGHTS_JSON", case_id=eff_case_id
    )
    if not (json_art and json_art.sha256 == json_sha and os.path.exists(json_art.storage_path)):
        j_ver = _next_artifact_version(repo, firm_id=firm_id, client_id=client_id, case_id=eff_case_id, artifact_type="ANNUAL_INSIGHTS_JSON")
        j_info = PrivateStorageService.save_stage_artifact(
            data=json_bytes,
            firm_id=firm_id,
            client_id=client_id,
            case_id=eff_case_id,
            stage_folder="08_financial_insights",
            filename=f"Annual_Financial_Insights_{client_id}_AY_{ay_slug}_v{j_ver}.json",
            assessment_year=ay,
            customer_name=customer_name,
            db=db,
        )
        json_art = repo.register_generated_artifact(
            firm_id=firm_id,
            client_id=client_id,
            case_id=eff_case_id,
            artifact_type="ANNUAL_INSIGHTS_JSON",
            stage_folder=j_info["stage_folder"],
            filename=j_info["filename"],
            storage_path=j_info["storage_path"],
            sha256=j_info["sha256"],
            size_bytes=j_info["size_bytes"],
            created_by=actor_label,
            allow_new_reviewed_version=True,
        )

    pdf_bytes = _build_annual_insights_pdf_bytes(insights, is_synthetic_demo=is_synth)
    # Reuse latest PDF if matching JSON snapshot version was already built unless Insights changed
    pdf_art = repo.get_latest_generated_artifact(
        firm_id=firm_id, client_id=client_id, artifact_type="ANNUAL_INSIGHTS_PDF", case_id=eff_case_id
    )
    pdf_sha = hashlib.sha256(pdf_bytes).hexdigest()
    if not (pdf_art and pdf_art.sha256 == pdf_sha and os.path.exists(pdf_art.storage_path)):
        p_ver = _next_artifact_version(repo, firm_id=firm_id, client_id=client_id, case_id=eff_case_id, artifact_type="ANNUAL_INSIGHTS_PDF")
        p_info = PrivateStorageService.save_stage_artifact(
            data=pdf_bytes,
            firm_id=firm_id,
            client_id=client_id,
            case_id=eff_case_id,
            stage_folder="08_financial_insights",
            filename=f"Annual_Financial_Insights_{client_id}_AY_{ay_slug}_v{p_ver}.pdf",
            assessment_year=ay,
            customer_name=customer_name,
            db=db,
        )
        pdf_art = repo.register_generated_artifact(
            firm_id=firm_id,
            client_id=client_id,
            case_id=eff_case_id,
            artifact_type="ANNUAL_INSIGHTS_PDF",
            stage_folder=p_info["stage_folder"],
            filename=p_info["filename"],
            storage_path=p_info["storage_path"],
            sha256=p_info["sha256"],
            size_bytes=p_info["size_bytes"],
            created_by=actor_label,
            allow_new_reviewed_version=True,
        )

    return {"insights": insights, "json_artifact": json_art, "pdf_artifact": pdf_art}


@router.get("/client/{client_id}")
def get_client_financial_insights(
    client_id: str,
    case_id: Optional[str] = Query(None, description="Optional tax case ID"),
    actor: ActorContext = Depends(require_authenticated_actor),
    db: Session = Depends(get_db),
):
    """Runs the Python Financial Insights Agent over real local DB records for an authorized client."""
    client = resolve_authorized_client(
        db=db,
        actor=actor,
        client_id=client_id,
        case_id=case_id,
        require_ca_role=False,
    )
    if not client:
        raise HTTPException(status_code=404, detail=f"Client '{client_id}' not found.")

    try:
        return FinancialInsightsAgent.generate_client_insights(
            db,
            firm_id=actor.firm_id,
            client_id=client.id,
            case_id=case_id,
        )
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))


@router.get("/client/{client_id}/report-json")
def download_client_insights_json(
    client_id: str,
    case_id: Optional[str] = Query(None),
    actor: ActorContext = Depends(require_authenticated_actor),
    db: Session = Depends(get_db),
):
    """Generates/persists and downloads Annual Financial Insights JSON from `08_financial_insights/`."""
    client = resolve_authorized_client(
        db=db, actor=actor, client_id=client_id, case_id=case_id, require_ca_role=False
    )
    if not client:
        raise HTTPException(status_code=404, detail=f"Client '{client_id}' not found.")

    res = _persist_annual_insights_artifacts(
        db=db,
        firm_id=actor.firm_id,
        client_id=client.id,
        case_id=case_id,
        actor_label=f"{actor.actor_name} ({actor.role})",
    )
    art = res["json_artifact"]
    try:
        raw_bytes = PrivateStorageService.read_private_file(
            storage_path=art.storage_path, expected_sha256=art.sha256, is_encrypted=False
        )
    except StorageIntegrityError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail)
    clean_name = sanitize_filename(art.filename)
    return Response(
        content=raw_bytes,
        media_type="application/json",
        headers={
            "Content-Disposition": f'attachment; filename="{clean_name}"',
            "X-Content-Type-Options": "nosniff",
            "X-Artifact-ID": art.id,
            "X-Artifact-SHA256": art.sha256,
            "Cache-Control": "no-store, private",
        },
    )


@router.get("/client/{client_id}/report-pdf")
def download_client_insights_pdf(
    client_id: str,
    case_id: Optional[str] = Query(None),
    actor: ActorContext = Depends(require_authenticated_actor),
    db: Session = Depends(get_db),
):
    """Generates/persists and downloads Annual Financial Insights PDF from `08_financial_insights/`."""
    client = resolve_authorized_client(
        db=db, actor=actor, client_id=client_id, case_id=case_id, require_ca_role=False
    )
    if not client:
        raise HTTPException(status_code=404, detail=f"Client '{client_id}' not found.")

    res = _persist_annual_insights_artifacts(
        db=db,
        firm_id=actor.firm_id,
        client_id=client.id,
        case_id=case_id,
        actor_label=f"{actor.actor_name} ({actor.role})",
    )
    art = res["pdf_artifact"]
    try:
        raw_bytes = PrivateStorageService.read_private_file(
            storage_path=art.storage_path, expected_sha256=art.sha256, is_encrypted=False
        )
    except StorageIntegrityError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail)
    clean_name = sanitize_filename(art.filename)
    return Response(
        content=raw_bytes,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="{clean_name}"',
            "X-Content-Type-Options": "nosniff",
            "X-Artifact-ID": art.id,
            "X-Artifact-SHA256": art.sha256,
            "Cache-Control": "no-store, private",
        },
    )
