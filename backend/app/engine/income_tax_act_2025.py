"""
Separate Versioned Statutory Framework: Income-tax Act, 2025 (Tax Year 2026-27, effective 01 April 2026)

Strict Regulatory Isolation Guarantees:
1. NEVER overwrites or mutates Income-tax Act, 1961 rules (AY 2024-25, AY 2025-26, AY 2026-27).
2. Does NOT invent unnotified ITR return form schemas or CBDT JSON schemas for Tax Year 2026-27.
3. Supports statutory section cross-mapping and Tax Year 2026-27 advance-tax / liability estimation
   under Sections 19, 156, 196, 198, 200, 202, 206, 35(e), and 123 of the Income-tax Act, 2025,
   while keeping portal return filing / official schema validation strictly BLOCKED until CBDT
   notifies official Tax Year 2026-27 return forms & JSON schemas.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from ..models.tax_models import IncomeHeadDetails
from ..registry.statutory_versions import STATUTORY_VERSIONS


INCOME_TAX_ACT_2025_SECTION_MAP: Dict[str, Dict[str, str]] = {
    "new_regime_slabs": {"act_1961": "Section 115BAC", "act_2025": "Section 202", "subject": "Default concessional individual/HUF tax slabs (Tax Year 2026-27)"},
    "salary_standard_deduction": {"act_1961": "Section 16(ia)", "act_2025": "Section 19", "subject": "Standard deduction from salary / pension (Rs 75,000 under Sec 202)"},
    "rebate_resident": {"act_1961": "Section 87A", "act_2025": "Section 156", "subject": "Tax rebate for resident individuals (up to Rs 12,00,000 normal TI, max Rs 60,000)"},
    "stcg_111a": {"act_1961": "Section 111A", "act_2025": "Section 196", "subject": "Short-term capital gains on STT-paid equity/units (20%)"},
    "ltcg_112a": {"act_1961": "Section 112A", "act_2025": "Section 198", "subject": "Long-term capital gains on STT-paid equity/units above Rs 1,25,000 (12.5%)"},
    "chapter_via_80c": {"act_1961": "Section 80C", "act_2025": "Section 123", "subject": "Specified savings/investment deductions (Alternate/Old Regime only)"},
    "firm_remuneration_interest": {"act_1961": "Section 40(b)", "act_2025": "Section 35(e)", "subject": "Partnership firm partner interest (12%) & tiered working partner remuneration"},
    "domestic_company_22pct": {"act_1961": "Section 115BAA", "act_2025": "Section 200", "subject": "Concessional 22% domestic company tax regime (+ 10% surcharge + 4% cess)"},
    "mat_companies": {"act_1961": "Section 115JB", "act_2025": "Section 206", "subject": "Minimum Alternate Tax (15% of adjusted book profit) for non-200 companies"},
    "tax_year_definition": {"act_1961": "Sections 3 & 2(9) (PY/AY)", "act_2025": "Section 3 (Tax Year)", "subject": "Unified Tax Year 2026-27 (01 Apr 2026 - 31 Mar 2027)"},
}


SECTION_202_NEW_REGIME_SLABS: List[Dict[str, Any]] = [
    {"min": 0, "max": 400000, "rate": 0.0},
    {"min": 400000, "max": 800000, "rate": 0.05},
    {"min": 800000, "max": 1200000, "rate": 0.10},
    {"min": 1200000, "max": 1600000, "rate": 0.15},
    {"min": 1600000, "max": 2000000, "rate": 0.20},
    {"min": 2000000, "max": 2400000, "rate": 0.25},
    {"min": 2400000, "max": float("inf"), "rate": 0.30},
]


class IncomeTaxAct2025Engine:
    """Isolated statutory computation & planning engine for Tax Year 2026-27 (Income-tax Act, 2025)."""

    VERSION_ID = "2025_TY2026_27"
    GOVERNING_LAW = "Income-tax Act, 2025"
    EFFECTIVE_DATE = "2026-04-01"
    OFFICIAL_RETURN_SCHEMAS_RELEASED = False

    @classmethod
    def get_framework_status(cls) -> Dict[str, Any]:
        st = STATUTORY_VERSIONS["TY 2026-27"]
        return {
            "statutory_version_id": cls.VERSION_ID,
            "period_type": st.period_type,
            "period_label": st.period_label,
            "governing_law": cls.GOVERNING_LAW,
            "effective_date": cls.EFFECTIVE_DATE,
            "advance_tax_planning_engine_available": True,
            "official_return_schemas_released": cls.OFFICIAL_RETURN_SCHEMAS_RELEASED,
            "portal_json_filing_blocked": True,
            "blocker_reason": (
                "Official Tax Year 2026-27 ITR forms and CBDT JSON schemas under Income-tax Act, 2025 "
                "await formal government release; advance-tax estimation under Sections 19, 156, 196, 198, "
                "200, and 202 is strictly isolated from Income-tax Act, 1961 returns."
            ),
            "section_cross_reference": INCOME_TAX_ACT_2025_SECTION_MAP,
        }

    @classmethod
    def compute_tax_year_2026_27_individual_sec202(
        cls,
        *,
        income: IncomeHeadDetails,
        tax_year: str = "TY 2026-27",
        employer_nps_80ccd2: float = 0.0,
        prepaid_tax: float = 0.0,
    ) -> Dict[str, Any]:
        """Computes Tax Year 2026-27 individual tax under Income-tax Act, 2025 Sec 202 + Sec 19 + Sec 156."""
        from .tax_calculator import TaxCalculator
        vda_res = TaxCalculator.evaluate_vda_115bbh(income)
        gross = round(
            max(0.0, income.income_salaries)
            + float(income.income_house_property or 0.0)
            + float(income.income_pgbp or 0.0)
            + max(0.0, float(income.total_capital_gains or 0.0))
            + max(0.0, float(income.total_other_sources or 0.0))
            + vda_res["taxable_vda_income"],
            2,
        )
        std_ded = min(max(0.0, income.income_salaries), 75000.0) if income.income_salaries > 0 else 0.0
        nps_ded = min(max(0.0, employer_nps_80ccd2), round(max(0.0, income.salary_basic_plus_da or income.income_salaries) * 0.14, 2)) if income.income_salaries > 0 else 0.0
        total_ded = round(std_ded + nps_ded, 2)
        taxable_income = TaxCalculator._round_sec_288b(max(0.0, gross - total_ded))

        spec_cg_tot = round(max(0.0, income.stcg_111a) + max(0.0, income.ltcg_112a) + max(0.0, income.ltcg_112), 2)
        spec_cg_tax = round(
            max(0.0, income.stcg_111a) * 0.20
            + max(0.0, max(0.0, income.ltcg_112a) - 125000.0) * 0.125
            + max(0.0, income.ltcg_112) * 0.125,
            2,
        )
        spec_all_tot = round(spec_cg_tot + vda_res["taxable_vda_income"], 2)
        spec_all_tax = round(spec_cg_tax + vda_res["vda_tax_115bbh_30pct"], 2)
        normal_ti = max(0.0, taxable_income - spec_all_tot)

        slab_tax, slab_trace = TaxCalculator.calculate_basic_tax_slabs_with_trace(normal_ti, SECTION_202_NEW_REGIME_SLABS)

        # Sec 156 rebate up to Rs 12,00,000 normal income (max Rs 60,000, marginal relief at Rs 12L boundary)
        rebate_156 = 0.0
        if taxable_income <= 1200000.0:
            rebate_156 = min(slab_tax, 60000.0)
        else:
            excess = taxable_income - 1200000.0
            if slab_tax > excess:
                rebate_156 = round(max(0.0, slab_tax - excess), 2)

        tax_after_rebate = round(max(0.0, slab_tax - rebate_156) + spec_all_tax, 2)
        cess = round(tax_after_rebate * 0.04, 2)
        tot_liab = round(tax_after_rebate + cess)
        net_pay = TaxCalculator._round_sec_288b(tot_liab - prepaid_tax)

        return {
            "statutory_version_id": cls.VERSION_ID,
            "governing_law": cls.GOVERNING_LAW,
            "tax_year": tax_year,
            "effective_date": cls.EFFECTIVE_DATE,
            "applied_sections": ["Sec 202 (Slabs)", "Sec 19 (Std Ded Rs 75k)", "Sec 156 (Rebate)", "Sec 196/198 (CG)"],
            "gross_total_income": gross,
            "total_deductions": total_ded,
            "total_taxable_income": taxable_income,
            "slab_tax": slab_tax,
            "special_rate_tax": spec_all_tax,
            "rebate_sec_156": rebate_156,
            "tax_after_rebate": tax_after_rebate,
            "health_and_education_cess": cess,
            "total_tax_liability": float(tot_liab),
            "prepaid_tax": prepaid_tax,
            "net_tax_payable_or_refund": float(net_pay),
            "slab_trace": slab_trace,
            "official_return_schemas_released": False,
            "portal_filing_blocked": True,
            "note": "Tax Year 2026-27 computation under Income-tax Act, 2025 for advance-tax estimation only; portal ITR JSON filing remains blocked until official CBDT schemas are released.",
        }

    @classmethod
    def compute_tax_year_2026_27_corporate_sec200(
        cls,
        *,
        taxable_profit: float,
        book_profit_sec206: Optional[float] = None,
        regime: str = "SEC_200_CONCESSIONAL",
    ) -> Dict[str, Any]:
        """Tax Year 2026-27 corporate tax under Income-tax Act, 2025 Sec 200 (22%) / Sec 206 MAT (15%)."""
        ti = max(0.0, round(float(taxable_profit or 0.0), 2))
        if regime == "SEC_200_CONCESSIONAL":
            basic = round(ti * 0.22, 2)
            sur = round(basic * 0.10, 2)
            cess = round((basic + sur) * 0.04, 2)
            tot = round(basic + sur + cess)
            return {
                "statutory_version_id": cls.VERSION_ID,
                "section": "Section 200 (Income-tax Act, 2025)",
                "taxable_profit": ti,
                "basic_tax_22pct": basic,
                "surcharge_10pct": sur,
                "cess_4pct": cess,
                "total_tax_liability": float(tot),
                "mat_sec_206_waived": True,
                "official_return_schemas_released": False,
                "portal_filing_blocked": True,
            }
        basic = round(ti * 0.25, 2)
        sur = round(basic * 0.07, 2) if ti > 10000000.0 else 0.0
        cess = round((basic + sur) * 0.04, 2)
        normal_tot = round(basic + sur + cess)
        bp = max(0.0, float(book_profit_sec206 or 0.0))
        mat_b = round(bp * 0.15, 2)
        mat_s = round(mat_b * 0.07, 2) if bp > 10000000.0 else 0.0
        mat_tot = round((mat_b + mat_s) * 1.04)
        return {
            "statutory_version_id": cls.VERSION_ID,
            "section": "Standard Domestic + Section 206 MAT (Income-tax Act, 2025)",
            "normal_tax": float(normal_tot),
            "mat_sec_206_tax": float(mat_tot),
            "total_tax_liability": float(max(normal_tot, mat_tot)),
            "official_return_schemas_released": False,
            "portal_filing_blocked": True,
        }
