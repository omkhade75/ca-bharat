"""
Version-Controlled Statutory Direct Tax Rule Sets by Assessment Year / Tax Year.

Strictly distinguishes:
- Income-tax Act, 1961 periods (`ASSESSMENT_YEAR`: AY 2024-25, AY 2025-26, AY 2026-27)
- Income-tax Act, 2025 period (`TAX_YEAR`: Tax Year 2026-27 effective 01 April 2026)

Tax Year 2026-27 MUST NEVER silently reuse Income-tax Act, 1961 schemas, tax slabs, or ITR eligibility rules.
"""

from __future__ import annotations

import re
from typing import Any, Dict, List, Optional
from pydantic import BaseModel


class UnsupportedStatutoryPeriodError(ValueError):
    """Raised when an operation attempts to run 1961-Act schemas/rules against an unsupported period such as Tax Year 2026-27."""


class StatutoryVersionRuleSet(BaseModel):
    statutory_version_id: str
    period_type: str  # ASSESSMENT_YEAR | TAX_YEAR
    assessment_year: str
    financial_year: str
    period_label: str
    governing_law: str
    finance_act: str
    source: str
    effective_date: str  # YYYY-MM-DD
    rules_engine_supported: bool = True
    schemas_supported: bool = True
    unsupported_reason: Optional[str] = None
    new_regime_standard_deduction: float = 0.0
    old_regime_standard_deduction: float = 0.0
    rebate_87a_new_threshold: float = 0.0
    rebate_87a_new_max: float = 0.0
    rebate_87a_old_threshold: float = 0.0
    rebate_87a_old_max: float = 0.0
    cess_rate: float = 0.04
    max_80c_limit: float = 150000.0
    max_80ccd_1b_limit: float = 50000.0
    max_80d_limit: float = 75000.0
    max_80tta_limit: float = 10000.0
    new_regime_slabs: List[Dict[str, Any]] = []
    old_regime_slabs: List[Dict[str, Any]] = []
    itr1_income_ceiling: float = 5000000.0
    sec_44ad_turnover_limit: float = 30000000.0
    sec_44ada_receipts_limit: float = 7500000.0


_OLD_REGIME_SLABS = [
    {"min": 0, "max": 250000, "rate": 0.0},
    {"min": 250000, "max": 500000, "rate": 0.05},
    {"min": 500000, "max": 1000000, "rate": 0.20},
    {"min": 1000000, "max": float("inf"), "rate": 0.30},
]

_OLD_REGIME_SLABS_SENIOR = [
    {"min": 0, "max": 300000, "rate": 0.0},
    {"min": 300000, "max": 500000, "rate": 0.05},
    {"min": 500000, "max": 1000000, "rate": 0.20},
    {"min": 1000000, "max": float("inf"), "rate": 0.30},
]

_OLD_REGIME_SLABS_SUPER_SENIOR = [
    {"min": 0, "max": 500000, "rate": 0.0},
    {"min": 500000, "max": 1000000, "rate": 0.20},
    {"min": 1000000, "max": float("inf"), "rate": 0.30},
]

