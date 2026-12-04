"""
Engine 2 Financial Insights Agent API Routes
Exposes real, local-DB-derived personal finance intelligence, deduction headroom,
advance tax schedules, LTCG harvesting, and cash optimization insights.
"""

from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from ..db.session import get_db
from ..engine.insights_agent import FinancialInsightsAgent
from ..services.tenant_resolver import resolve_authorized_client
from .auth_context import ActorContext, require_authenticated_actor

router = APIRouter(prefix="/api/insights", tags=["Financial Insights Agent (Engine 2)"])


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