STATUTORY_VERSIONS: Dict[str, StatutoryVersionRuleSet] = {
    "2024-25": StatutoryVersionRuleSet(
        statutory_version_id="1961_AY2024_25",
        period_type="ASSESSMENT_YEAR",
        assessment_year="2024-25",
        financial_year="FY 2023-24",
        period_label="AY 2024-25 (FY 2023-24 — Income-tax Act, 1961)",
        governing_law="Income-tax Act, 1961",
        finance_act="Finance Act, 2023",
        source="Income-tax Act, 1961 as amended by Finance Act, 2023; CBDT AY 2024-25 ITR-1..ITR-4 Draft-04 Schemas",
        effective_date="2024-04-01",
        rules_engine_supported=True,
        schemas_supported=True,
        new_regime_standard_deduction=50000.0,
        old_regime_standard_deduction=50000.0,
        rebate_87a_new_threshold=700000.0,
        rebate_87a_new_max=25000.0,
        rebate_87a_old_threshold=500000.0,
        rebate_87a_old_max=12500.0,
        new_regime_slabs=[
            {"min": 0, "max": 300000, "rate": 0.0},
            {"min": 300000, "max": 600000, "rate": 0.05},
            {"min": 600000, "max": 900000, "rate": 0.10},
            {"min": 900000, "max": 1200000, "rate": 0.15},
            {"min": 1200000, "max": 1500000, "rate": 0.20},
            {"min": 1500000, "max": float("inf"), "rate": 0.30},
        ],
        old_regime_slabs=_OLD_REGIME_SLABS,
    ),
    "2025-26": StatutoryVersionRuleSet(
        statutory_version_id="1961_AY2025_26",
        period_type="ASSESSMENT_YEAR",
        assessment_year="2025-26",
        financial_year="FY 2024-25",
        period_label="AY 2025-26 (FY 2024-25 — Income-tax Act, 1961)",
        governing_law="Income-tax Act, 1961",
        finance_act="Finance (No. 2) Act, 2024",
        source="Income-tax Act, 1961 as amended by Finance (No. 2) Act, 2024; CBDT AY 2025-26 ITR-1..ITR-4 Draft-04 Schemas & Rules",
        effective_date="2025-04-01",
        rules_engine_supported=True,
        schemas_supported=True,
        new_regime_standard_deduction=75000.0,
        old_regime_standard_deduction=50000.0,
        rebate_87a_new_threshold=700000.0,
        rebate_87a_new_max=25000.0,
        rebate_87a_old_threshold=500000.0,
        rebate_87a_old_max=12500.0,
        new_regime_slabs=[
            {"min": 0, "max": 300000, "rate": 0.0},
            {"min": 300000, "max": 700000, "rate": 0.05},
            {"min": 700000, "max": 1000000, "rate": 0.10},
            {"min": 1000000, "max": 1200000, "rate": 0.15},
            {"min": 1200000, "max": 1500000, "rate": 0.20},
            {"min": 1500000, "max": float("inf"), "rate": 0.30},
        ],
        old_regime_slabs=_OLD_REGIME_SLABS,
    ),
    "2026-27": StatutoryVersionRuleSet(
        statutory_version_id="1961_AY2026_27",
        period_type="ASSESSMENT_YEAR",
        assessment_year="2026-27",
        financial_year="FY 2025-26",
        period_label="AY 2026-27 (FY 2025-26 — Income-tax Act, 1961)",
        governing_law="Income-tax Act, 1961",
        finance_act="Finance Act, 2025",
        source="Income-tax Act, 1961 as amended by Finance Act, 2025; CBDT AY 2026-27 ITR-1..ITR-4 Draft-04 Schemas (V1.1/V1.2) & Validation Rules V1.0",
        effective_date="2026-04-01",
        rules_engine_supported=True,
        schemas_supported=True,
        new_regime_standard_deduction=75000.0,
        old_regime_standard_deduction=50000.0,
        rebate_87a_new_threshold=1200000.0,
        rebate_87a_new_max=60000.0,
        rebate_87a_old_threshold=500000.0,
        rebate_87a_old_max=12500.0,
        new_regime_slabs=[
            {"min": 0, "max": 400000, "rate": 0.0},
            {"min": 400000, "max": 800000, "rate": 0.05},
            {"min": 800000, "max": 1200000, "rate": 0.10},
            {"min": 1200000, "max": 1600000, "rate": 0.15},
            {"min": 1600000, "max": 2000000, "rate": 0.20},
            {"min": 2000000, "max": 2400000, "rate": 0.25},
            {"min": 2400000, "max": float("inf"), "rate": 0.30},
        ],
        old_regime_slabs=_OLD_REGIME_SLABS,
    ),
    "TY 2026-27": StatutoryVersionRuleSet(
        statutory_version_id="2025_TY2026_27",
        period_type="TAX_YEAR",
        assessment_year="TY 2026-27",
        financial_year="Tax Year 2026-27 (01 Apr 2026 - 31 Mar 2027)",
        period_label="Tax Year 2026-27 (Income-tax Act, 2025 — Separate Regime Effective 01 Apr 2026)",
        governing_law="Income-tax Act, 2025",
        finance_act="Income-tax Act, 2025 & Finance Act, 2026",
        source="Income-tax Act, 2025 (effective 01 April 2026) and Income-tax Rules, 2026; dedicated return forms/schemas not yet integrated",
        effective_date="2026-04-01",
        rules_engine_supported=False,
        schemas_supported=False,
        unsupported_reason=(
            "Tax Year 2026-27 falls under the Income-tax Act, 2025 (effective 01 April 2026) and MUST NOT reuse "
            "Income-tax Act, 1961 AY 2026-27 schemas, validation rules, or tax calculation tables. Support awaits "
            "dedicated Income-tax Act, 2025 schemas and statutory rule integration."
        ),
        new_regime_slabs=[],
        old_regime_slabs=[],
    ),
}

_VERSION_BY_ID: Dict[str, StatutoryVersionRuleSet] = {
    v.statutory_version_id: v for v in STATUTORY_VERSIONS.values()
}


def normalize_assessment_year(
    ay: str | None,
    *,
    period_type: str | None = None,
    statutory_version_id: str | None = None,
) -> str:
    if statutory_version_id and statutory_version_id in _VERSION_BY_ID:
        return _VERSION_BY_ID[statutory_version_id].assessment_year

    raw = str(ay or "2025-26").upper().strip()
    pt = str(period_type or "").upper().strip()

    # Explicitly distinguish Tax Year 2026-27 (Income-tax Act, 2025) from AY 2026-27 (Income-tax Act, 1961)
    if pt == "TAX_YEAR" or raw.startswith("TAX YEAR") or raw.startswith("TY") or "2025_TY" in raw:
        m = re.search(r"(20\d{2})\s*[-/]\s*(\d{2})", raw)
        yr_str = f"{m.group(1)}-{m.group(2)}" if m else "2026-27"
        key = f"TY {yr_str}"
        if key in STATUTORY_VERSIONS:
            return key
        return key

    cleaned = raw.replace("ASSESSMENT YEAR", "").replace("AY", "").replace("FY", "").strip()
    if cleaned in STATUTORY_VERSIONS:
        return cleaned
    return "2025-26"


def get_statutory_version(
    ay: str | None = None,
    *,
    period_type: str | None = None,
    statutory_version_id: str | None = None,
) -> StatutoryVersionRuleSet:
    if statutory_version_id and statutory_version_id in _VERSION_BY_ID:
        return _VERSION_BY_ID[statutory_version_id]
    norm = normalize_assessment_year(ay, period_type=period_type, statutory_version_id=statutory_version_id)
    if norm in STATUTORY_VERSIONS:
        return STATUTORY_VERSIONS[norm]
    if norm.startswith("TY "):
        raise UnsupportedStatutoryPeriodError(
            f"Tax Year '{norm}' (Income-tax Act, 2025) is not yet integrated and cannot fall back to Income-tax Act, 1961 rule sets."
        )
    return STATUTORY_VERSIONS["2025-26"]


def assert_statutory_period_supported(
    ay: str | None = None,
    *,
    period_type: str | None = None,
    statutory_version_id: str | None = None,
    require_schemas: bool = False,
) -> StatutoryVersionRuleSet:
    """Fails closed if caller targets Tax Year 2026-27 or any unsupported Income-tax Act, 2025 period."""
    law = get_statutory_version(ay, period_type=period_type, statutory_version_id=statutory_version_id)
    if not law.rules_engine_supported or (require_schemas and not law.schemas_supported) or law.period_type == "TAX_YEAR":
        raise UnsupportedStatutoryPeriodError(
            law.unsupported_reason
            or f"Statutory period '{law.period_label}' ({law.governing_law}, effective {law.effective_date}) is not supported for 1961-Act calculation/schema reuse."
        )
    return law


def list_supported_statutory_versions() -> List[Dict[str, Any]]:
    return [
        {
            "statutory_version_id": v.statutory_version_id,
            "period_type": v.period_type,
            "assessment_year": v.assessment_year,
            "financial_year": v.financial_year,
            "period_label": v.period_label,
            "governing_law": v.governing_law,
            "finance_act": v.finance_act,
            "source": v.source,
            "effective_date": v.effective_date,
            "rules_engine_supported": v.rules_engine_supported,
            "schemas_supported": v.schemas_supported,
            "unsupported_reason": v.unsupported_reason,
            "new_regime_standard_deduction": v.new_regime_standard_deduction,
            "rebate_87a_new_threshold": v.rebate_87a_new_threshold,
        }
        for v in STATUTORY_VERSIONS.values()
    ]


def resolve_taxpayer_age(dob_or_doi: Optional[str], assessment_year: str) -> Optional[int]:
    """Resolves taxpayer age in completed years at end of FY for senior/super-senior Old Regime slab routing."""
    if not dob_or_doi:
        return None
    from datetime import date

    raw = str(dob_or_doi).strip()
    dob_dt: Optional[date] = None
    for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y", "%d %b %Y", "%d-%b-%Y"):
        try:
            from datetime import datetime
            dob_dt = datetime.strptime(raw[:11].strip(), fmt).date()
            break
        except ValueError:
            continue
    if dob_dt is None:
        return None

    norm_ay = normalize_assessment_year(assessment_year)
    m = re.match(r"^(?:TY\s+)?(20\d{2})", norm_ay)
    fy_end_year = int(m.group(1)) if m else 2026
    # Seniority threshold under Income-tax Act counts age attained on or before March 31 of the PY (or April 1 CBDT Circular 28/2016)
    ref_date = date(fy_end_year, 4, 1)
    age = ref_date.year - dob_dt.year - ((ref_date.month, ref_date.day) < (dob_dt.month, dob_dt.day))
    return age if 0 <= age <= 125 else None


def get_old_regime_slabs_for_age(age: Optional[int]) -> tuple[List[Dict[str, Any]], str]:
    if age is not None and age >= 80:
        return _OLD_REGIME_SLABS_SUPER_SENIOR, "SUPER_SENIOR_80_PLUS"
    if age is not None and age >= 60:
        return _OLD_REGIME_SLABS_SENIOR, "SENIOR_CITIZEN_60_79"
    return _OLD_REGIME_SLABS, "GENERAL_BELOW_60"
