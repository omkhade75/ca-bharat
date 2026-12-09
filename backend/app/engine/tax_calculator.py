"""
Deterministic Direct Tax Calculator & Regime Optimizer
Governed by Finance Act, 2024 and Income-tax Act, 1961
Handles AY 2025-26 & AY 2024-25, Section 115BAC, Surcharge, Rebate 87A, Section 44ADA
Zero-LLM Mathematical Engine
"""

from datetime import date, datetime
from decimal import Decimal, ROUND_HALF_UP
import math
from typing import Dict, Any, List, Optional, Tuple
from ..config import settings
from ..registry.statutory_versions import (
    UnsupportedStatutoryPeriodError,
    assert_statutory_period_supported,
    get_old_regime_slabs_for_age,
    get_statutory_version,
    normalize_assessment_year,
    resolve_taxpayer_age,
)
from ..models.tax_models import (
    IncomeHeadDetails,
    DeductionsDetail,
    TaxComputationResult,
    RegimeComparisonResult,
    TaxRegimeEnum,
)

class TaxCalculator:
    """Deterministic statutory direct tax calculation engine."""

    @staticmethod
    def _round_sec_288b(amount: float) -> float:
        """Section 288B rounding to the nearest multiple of ₹10 (half-up magnitude)."""
        dec = Decimal(str(amount))
        sign = -1 if dec < 0 else 1
        rounded_abs = (abs(dec) / Decimal("10")).quantize(Decimal("1"), rounding=ROUND_HALF_UP) * Decimal("10")
        out = float(rounded_abs * sign)
        return 0.0 if out == 0 else out

    @staticmethod
    def calculate_basic_tax_slabs_with_trace(income: float, slabs: list) -> tuple[float, List[Dict[str, Any]]]:
        """Calculates slab-based tax and emits deterministic slab-by-slab trace."""
        if income <= 0:
            return 0.0, []
        tax = 0.0
        trace: List[Dict[str, Any]] = []
        for slab in slabs:
            s_min = slab["min"]
            s_max = slab["max"]
            rate = slab["rate"]
            if income > s_min:
                upper = min(income, s_max)
                taxable_in_slab = round(upper - s_min, 2)
                slab_tax = round(taxable_in_slab * rate, 2)
                tax += slab_tax
                trace.append(
                    {
                        "slab_min": s_min,
                        "slab_max": None if s_max == float("inf") else s_max,
                        "rate": rate,
                        "taxable_amount": taxable_in_slab,
                        "tax_amount": slab_tax,
                    }
                )
            else:
                break
        return round(tax, 2), trace

    @staticmethod
    def _calculate_surcharge_with_marginal_relief(
        taxable_income: float,
        tax_after_rebate: float,
        slabs: list,
        surcharge_slabs: list,
        special_cg_tax: float = 0.0,
        slab_tax_income: Optional[float] = None,
        capped_15pct_slab_tax: float = 0.0,
    ) -> float:
        """
        Computes surcharge at 50L / 1Cr / 2Cr / 5Cr thresholds with statutory Marginal Relief:
        Tax + Surcharge at income (T + delta) cannot exceed (Tax + Surcharge at T) + delta.
        Statutory Finance Act proviso caps surcharge at 15% for Sec 111A/112A/112 CG and Dividend income.
        """
        if taxable_income <= 5000000.0 or tax_after_rebate <= 0:
            return 0.0
        active_slab = None
        prev_rate = 0.0
        for s_slab in surcharge_slabs:
            if taxable_income > s_slab["min"]:
                if active_slab is not None:
                    prev_rate = active_slab["rate"]
                active_slab = s_slab
        if not active_slab:
            return 0.0
        capped_tax_total = min(tax_after_rebate, max(0.0, special_cg_tax + capped_15pct_slab_tax))
        uncapped_slab_tax = max(0.0, tax_after_rebate - capped_tax_total)
        eff_cap_rate = min(active_slab["rate"], 0.15)
        eff_prev_cap_rate = min(prev_rate, 0.15)
        raw_surcharge = round(uncapped_slab_tax * active_slab["rate"] + capped_tax_total * eff_cap_rate, 2)
        threshold = float(active_slab["min"])
        if slab_tax_income is None:
            t_slab, _ = TaxCalculator.calculate_basic_tax_slabs_with_trace(threshold, slabs)
            uncapped_t = max(0.0, t_slab - capped_15pct_slab_tax)
            total_at_t = round(uncapped_t * (1.0 + prev_rate) + capped_tax_total * (1.0 + eff_prev_cap_rate), 2)
        else:
            adj = max(0.0, slab_tax_income - (taxable_income - threshold))
            t_slab, _ = TaxCalculator.calculate_basic_tax_slabs_with_trace(adj, slabs)
            cap_slab_at_t = min(t_slab, capped_15pct_slab_tax)
            uncapped_t = max(0.0, t_slab - cap_slab_at_t)
            total_at_t = round(uncapped_t * (1.0 + prev_rate) + (special_cg_tax + cap_slab_at_t) * (1.0 + eff_prev_cap_rate), 2)
        max_allowed_tax_plus_sur = total_at_t + (taxable_income - threshold)
        if tax_after_rebate + raw_surcharge > max_allowed_tax_plus_sur:
            return round(max(0.0, max_allowed_tax_plus_sur - tax_after_rebate), 2)
        return raw_surcharge

    @staticmethod
    def _compute_dividend_capped_tax(
        slab_taxable_income: float,
        slab_tax: float,
        dividend_income: float,
        slabs: list,
    ) -> float:
        """Computes marginal slab tax attributable to dividend income (capped at 15% surcharge)."""
        if dividend_income <= 0 or slab_taxable_income <= 0 or slab_tax <= 0:
            return 0.0
        div_part = min(float(dividend_income), slab_taxable_income)
        non_div_income = max(0.0, slab_taxable_income - div_part)
        non_div_tax, _ = TaxCalculator.calculate_basic_tax_slabs_with_trace(non_div_income, slabs)
        return round(max(0.0, slab_tax - non_div_tax), 2)

    @staticmethod
    def _compute_family_pension_deduction(
        family_pension_income: float,
        norm_ay: str,
        is_new_regime: bool,
    ) -> float:
        """Section 57(iia): 1/3rd of family pension or Rs 15,000 (Rs 25,000 under New Regime AY 2025-26+)."""
        fp = max(0.0, float(family_pension_income or 0.0))
        if fp <= 0:
            return 0.0
        ceiling = 25000.0 if (is_new_regime and norm_ay in ("2025-26", "2026-27")) else 15000.0
        return round(min(fp / 3.0, ceiling), 2)

    @staticmethod
    def evaluate_presumptive_income(
        income: IncomeHeadDetails,
        assessment_year: str = "2026-27",
    ) -> Dict[str, Any]:
        """
        Deterministically evaluates Sections 44AD, 44ADA, and 44AE presumptive income,
        cash-receipt 5% threshold conditions for enhanced ceilings, and heavy (>12 MT) vs
        non-heavy (<=12 MT) goods carriage floors. Never invents receipts or switches to
        ITR-3 silently.
        """
        mode = str(income.presumptive_election or ("44ADA" if income.is_presumptive_44ada else "")).upper().strip()
        if not mode and not income.goods_carriages:
            return {"active": False, "mode": None, "eligible": True, "warnings": [], "violations": []}

        if income.goods_carriages and not mode:
            mode = "44AE"

        dig = max(0.0, float(income.digital_receipts or 0.0))
        cash = max(0.0, float(income.cash_receipts or 0.0))
        other_m = max(0.0, float(income.any_other_mode_receipts or 0.0))
        eff_to = max(float(income.gross_turnover or 0.0), float(income.gross_professional_receipts or 0.0), dig + cash + other_m)
        declared = max(0.0, float(income.income_pgbp or 0.0))
        warnings: List[str] = []
        violations: List[str] = []

        if "44AE" in mode:
            vehicles = list(income.goods_carriages or [])
            if len(vehicles) > 10:
                violations.append(f"Owns {len(vehicles)} goods carriages (> 10 maximum u/s 44AE); ineligible for ITR-4.")
            v_rows: List[Dict[str, Any]] = []
            min_total = 0.0
            decl_total = 0.0
            for idx, v in enumerate(vehicles, start=1):
                tons = max(0.0, float((v or {}).get("tonnage_mt") or 0.0))
                months = min(12, max(1, int((v or {}).get("months") or 12)))
                is_heavy = tons > 12.0
                v_min = round((1000.0 * tons * months) if is_heavy else (7500.0 * months), 2)
                raw_decl = (v or {}).get("presumptive_income")
                v_decl = round(float(raw_decl), 2) if raw_decl is not None else v_min
                if v_decl + 1.0 < v_min:
                    violations.append(f"Sec 44AE Vehicle #{idx} declared income ₹{v_decl:,.0f} is below statutory minimum ₹{v_min:,.0f}.")
                min_total += v_min
                decl_total += v_decl
                v_rows.append({
                    "reg_no": str((v or {}).get("reg_no") or f"VEH-{idx}"),
                    "tonnage_mt": tons,
                    "is_heavy_vehicle": is_heavy,
                    "months": months,
                    "statutory_minimum": v_min,
                    "declared_income": v_decl,
                })
            eff_decl = max(declared, decl_total) if vehicles else declared
            if eff_decl + 1.0 < min_total:
                violations.append(f"Total 44AE presumptive income ₹{eff_decl:,.0f} is below statutory minimum ₹{min_total:,.0f}.")
            return {
                "active": True,
                "mode": "44AE",
                "eligible": len(violations) == 0,
                "vehicles_count": len(vehicles),
                "vehicles": v_rows,
                "statutory_floor": round(min_total, 2),
                "declared_profit": round(eff_decl, 2),
                "warnings": warnings,
                "violations": violations,
            }

        if "44ADA" in mode:
            eff_gr = eff_to
            cash_pct = round((cash / eff_gr) * 100.0, 2) if eff_gr > 0 else 0.0
            floor_50 = round(eff_gr * 0.50, 2)
            ceiling_limit = 7500000.0 if (eff_gr <= 7500000.0 and cash_pct <= 5.0) else 5000000.0
            if eff_gr > 7500000.0:
                violations.append(f"Sec 44ADA gross receipts ₹{eff_gr:,.2f} exceed maximum ₹75,00,000 ceiling; requires ITR-3 + Sec 44AB audit.")
            elif eff_gr > 5000000.0 and cash_pct > 5.0:
                violations.append(f"Sec 44ADA gross receipts ₹{eff_gr:,.2f} > ₹50,00,000 with {cash_pct:.2f}% cash (>5%); ineligible for ITR-4.")
            if declared > 0 and declared + 1.0 < floor_50:
                violations.append(f"Declared Sec 44ADA profit ₹{declared:,.2f} is below mandatory 50% floor (₹{floor_50:,.2f}); requires books & audit u/s 44AB (ITR-3).")
            eff_profit = declared if declared >= floor_50 else floor_50
            return {
                "active": True,
                "mode": "44ADA",
                "eligible": len(violations) == 0,
                "gross_receipts": round(eff_gr, 2),
                "digital_receipts": round(dig, 2),
                "cash_receipts": round(cash, 2),
                "cash_percentage": cash_pct,
                "applicable_ceiling": ceiling_limit,
                "statutory_floor": floor_50,
                "declared_profit": round(eff_profit, 2),
                "warnings": warnings,
                "violations": violations,
            }

        # Default Sec 44AD
        cash_plus_other = cash + other_m
        cash_pct = round((cash / eff_to) * 100.0, 2) if eff_to > 0 else 0.0
        eff_dig = dig if (dig + cash_plus_other) > 0 else 0.0
        eff_cash_base = cash_plus_other if (dig + cash_plus_other) > 0 else eff_to
        floor_6 = round(eff_dig * 0.06, 2)
        floor_8 = round(eff_cash_base * 0.08, 2)
        floor_44ad = round(floor_6 + floor_8, 2)
        ceiling_limit = 30000000.0 if (eff_to <= 30000000.0 and cash_pct <= 5.0) else 20000000.0
        if eff_to > 30000000.0:
            violations.append(f"Sec 44AD turnover ₹{eff_to:,.2f} exceeds maximum ₹3,00,00,000 ceiling; requires ITR-3 + Sec 44AB audit.")
        elif eff_to > 20000000.0 and cash_pct > 5.0:
            violations.append(f"Sec 44AD turnover ₹{eff_to:,.2f} > ₹2,00,00,000 with {cash_pct:.2f}% cash (>5%); ineligible for ITR-4.")
        if declared > 0 and declared + 1.0 < floor_44ad:
            violations.append(f"Declared Sec 44AD profit ₹{declared:,.2f} is below statutory 6%/8% floor (₹{floor_44ad:,.2f}); triggers Sec 44AD(4)/44AB audit (ITR-3).")
        eff_profit = declared if declared >= floor_44ad else floor_44ad
        return {
            "active": True,
            "mode": "44AD",
            "eligible": len(violations) == 0,
            "gross_turnover": round(eff_to, 2),
            "digital_receipts": round(eff_dig, 2),
            "cash_receipts": round(cash, 2),
            "other_mode_receipts": round(other_m, 2),
            "cash_percentage": cash_pct,
            "applicable_ceiling": ceiling_limit,
            "presumptive_6pct_component": floor_6,
            "presumptive_8pct_component": floor_8,
            "statutory_floor": floor_44ad,
            "declared_profit": round(eff_profit, 2),
            "warnings": warnings,
            "violations": violations,
        }

    @staticmethod
    def _compute_80ccd2_eligible(
        income: IncomeHeadDetails,
        deductions: Optional[DeductionsDetail],
        norm_ay: str,
        is_new_regime: bool,
    ) -> float:
        """
        Section 80CCD(2) Employer NPS Limits:
        - Pensioners (PE/PESG/PEPS/PEO) & Not Applicable (NA): 0% (CBDT Rule 116)
        - Central Govt (CGOV) & State Govt (SGOV): 14% under BOTH Old & New Regimes (all AYs)
        - Other Employers (OTH / PSU): 10% Old Regime (all AYs); 10% New AY 2024-25; 14% New AY 2025-26+
        Applies on eligible salary (Basic + DA when supplied, else salary income), capped at actual contribution.
        """
        actual = float(getattr(deductions, "sec_80ccd_2_employer_nps", 0.0) or 0.0) if deductions else 0.0
        if actual <= 0 or income.income_salaries <= 0:
            return 0.0
        emp_cat = (
            getattr(income, "employer_category", None)
            or (getattr(deductions, "employer_category", None) if deductions else None)
            or "OTH"
        ).strip().upper()
        if emp_cat in ("PE", "PESG", "PEPS", "PEO", "NA"):
            return 0.0
        eligible_salary = (
            float(income.salary_basic_plus_da)
            if getattr(income, "salary_basic_plus_da", None) is not None
            else float(income.income_salaries)
        )
        if eligible_salary <= 0:
            return 0.0
        if emp_cat in ("CGOV", "SGOV"):
            pct = 0.14
        elif is_new_regime and norm_ay in ("2025-26", "2026-27"):
            pct = 0.14
        else:
            pct = 0.10
        return round(min(actual, round(eligible_salary * pct, 2)), 2)

    @staticmethod
    def _compute_80d_eligible(deductions: DeductionsDetail, resolved_age: Optional[int]) -> float:
        """
        Section 80D (Old Regime only) separating Self/Family and Parents ceilings:
        - Self/Family ceiling: Rs 25,000 (< 60) or Rs 50,000 (self/spouse >= 60)
        - Parents ceiling: Rs 25,000 (< 60) or Rs 50,000 (parents >= 60)
        - Combined Preventive Health Checkup cap: Rs 5,000 across Self & Parents (cash allowed)
        - Senior Medical Expenditure allowed ONLY when >= 60 and NO medical insurance policy covers that group
        - Health insurance & medical expenditure require non-cash payment mode.
        """
        self_senior = (resolved_age is not None and resolved_age >= 60) or bool(
            getattr(deductions, "self_or_spouse_senior_citizen", False)
        )
        parents_senior = bool(getattr(deductions, "parents_senior_citizen", False))
        self_cap = 50000.0 if self_senior else 25000.0
        parents_cap = 50000.0 if parents_senior else 25000.0

        has_granular = any(
            [
                getattr(deductions, "sec_80d_self_family", None) is not None,
                getattr(deductions, "sec_80d_parents", None) is not None,
                float(getattr(deductions, "sec_80d_preventive_checkup", 0.0) or 0.0) > 0.0,
                float(getattr(deductions, "sec_80d_preventive_checkup_parents", 0.0) or 0.0) > 0.0,
                float(getattr(deductions, "sec_80d_medical_exp_senior_self", 0.0) or 0.0) > 0.0,
                float(getattr(deductions, "sec_80d_medical_exp_senior_parents", 0.0) or 0.0) > 0.0,
            ]
        )
        paid_cash = bool(getattr(deductions, "sec_80d_paid_in_cash", False))

        if has_granular:
            prev_self_raw = max(0.0, float(getattr(deductions, "sec_80d_preventive_checkup", 0.0) or 0.0))
            prev_par_explicit = getattr(deductions, "sec_80d_preventive_checkup_parents", None)
            prev_par_raw = max(0.0, float(prev_par_explicit or 0.0))
            # Preventive checkup u/s 80D(2)(d)/(2A) allows cash payment up to aggregate Rs 5,000 across Self + Parents
            prev_pool = min(prev_self_raw + prev_par_raw, 5000.0)
            self_ins_val = getattr(deductions, "sec_80d_self_family", None)
            if self_ins_val is None and float(deductions.sec_80d_health or 0.0) > 0.0:
                self_ins_val = float(deductions.sec_80d_health)
            self_ins = 0.0 if paid_cash else max(0.0, float(self_ins_val or 0.0))
            self_med_raw = (
                0.0
                if (paid_cash or not self_senior or self_ins > 0 or bool(getattr(deductions, "sec_80d_self_has_insurance", True)))
                else max(0.0, float(getattr(deductions, "sec_80d_medical_exp_senior_self", 0.0) or 0.0))
            )
            par_ins = 0.0 if paid_cash else max(0.0, float(getattr(deductions, "sec_80d_parents", 0.0) or 0.0))
            par_med_raw = (
                0.0
                if (paid_cash or not parents_senior or par_ins > 0 or bool(getattr(deductions, "sec_80d_parents_has_insurance", True)))
                else max(0.0, float(getattr(deductions, "sec_80d_medical_exp_senior_parents", 0.0) or 0.0))
            )
            self_base = min(self_ins + self_med_raw, self_cap)
            par_base = min(par_ins + par_med_raw, parents_cap)

            has_parents_claim = bool(
                getattr(deductions, "sec_80d_parents", None) is not None
                or parents_senior
                or float(getattr(deductions, "sec_80d_medical_exp_senior_parents", 0.0) or 0.0) > 0.0
                or (prev_par_explicit is not None and float(prev_par_explicit) > 0.0)
            )
            if prev_par_explicit is not None:
                eff_self_prev_req = min(prev_self_raw, prev_pool)
                eff_par_prev_req = min(prev_par_raw, max(0.0, prev_pool - eff_self_prev_req))
                prev_self = min(eff_self_prev_req, max(0.0, self_cap - self_base))
                prev_par = min(eff_par_prev_req, max(0.0, parents_cap - par_base))
            else:
                prev_self = min(prev_pool, max(0.0, self_cap - self_base))
                prev_par = (
                    min(max(0.0, prev_pool - prev_self), max(0.0, parents_cap - par_base))
                    if has_parents_claim
                    else 0.0
                )
            return round(min(100000.0, self_base + prev_self + par_base + prev_par), 2)

        if paid_cash:
            return 0.0
        return round(min(max(0.0, float(deductions.sec_80d_health or 0.0)), self_cap + parents_cap), 2)

    @staticmethod
    def _compute_80u_eligible(deductions: DeductionsDetail, available_gti: float) -> float:
        """Section 80U (Old Regime only): Fixed Rs 75,000 (disability >=40%) or Rs 1,25,000 (severe >=80%), capped at GTI."""
        raw_80u = max(0.0, float(getattr(deductions, "sec_80u_disability", 0.0) or 0.0))
        is_severe = bool(getattr(deductions, "sec_80u_severe", False))
        if not is_severe and raw_80u <= 0:
            return 0.0
        fixed = 125000.0 if (is_severe or raw_80u >= 125000.0) else 75000.0
        return round(min(fixed, max(0.0, available_gti)), 2)

    @staticmethod
    def _compute_80dd_eligible(deductions: DeductionsDetail, available_gti: float) -> Dict[str, Any]:
        """Section 80DD (Old Regime only): Flat Rs 75,000 (40%-79%) or Rs 1,25,000 (>=80% severe) for disabled dependent."""
        claim = bool(getattr(deductions, "sec_80dd_claim", False))
        severe = bool(getattr(deductions, "sec_80dd_severe", False))
        nat = str(getattr(deductions, "sec_80dd_nature_of_disability", "") or "").strip()
        if not claim and not severe and nat not in ("1", "2"):
            return {"eligible": 0.0, "active": False, "warning": None}
        is_severe = severe or nat == "2"
        fixed = 125000.0 if is_severe else 75000.0
        eligible = round(min(fixed, max(0.0, available_gti)), 2)
        has_form = bool(getattr(deductions, "sec_80dd_form_10ia_ack", None) or getattr(deductions, "sec_80dd_udid", None))
        warn = (
            f"Section 80DD deduction (₹{eligible:,.0f}) requires dependent Form 10-IA / UDID details."
            if (eligible > 0 and not has_form)
            else None
        )
        return {
            "eligible": eligible,
            "active": True,
            "nature_of_disability": "2" if is_severe else "1",
            "type_of_disability": str(getattr(deductions, "sec_80dd_type_of_disability", "2") or "2"),
            "dependent_type": str(getattr(deductions, "sec_80dd_dependent_type", "1") or "1"),
            "warning": warn,
        }

    @staticmethod
    def _compute_80g_eligible(deductions: DeductionsDetail, adjusted_gti: float) -> Dict[str, Any]:
        """
        Section 80G (Old Regime only):
        - Cash donations exceeding Rs 2,000 per entry disallowed u/s 80G(5D).
        - 4 buckets: 100% No Limit, 50% No Limit, 100% With Limit (10% AGTI), 50% With Limit (10% AGTI).
        - Qualifying limit (10% of Adjusted GTI) is allocated to 100% bucket before 50% bucket.
        """
        agti = max(0.0, round(float(adjusted_gti or 0.0), 2))
        qualifying_limit = round(agti * 0.10, 2)
        entries = list(getattr(deductions, "sec_80g_entries", None) or [])
        scalar_80g = max(0.0, float(getattr(deductions, "sec_80g_donations", 0.0) or 0.0))

        buckets = {
            "DON_100_NO_LIMIT": {"cash": 0.0, "other": 0.0, "eligible_don": 0.0, "deduction": 0.0, "rows": []},
            "DON_50_NO_LIMIT": {"cash": 0.0, "other": 0.0, "eligible_don": 0.0, "deduction": 0.0, "rows": []},
            "DON_100_WITH_LIMIT": {"cash": 0.0, "other": 0.0, "eligible_don": 0.0, "deduction": 0.0, "rows": []},
            "DON_50_WITH_LIMIT": {"cash": 0.0, "other": 0.0, "eligible_don": 0.0, "deduction": 0.0, "rows": []},
        }
        disallowed_cash = 0.0

        if entries:
            for row in entries:
                bkey = str(row.get("bucket") or "DON_50_WITH_LIMIT").strip().upper()
                if bkey not in buckets:
                    bkey = "DON_50_WITH_LIMIT"
                cash = max(0.0, float(row.get("amount_cash") or 0.0))
                other = max(0.0, float(row.get("amount_other_mode") or row.get("amount") or 0.0))
                if cash > 2000.0:
                    disallowed_cash += cash
                    el_cash = 0.0
                else:
                    el_cash = cash
                el_row = round(el_cash + other, 2)
                buckets[bkey]["cash"] += cash
                buckets[bkey]["other"] += other
                buckets[bkey]["eligible_don"] += el_row
                buckets[bkey]["rows"].append({**row, "eligible_amount_before_limit": el_row, "cash_disallowed": cash > 2000.0})
        elif scalar_80g > 0:
            # Uncategorized scalar donation defaults conservatively to 50% with 10% AGTI qualifying limit
            buckets["DON_50_WITH_LIMIT"]["other"] = scalar_80g
            buckets["DON_50_WITH_LIMIT"]["eligible_don"] = scalar_80g

        b100_no = round(buckets["DON_100_NO_LIMIT"]["eligible_don"], 2)
        b50_no = round(buckets["DON_50_NO_LIMIT"]["eligible_don"], 2)
        b100_w = round(buckets["DON_100_WITH_LIMIT"]["eligible_don"], 2)
        b50_w = round(buckets["DON_50_WITH_LIMIT"]["eligible_don"], 2)

        ded_100_no = b100_no
        ded_50_no = round(b50_no * 0.50, 2)
        used_ql_100 = min(b100_w, qualifying_limit)
        rem_ql = max(0.0, round(qualifying_limit - used_ql_100, 2))
        used_ql_50 = min(b50_w, rem_ql)
        ded_50_w = round(used_ql_50 * 0.50, 2)

        buckets["DON_100_NO_LIMIT"]["deduction"] = ded_100_no
        buckets["DON_50_NO_LIMIT"]["deduction"] = ded_50_no
        buckets["DON_100_WITH_LIMIT"]["deduction"] = used_ql_100
        buckets["DON_50_WITH_LIMIT"]["deduction"] = ded_50_w

        total_eligible = round(min(agti, ded_100_no + ded_50_no + used_ql_100 + ded_50_w), 2)
        return {
            "eligible": total_eligible,
            "adjusted_gti": agti,
            "qualifying_limit_10pct": qualifying_limit,
            "disallowed_cash_80g_5d": round(disallowed_cash, 2),
            "buckets": buckets,
        }

    @staticmethod
    def _compute_80gga_eligible(
        deductions: DeductionsDetail,
        available_gti: float,
        has_pgbp_income: bool,
    ) -> Dict[str, Any]:
        """Section 80GGA (Old Regime only): Disallowed if assessee has PGBP income (Sec 80GGA(1)); cash > Rs 2,000 disallowed (Sec 80GGA(2A))."""
        entries = list(getattr(deductions, "sec_80gga_entries", None) or [])
        scalar = max(0.0, float(getattr(deductions, "sec_80gga_donations", 0.0) or 0.0))
        if not entries and scalar <= 0:
            return {"eligible": 0.0, "disallowed_pgbp": False, "disallowed_cash": 0.0, "rows": []}
        if has_pgbp_income:
            return {
                "eligible": 0.0,
                "disallowed_pgbp": True,
                "disallowed_cash": 0.0,
                "rows": entries,
                "warning": "Section 80GGA is not allowable for taxpayers having income under Profits and Gains of Business or Profession.",
            }
        tot_cash = 0.0
        tot_other = 0.0
        dis_cash = 0.0
        el_sum = 0.0
        norm_rows = []
        if entries:
            for row in entries:
                cash = max(0.0, float(row.get("amount_cash") or 0.0))
                other = max(0.0, float(row.get("amount_other_mode") or row.get("amount") or 0.0))
                if cash > 2000.0:
                    dis_cash += cash
                    el_row = other
                else:
                    el_row = cash + other
                tot_cash += cash
                tot_other += other
                el_sum += el_row
                norm_rows.append({**row, "eligible_amount": round(el_row, 2), "cash_disallowed": cash > 2000.0})
        else:
            tot_other = scalar
            el_sum = scalar
        eligible = round(min(max(0.0, available_gti), el_sum), 2)
        return {
            "eligible": eligible,
            "disallowed_pgbp": False,
            "disallowed_cash": round(dis_cash, 2),
            "total_cash": round(tot_cash, 2),
            "total_other": round(tot_other, 2),
            "rows": norm_rows,
        }

    @staticmethod
    def evaluate_vda_115bbh(income: IncomeHeadDetails) -> Dict[str, Any]:
        """
        Section 115BBH Virtual Digital Assets (VDA):
        - Flat 30% tax on positive gain (Consideration - Cost of Acquisition) per transfer.
        - NO deduction for other expenses/brokerage/mining fees (Sec 115BBH(2)(a)).
        - NO set-off of VDA loss against another VDA gain or any other income head, and NO carry-forward (Sec 115BBH(2)(b)).
        """
        txs = list(getattr(income, "vda_transactions", None) or [])
        taxable_gain = 0.0
        disallowed_loss = 0.0
        total_consideration = 0.0
        total_cost = 0.0
        total_tds_194s = 0.0
        normalized: List[Dict[str, Any]] = []
        for idx, tx in enumerate(txs, start=1):
            sale = max(0.0, float(tx.get("sale_consideration") or tx.get("ConsidReceived") or 0.0))
            cost = max(0.0, float(tx.get("acquisition_cost") or tx.get("AcquisitionCost") or 0.0))
            gain_raw = round(sale - cost, 2)
            net_vda = gain_raw if gain_raw > 0 else 0.0
            if gain_raw > 0:
                taxable_gain += gain_raw
            elif gain_raw < 0:
                disallowed_loss += abs(gain_raw)
            total_consideration += sale
            total_cost += cost
            total_tds_194s += max(0.0, float(tx.get("tds_194s") or 0.0))
            normalized.append({
                "row": idx,
                "asset_name": str(tx.get("asset_name") or tx.get("symbol") or f"VDA-{idx}"),
                "date_of_acquisition": str(tx.get("date_of_acquisition") or tx.get("DateofAcquisition") or ""),
                "date_of_transfer": str(tx.get("date_of_transfer") or tx.get("DateofTransfer") or ""),
                "head": str(tx.get("head") or tx.get("HeadUndIncTaxed") or "CG"),
                "acquisition_cost": round(cost, 2),
                "sale_consideration": round(sale, 2),
                "raw_gain_or_loss": gain_raw,
                "taxable_vda_income": round(net_vda, 2),
                "disallowed_loss": round(abs(gain_raw) if gain_raw < 0 else 0.0, 2),
            })
        if not txs and float(getattr(income, "vda_gross_income", 0.0) or 0.0) > 0:
            taxable_gain = round(float(income.vda_gross_income), 2)
        taxable_gain = round(taxable_gain, 2)
        vda_tax = round(taxable_gain * 0.30, 2)
        return {
            "active": taxable_gain > 0 or disallowed_loss > 0 or len(txs) > 0,
            "taxable_vda_income": taxable_gain,
            "vda_tax_115bbh_30pct": vda_tax,
            "disallowed_loss": round(disallowed_loss, 2),
            "total_consideration": round(total_consideration, 2),
            "total_cost": round(total_cost, 2),
            "tds_194s": round(total_tds_194s, 2),
            "transactions": normalized,
        }

    @staticmethod
    def evaluate_sec_115ad(income: IncomeHeadDetails, norm_ay: str) -> Dict[str, Any]:
        """Section 115AD FII/FPI Income on Securities & Capital Gains."""
        d = dict(getattr(income, "sec_115ad_details", None) or {})
        if not d:
            return {"active": False, "taxable_total": 0.0, "cg_taxable_total": 0.0, "interest_div_20pct_income": 0.0, "total_tax": 0.0, "cg_part_tax": 0.0}
        int_div = max(0.0, float(d.get("interest_dividend_income") or 0.0))
        stcg_111a = max(0.0, float(d.get("stcg_111a") or 0.0))
        stcg_other = max(0.0, float(d.get("stcg_other") or 0.0))
        ltcg_112a = max(0.0, float(d.get("ltcg_112a") or 0.0))
        ltcg_112 = max(0.0, float(d.get("ltcg_112") or 0.0))
        stcg_111a_rate = 0.20 if norm_ay in ("2025-26", "2026-27") else 0.15
        ltcg_112a_exempt = 125000.0 if norm_ay in ("2025-26", "2026-27") else 100000.0
        ltcg_112a_rate = 0.125 if norm_ay in ("2025-26", "2026-27") else 0.10
        ltcg_112_rate = 0.125 if norm_ay in ("2025-26", "2026-27") else 0.10
        tax_int_div = round(int_div * 0.20, 2)
        tax_stcg_111a = round(stcg_111a * stcg_111a_rate, 2)
        tax_stcg_other = round(stcg_other * 0.30, 2)
        tax_ltcg_112a = round(max(0.0, ltcg_112a - ltcg_112a_exempt) * ltcg_112a_rate, 2)
        tax_ltcg_112 = round(ltcg_112 * ltcg_112_rate, 2)
        cg_tot = round(stcg_111a + stcg_other + ltcg_112a + ltcg_112, 2)
        tot_inc = round(int_div + cg_tot, 2)
        cg_tax = round(tax_stcg_111a + tax_stcg_other + tax_ltcg_112a + tax_ltcg_112, 2)
        return {
            "active": tot_inc > 0 or bool(d.get("rows")),
            "taxable_total": tot_inc,
            "cg_taxable_total": cg_tot,
            "interest_div_20pct_income": round(int_div, 2),
            "cg_part_tax": cg_tax,
            "total_tax": round(tax_int_div + cg_tax, 2),
            "breakdown": {
                "interest_div_tax_20pct": tax_int_div,
                "stcg_111a_tax": tax_stcg_111a,
                "stcg_other_tax_30pct": tax_stcg_other,
                "ltcg_112a_tax": tax_ltcg_112a,
                "ltcg_112_tax": tax_ltcg_112,
            },
            "rows": list(d.get("rows") or []),
        }

    @staticmethod
    def evaluate_manufacturing_account(income: IncomeHeadDetails) -> Dict[str, Any]:
        """ITR-3 / ITR-5 / ITR-6 Manufacturing Account cost-of-goods-produced deterministic calculation."""
        m = dict(getattr(income, "manufacturing_account", None) or {})
        if not m:
            return {"active": False, "opening_inventory": 0.0, "direct_expenses": 0.0, "factory_overheads": 0.0, "closing_stock": 0.0, "cost_of_goods_produced": 0.0}
        op_rm = max(0.0, float(m.get("opening_raw_material") or 0.0))
        op_wip = max(0.0, float(m.get("opening_wip") or 0.0))
        op_tot = round(op_rm + op_wip, 2)
        purchases = max(0.0, float(m.get("purchases") or 0.0))
        d_wages = max(0.0, float(m.get("direct_wages") or 0.0))
        carriage = max(0.0, float(m.get("carriage_inward") or 0.0))
        pwr_fuel = max(0.0, float(m.get("power_and_fuel") or 0.0))
        oth_dir = max(0.0, float(m.get("other_direct_expenses") or 0.0))
        direct_tot = round(d_wages + carriage + pwr_fuel + oth_dir, 2)
        ind_wages = max(0.0, float(m.get("indirect_wages") or 0.0))
        f_rent = max(0.0, float(m.get("factory_rent") or 0.0))
        f_ins = max(0.0, float(m.get("factory_insurance") or 0.0))
        f_pwr = max(0.0, float(m.get("factory_fuel_power") or 0.0))
        f_gen = max(0.0, float(m.get("factory_general_expenses") or 0.0))
        f_dep = max(0.0, float(m.get("depreciation_factory_machinery") or 0.0))
        ovh_tot = round(ind_wages + f_rent + f_ins + f_pwr + f_gen + f_dep, 2)
        tot_debits = round(op_tot + purchases + direct_tot + ovh_tot, 2)
        cl_rm = max(0.0, float(m.get("closing_raw_material") or 0.0))
        cl_wip = max(0.0, float(m.get("closing_wip") or 0.0))
        cl_tot = round(cl_rm + cl_wip, 2)
        cogp = round(max(0.0, tot_debits - cl_tot), 2)
        return {
            "active": True,
            "opening_raw_material": op_rm,
            "opening_wip": op_wip,
            "opening_inventory": op_tot,
            "purchases": purchases,
            "direct_wages": d_wages,
            "carriage_inward": carriage,
            "power_and_fuel": pwr_fuel,
            "other_direct_expenses": oth_dir,
            "direct_expenses": direct_tot,
            "indirect_wages": ind_wages,
            "factory_rent": f_rent,
            "factory_insurance": f_ins,
            "factory_fuel_power": f_pwr,
            "factory_general_expenses": f_gen,
            "depreciation_factory_machinery": f_dep,
            "factory_overheads": ovh_tot,
            "total_debits": tot_debits,
            "closing_raw_material": cl_rm,
            "closing_wip": cl_wip,
            "closing_stock": cl_tot,
            "cost_of_goods_produced": cogp,
        }

    @staticmethod
    def calculate_basic_tax_slabs(income: float, slabs: list) -> float:
        """Calculates slab-based tax for a given taxable income."""
        tax, _ = TaxCalculator.calculate_basic_tax_slabs_with_trace(income, slabs)
        return tax

    @staticmethod
    def compute_112a_scrip_taxable(scrips: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Computes scrip-wise Section 112A capital gains applying Sec 55(2)(ac) Jan 31, 2018 grandfathering."""
        total_sale = 0.0
        total_cost = 0.0
        total_fmv = 0.0
        total_exp = 0.0
        total_gain = 0.0
        normalized_rows: List[Dict[str, Any]] = []
        for idx, sc in enumerate(scrips or [], start=1):
            sale_val = round(float(sc.get("sale_value") or sc.get("full_consideration") or 0.0), 2)
            raw_cost = round(float(sc.get("cost_without_indexation") or sc.get("buy_value") or 0.0), 2)
            fmv_total = round(float(sc.get("fmv_31jan2018") or sc.get("TotFairMktValueCapAst") or 0.0), 2)
            if fmv_total == 0.0 and sc.get("fmv_per_unit") and sc.get("units"):
                fmv_total = round(float(sc["fmv_per_unit"]) * float(sc["units"]), 2)
            exp = round(float(sc.get("transfer_expenses") or sc.get("ExpExclCnctTransfer") or 0.0), 2)
            b_dt = str(sc.get("buy_date") or "").strip()
            is_before_jan2018 = bool(b_dt and b_dt <= "2018-01-31") or str(sc.get("share_on_or_before") or "").upper() == "BE"
            if is_before_jan2018 and fmv_total > 0.0:
                eff_cost = round(max(raw_cost, min(fmv_total, sale_val)), 2)
            else:
                eff_cost = raw_cost
            bal = round(sale_val - eff_cost - exp, 2)
            total_sale += sale_val
            total_cost += eff_cost
            total_fmv += fmv_total
            total_exp += exp
            total_gain += bal
            normalized_rows.append({
                "row": idx,
                "symbol": str(sc.get("symbol") or sc.get("ShareUnitName") or f"SCRIP-{idx}"),
                "isin": str(sc.get("isin") or sc.get("ISINCode") or "INE000000000"),
                "share_on_or_before": "BE" if is_before_jan2018 else "AE",
                "units": float(sc.get("units") or sc.get("NumSharesUnits") or 1),
                "sale_value": sale_val,
                "raw_cost": raw_cost,
                "fmv_31jan2018": fmv_total,
                "grandfathered_cost": eff_cost,
                "transfer_expenses": exp,
                "balance_gain": bal,
            })
        return {
            "rows": normalized_rows,
            "total_sale_value": round(total_sale, 2),
            "total_cost_of_acquisition": round(total_cost, 2),
            "total_fmv_31jan2018": round(total_fmv, 2),
            "total_transfer_expenses": round(total_exp, 2),
            "net_ltcg_112a": round(total_gain, 2),
        }

    @classmethod
    def evaluate_loss_setoff_and_carryforward(
        cls,
        income: IncomeHeadDetails,
        is_new_regime: bool,
        assessment_year: str = "2026-27",
    ) -> Dict[str, Any]:
        """
        Deterministic multi-property HP aggregation + Sec 70/71/71(3A)/74 CYLA, BFLA & CFL computation.
        - New Regime u/s 115BAC(2): self-occupied Sec 24(b) = 0; let-out HP loss cannot set off vs other heads.
        - Old Regime u/s 71(3A): self-occupied Sec 24(b) capped at ₹2L; aggregate HP loss set-off capped at ₹2L, excess CF.
        - STCL sets off vs STCG first, then LTCG (Sec 70(2)); LTCL sets off ONLY vs LTCG (Sec 70(3)).
        - Capital loss NEVER sets off vs Salary / HP / PGBP / OS (Sec 71(3)).
        """
        notes: List[str] = []
        # 1. Multi-Property House Property Calculation
        if income.house_properties:
            so_interest_total = 0.0
            letout_net_total = 0.0
            prop_breakdown: List[Dict[str, Any]] = []
            for p_idx, prop in enumerate(income.house_properties, start=1):
                ptype = str(prop.get("property_type") or prop.get("ifLetOut") or ("S" if float(prop.get("gross_rent") or 0.0) == 0 else "L")).upper()[:1]
                share = float(prop.get("share_pct") if prop.get("share_pct") is not None else 100.0) / 100.0
                g_rent = round(float(prop.get("gross_rent") or 0.0) * share, 2)
                m_tax = round(float(prop.get("municipal_tax_paid") or 0.0) * share, 2)
                int_24b = round(float(prop.get("interest_24b") or 0.0) * share, 2)
                if ptype == "S":
                    alv = 0.0
                    std_30 = 0.0
                    so_interest_total += int_24b
                    p_net = 0.0 if is_new_regime else round(-min(int_24b, 200000.0), 2)
                else:
                    alv = round(max(0.0, g_rent - m_tax), 2)
                    std_30 = round(alv * 0.30, 2)
                    p_net = round(alv - std_30 - int_24b, 2)
                    letout_net_total += p_net
                prop_breakdown.append({
                    "property_no": p_idx,
                    "property_type": ptype,
                    "balance_alv": alv,
                    "sec_24a_30pct": std_30,
                    "interest_24b": int_24b,
                    "net_hp_income": p_net,
                })
            eff_so_ded = 0.0 if is_new_regime else min(so_interest_total, 200000.0)
            raw_hp = round(letout_net_total - eff_so_ded, 2)
        else:
            prop_breakdown = []
            raw_hp = round(float(income.income_house_property or 0.0), 2)

        hp_loss_setoff_other = 0.0
        cy_hp_loss_cf = 0.0
        if raw_hp < 0.0:
            if is_new_regime:
                hp_loss_setoff_other = 0.0
                cy_hp_loss_cf = round(abs(raw_hp), 2)
                effective_hp_head = 0.0
                notes.append("Sec 115BAC(2): House Property loss cannot set off against other heads under New Regime; carried forward if let-out.")
            else:
                hp_loss_setoff_other = round(min(abs(raw_hp), 200000.0), 2)
                cy_hp_loss_cf = round(max(0.0, abs(raw_hp) - 200000.0), 2)
                effective_hp_head = -hp_loss_setoff_other
                if cy_hp_loss_cf > 0.0:
                    notes.append(f"Sec 71(3A): HP loss inter-head set-off capped at Rs 2,00,000; excess Rs {cy_hp_loss_cf:,.0f} carried forward.")
        else:
            effective_hp_head = raw_hp

        # 2. Capital Gains Within-Head Set-Off (CYLA Sec 70(2) / 70(3))
        scrip_summary = cls.compute_112a_scrip_taxable(income.capital_gains_scrips_112a) if income.capital_gains_scrips_112a else {}
        raw_111a = float(income.stcg_111a or 0.0)
        raw_slab = float(income.stcg_slab or 0.0)
        raw_112a = float(income.ltcg_112a if income.ltcg_112a != 0.0 else (scrip_summary.get("net_ltcg_112a") or 0.0))
        raw_112 = float(income.ltcg_112 or 0.0)

        pos_111a = max(0.0, raw_111a)
        pos_slab = max(0.0, raw_slab)
        pos_112a = max(0.0, raw_112a)
        pos_112 = max(0.0, raw_112)

        rem_stcl = round(max(0.0, -raw_111a) + max(0.0, -raw_slab), 2)
        rem_ltcl = round(max(0.0, -raw_112a) + max(0.0, -raw_112), 2)
        cg_within_setoff = 0.0

        for key_pos in ("pos_112", "pos_112a"):
            val_p = pos_112 if key_pos == "pos_112" else pos_112a
            if rem_ltcl > 0.0 and val_p > 0.0:
                used = min(rem_ltcl, val_p)
                rem_ltcl = round(rem_ltcl - used, 2)
                cg_within_setoff = round(cg_within_setoff + used, 2)
                if key_pos == "pos_112":
                    pos_112 = round(pos_112 - used, 2)
                else:
                    pos_112a = round(pos_112a - used, 2)

        for bucket in ("pos_slab", "pos_111a", "pos_112", "pos_112a"):
            if rem_stcl <= 0.0:
                break
            cur = {"pos_slab": pos_slab, "pos_111a": pos_111a, "pos_112": pos_112, "pos_112a": pos_112a}[bucket]
            if cur > 0.0:
                used = min(rem_stcl, cur)
                rem_stcl = round(rem_stcl - used, 2)
                cg_within_setoff = round(cg_within_setoff + used, 2)
                if bucket == "pos_slab":
                    pos_slab = round(pos_slab - used, 2)
                elif bucket == "pos_111a":
                    pos_111a = round(pos_111a - used, 2)
                elif bucket == "pos_112":
                    pos_112 = round(pos_112 - used, 2)
                else:
                    pos_112a = round(pos_112a - used, 2)

        if rem_ltcl > 0.0 and (pos_111a > 0.0 or pos_slab > 0.0):
            notes.append("Sec 70(3): Long-Term Capital Loss cannot set off against STCG or normal income; carried forward under Schedule CFL.")

        # 3. Brought-Forward Loss Set-Off (Schedule BFLA)
        bf = income.brought_forward_losses or {}
        bf_hp = round(max(0.0, float(bf.get("house_property_loss") or 0.0)), 2)
        bf_stcl = round(max(0.0, float(bf.get("stcl_loss") or 0.0)), 2)
        bf_ltcl = round(max(0.0, float(bf.get("ltcl_loss") or 0.0)), 2)
        bfla_setoff = 0.0

        if bf_hp > 0.0 and effective_hp_head > 0.0:
            used_hp = min(bf_hp, effective_hp_head)
            bf_hp = round(bf_hp - used_hp, 2)
            effective_hp_head = round(effective_hp_head - used_hp, 2)
            bfla_setoff = round(bfla_setoff + used_hp, 2)

        for bucket in ("pos_112", "pos_112a"):
            if bf_ltcl <= 0.0:
                break
            cur = pos_112 if bucket == "pos_112" else pos_112a
            if cur > 0.0:
                used = min(bf_ltcl, cur)
                bf_ltcl = round(bf_ltcl - used, 2)
                bfla_setoff = round(bfla_setoff + used, 2)
                if bucket == "pos_112":
                    pos_112 = round(pos_112 - used, 2)
                else:
                    pos_112a = round(pos_112a - used, 2)

        for bucket in ("pos_slab", "pos_111a", "pos_112", "pos_112a"):
            if bf_stcl <= 0.0:
                break
            cur = {"pos_slab": pos_slab, "pos_111a": pos_111a, "pos_112": pos_112, "pos_112a": pos_112a}[bucket]
            if cur > 0.0:
                used = min(bf_stcl, cur)
                bf_stcl = round(bf_stcl - used, 2)
                bfla_setoff = round(bfla_setoff + used, 2)
                if bucket == "pos_slab":
                    pos_slab = round(pos_slab - used, 2)
                elif bucket == "pos_111a":
                    pos_111a = round(pos_111a - used, 2)
                elif bucket == "pos_112":
                    pos_112 = round(pos_112 - used, 2)
                else:
                    pos_112a = round(pos_112a - used, 2)

        post_total_cg = round(pos_111a + pos_slab + pos_112a + pos_112, 2)
        total_cf_hp = round(cy_hp_loss_cf + bf_hp, 2)
        total_cf_stcl = round(rem_stcl + bf_stcl, 2)
        total_cf_ltcl = round(rem_ltcl + bf_ltcl, 2)
        return {
            "assessment_year": assessment_year,
            "is_new_regime": is_new_regime,
            "raw_hp_income": raw_hp,
            "effective_hp_head": round(effective_hp_head, 2),
            "hp_loss_setoff_other": hp_loss_setoff_other,
            "property_breakdown": prop_breakdown,
            "post_setoff_stcg_111a": round(pos_111a, 2),
            "post_setoff_stcg_slab": round(pos_slab, 2),
            "post_setoff_ltcg_112a": round(pos_112a, 2),
            "post_setoff_ltcg_112": round(pos_112, 2),
            "post_setoff_total_cg": post_total_cg,
            "cyla_total_loss_setoff": round(hp_loss_setoff_other + cg_within_setoff, 2),
            "bfla_total_loss_setoff": bfla_setoff,
            "scrip_112a_summary": scrip_summary,
            "carry_forward_losses": {
                "house_property_loss": total_cf_hp,
                "stcl_loss": total_cf_stcl,
                "ltcl_loss": total_cf_ltcl,
                "total_carry_forward": round(total_cf_hp + total_cf_stcl + total_cf_ltcl, 2),
            },
            "notes": notes,
        }

    @classmethod
    def evaluate_itr3_business_and_depreciation(
        cls,
        income: IncomeHeadDetails,
        is_new_regime: bool,
        assessment_year: str = "2026-27",
    ) -> Dict[str, Any]:
        """
        Deterministic ITR-3 P&L / Sec 32 Depreciation / PartA_OI Disallowances / Sec 44AB Audit evaluator:
        - Sec 32 WDV block depreciation: >= 180 days full rate, < 180 days half rate.
        - PartA_OI adjustments: add back book depreciation & disallowances (36/37/40/40A/43B); deduct Sec 32 dep & 43B paid.
        - Sec 44AB audit threshold: 1 Cr (10 Cr if cash <= 5% of total receipts & payments), 50L for profession.
        """
        oi = dict(income.business_adjustments_oi or {})
        bf = dict(income.business_financials or {})
        ta = dict(income.tax_audit_44ab or {})

        # 1. Section 32 Depreciation Schedule (ScheduleDPM / ScheduleDOA / ScheduleDEP)
        default_rates = {
            "PM_15": 15.0,
            "PM_30": 30.0,
            "PM_40": 40.0,
            "BLDG_10": 10.0,
            "FURN_10": 10.0,
            "INTANGIBLE_25": 25.0,
        }
        pm_blocks: Dict[str, Dict[str, float]] = {}
        other_blocks: Dict[str, Dict[str, float]] = {}
        total_it_dep = 0.0
        for blk in (income.depreciation_blocks or []):
            cls_code = str(blk.get("asset_class") or "PM_15").upper().strip()
            rate = float(blk.get("rate_pct") if blk.get("rate_pct") is not None else default_rates.get(cls_code, 15.0))
            op_wdv = max(0.0, float(blk.get("opening_wdv") or 0.0))
            add_gt = max(0.0, float(blk.get("additions_gt_180") or 0.0))
            real_gt = max(0.0, float(blk.get("realization_gt_180") or 0.0))
            add_lt = max(0.0, float(blk.get("additions_lt_180") or 0.0))
            real_lt = max(0.0, float(blk.get("realization_lt_180") or 0.0))

            full_base = max(0.0, op_wdv + add_gt - real_gt)
            half_base = max(0.0, add_lt - real_lt)
            dep_full = round(full_base * rate / 100.0, 2)
            dep_half = round(half_base * (rate / 2.0) / 100.0, 2)
            dep_tot = round(dep_full + dep_half, 2)
            closing_wdv = round(max(0.0, full_base + half_base - dep_tot), 2)
            total_it_dep = round(total_it_dep + dep_tot, 2)

            entry = {
                "asset_class": cls_code,
                "rate_pct": rate,
                "opening_wdv": op_wdv,
                "additions_gt_180": add_gt,
                "realization_gt_180": real_gt,
                "full_base": full_base,
                "additions_lt_180": add_lt,
                "realization_lt_180": real_lt,
                "half_base": half_base,
                "dep_full": dep_full,
                "dep_half": dep_half,
                "total_depreciation": dep_tot,
                "closing_wdv": closing_wdv,
            }
            if cls_code.startswith("PM_"):
                pm_blocks[cls_code] = entry
            else:
                other_blocks[cls_code] = entry

        # 2. Schedule BP + PartA_OI Profit Reconciliation
        raw_book_profit = float(oi.get("book_profit") if oi.get("book_profit") is not None else (bf.get("book_profit") if bf.get("book_profit") is not None else income.income_pgbp))
        book_dep = max(0.0, float(oi.get("book_depreciation") or bf.get("book_depreciation") or 0.0))
        d36 = max(0.0, float(oi.get("disallowed_36") or 0.0))
        d37 = max(0.0, float(oi.get("disallowed_37") or 0.0))
        d40 = max(0.0, float(oi.get("disallowed_40") or 0.0))
        d40a = max(0.0, float(oi.get("disallowed_40a") or 0.0))
        d43b = max(0.0, float(oi.get("disallowed_43b") or 0.0))
        a43b_paid = max(0.0, float(oi.get("allowable_43b_paid") or 0.0))

        has_oi_or_dep = bool(income.depreciation_blocks or oi)
        if has_oi_or_dep:
            adjusted_pgbp = round(
                raw_book_profit + book_dep + d36 + d37 + d40 + d40a + d43b - total_it_dep - a43b_paid,
                2,
            )
        else:
            adjusted_pgbp = round(float(income.income_pgbp or 0.0), 2)

        # 3. Sec 44AB Tax Audit Eligibility Check
        turnover = max(float(income.gross_turnover or 0.0), float(bf.get("gross_revenue") or 0.0))
        prof_rcpt = float(income.gross_professional_receipts or 0.0)
        cash_rcpt = float(income.cash_receipts or 0.0)
        total_mode = cash_rcpt + float(income.digital_receipts or 0.0)
        cash_pct = (cash_rcpt / total_mode * 100.0) if total_mode > 0 else (0.0 if ta.get("cash_within_5pct") else 100.0)
        biz_audit_thresh = 100000000.0 if (cash_pct <= 5.0 and ta.get("cash_within_5pct", True)) else 10000000.0
        auto_liable_44ab = bool(
            (prof_rcpt > 5000000.0 and not income.presumptive_election)
            or (turnover > biz_audit_thresh and not income.presumptive_election)
        )
        liable_44ab = bool(ta.get("liable_44ab") if ta.get("liable_44ab") is not None else auto_liable_44ab)
        liable_44aa = bool(ta.get("liable_44aa") if ta.get("liable_44aa") is not None else (liable_44ab or turnover > 2500000.0 or adjusted_pgbp > 250000.0))

        return {
            "assessment_year": assessment_year,
            "is_new_regime": is_new_regime,
            "accounting_method": str(oi.get("accounting_method") or "MERC").upper(),
            "book_profit": round(raw_book_profit, 2),
            "book_depreciation": book_dep,
            "it_act_depreciation_total": total_it_dep,
            "pm_depreciation_blocks": pm_blocks,
            "other_depreciation_blocks": other_blocks,
            "disallowances": {"sec_36": d36, "sec_37": d37, "sec_40": d40, "sec_40a": d40a, "sec_43b": d43b, "total": round(d36 + d37 + d40 + d40a + d43b, 2)},
            "allowable_43b_paid": a43b_paid,
            "adjusted_pgbp_profit": adjusted_pgbp,
            "tax_audit": {
                "liable_44aa": liable_44aa,
                "liable_44ab": liable_44ab,
                "threshold_applied": biz_audit_thresh,
                "audit_condition": str(ta.get("audit_condition") or ("bi" if liable_44ab else "biii")),
                "form_type": str(ta.get("form_type") or ("3CB-3CD" if liable_44ab else "")),
                "auditor_firm_name": ta.get("auditor_firm_name"),
                "auditor_pan": ta.get("auditor_pan"),
                "audit_report_date": ta.get("audit_report_date"),
                "ack_no_44ab": ta.get("ack_no_44ab"),
            },
        }

    @staticmethod
    def _compute_special_cg_tax(
        income: IncomeHeadDetails,
        norm_ay: str,
        cg_override: Optional[Dict[str, float]] = None,
    ) -> Tuple[float, float]:
        """Separates special-rate Capital Gains (Sec 111A/112A/112) and computes tax deterministically by AY."""
        stcg_111a_val = float((cg_override or {}).get("stcg_111a", income.stcg_111a) or 0.0)
        ltcg_112a_val = float((cg_override or {}).get("ltcg_112a", income.ltcg_112a) or 0.0)
        ltcg_112_val = float((cg_override or {}).get("ltcg_112", income.ltcg_112) or 0.0)
        special_cg_total = round(max(0.0, stcg_111a_val) + max(0.0, ltcg_112a_val) + max(0.0, ltcg_112_val), 2)
        stcg_111a_rate = 0.20 if norm_ay in ("2025-26", "2026-27") else 0.15
        ltcg_112a_exempt = 125000.0 if norm_ay in ("2025-26", "2026-27") else 100000.0
        ltcg_112a_taxable = max(0.0, max(0.0, ltcg_112a_val) - ltcg_112a_exempt)
        ltcg_112a_rate = 0.125 if norm_ay in ("2025-26", "2026-27") else 0.10
        ltcg_112_rate = 0.125 if norm_ay in ("2025-26", "2026-27") else 0.20
        special_rate_cg_tax = round(
            max(0.0, stcg_111a_val) * stcg_111a_rate
            + ltcg_112a_taxable * ltcg_112a_rate
            + max(0.0, ltcg_112_val) * ltcg_112_rate,
            2,
        )
        return special_cg_total, special_rate_cg_tax

    @staticmethod
    def compute_interest_and_late_fee(
        *,
        assessment_year: str,
        total_tax_liability: float,
        tds_tcs_credit: float,
        advance_tax_paid: float,
        taxable_income: float,
        filing_date: Optional[str] = None,
        due_date: Optional[str] = None,
        advance_tax_installments: Optional[Dict[str, float]] = None,
        self_assessment_tax_paid: float = 0.0,
    ) -> Dict[str, Any]:
        """
        Deterministically computes Sec 234A/234B/234C interest and Sec 234F late fee when filing_date
        is supplied; returns zero with UNRESOLVED status when filing date is unknown.
        """
        if not filing_date:
            return {
                "resolved": False,
                "interest_fee_status": "UNRESOLVED_PENDING_FILING_DATE_AND_CHALLANS",
                "interest_234a": 0.0,
                "interest_234b": 0.0,
                "interest_234c": 0.0,
                "late_fee_234f": 0.0,
                "total_interest_and_fee": 0.0,
            }

        def _parse_dt(val: str) -> Optional[date]:
            for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y"):
                try:
                    return datetime.strptime(str(val).strip()[:10], fmt).date()
                except ValueError:
                    continue
            return None

        norm_ay = normalize_assessment_year(assessment_year)
        ay_start_yr = int(norm_ay[:4]) if norm_ay[:4].isdigit() else 2026
        default_due = date(ay_start_yr, 7, 31)
        f_dt = _parse_dt(filing_date) or default_due
        d_dt = _parse_dt(due_date) if due_date else default_due

        assessed_tax = max(0.0, round(total_tax_liability - tds_tcs_credit))
        assessed_hundreds = math.floor(assessed_tax / 100.0) * 100.0
        unpaid_at_due = max(0.0, assessed_tax - advance_tax_paid)
        unpaid_hundreds = math.floor(unpaid_at_due / 100.0) * 100.0

        # Sec 234F late fee (Rs 5,000 if Total Income > Rs 5L, Rs 1,000 otherwise, Rs 0 if timely)
        fee_234f = 0.0
        if f_dt > d_dt:
            fee_234f = 5000.0 if taxable_income > 500000.0 else 1000.0

        # Sec 234A: 1% per month or part of month after due date
        int_234a = 0.0
        if f_dt > d_dt and unpaid_hundreds > 0:
            months_late = (f_dt.year - d_dt.year) * 12 + (f_dt.month - d_dt.month) + (1 if f_dt.day > d_dt.day else 0)
            months_late = max(1, months_late)
            int_234a = round(unpaid_hundreds * 0.01 * months_late, 0)

        # Sec 234B: applies when assessed tax >= 10,000 and advance tax < 90% of assessed tax
        int_234b = 0.0
        fy_end_next_apr = date(ay_start_yr, 4, 1)
        if assessed_tax >= 10000.0 and advance_tax_paid < (0.90 * assessed_tax) and f_dt >= fy_end_next_apr:
            months_234b = (f_dt.year - fy_end_next_apr.year) * 12 + (f_dt.month - fy_end_next_apr.month) + 1
            months_234b = max(1, months_234b)
            shortfall_b = max(0.0, math.floor((assessed_tax - advance_tax_paid) / 100.0) * 100.0)
            int_234b = round(shortfall_b * 0.01 * months_234b, 0)

        # Sec 234C: quarterly deferment when advance tax instalments are supplied & assessed tax >= 10,000
        int_234c = 0.0
        if assessed_tax >= 10000.0 and advance_tax_installments:
            q1 = float(advance_tax_installments.get("q1_jun15") or 0.0)
            q2 = q1 + float(advance_tax_installments.get("q2_sep15") or 0.0)
            q3 = q2 + float(advance_tax_installments.get("q3_dec15") or 0.0)
            q4 = q3 + float(advance_tax_installments.get("q4_mar15") or 0.0)
            if q1 < 0.12 * assessed_tax:
                sf1 = math.floor(max(0.0, 0.15 * assessed_tax - q1) / 100.0) * 100.0
                int_234c += sf1 * 0.01 * 3
            if q2 < 0.36 * assessed_tax:
                sf2 = math.floor(max(0.0, 0.45 * assessed_tax - q2) / 100.0) * 100.0
                int_234c += sf2 * 0.01 * 3
            if q3 < 0.75 * assessed_tax:
                sf3 = math.floor(max(0.0, 0.75 * assessed_tax - q3) / 100.0) * 100.0
                int_234c += sf3 * 0.01 * 3
            if q4 < 1.00 * assessed_tax:
                sf4 = math.floor(max(0.0, assessed_tax - q4) / 100.0) * 100.0
                int_234c += sf4 * 0.01 * 1
            int_234c = round(int_234c, 0)

        tot_if = round(int_234a + int_234b + int_234c + fee_234f, 0)
        return {
            "resolved": True,
            "interest_fee_status": "COMPUTED_WITH_FILING_DATE",
            "interest_234a": float(int_234a),
            "interest_234b": float(int_234b),
            "interest_234c": float(int_234c),
            "late_fee_234f": float(fee_234f),
            "total_interest_and_fee": float(tot_if),
            "assessed_tax_for_234": assessed_hundreds,
            "self_assessment_tax_paid": float(self_assessment_tax_paid),
        }

    @classmethod
    def compute_new_regime(
        cls,
        income: IncomeHeadDetails,
        prepaid_tax: float = 0.0,
        advance_tax: float = 0.0,
        assessment_year: str = "2025-26",
        filing_date: Optional[str] = None,
        due_date: Optional[str] = None,
        advance_tax_installments: Optional[Dict[str, float]] = None,
        self_assessment_tax: float = 0.0,
        deductions: Optional[DeductionsDetail] = None,
    ) -> TaxComputationResult:
        """Computes tax under Section 115BAC New Tax Regime (AY 2024-25 / 2025-26 / 2026-27)."""
        law = assert_statutory_period_supported(assessment_year)
        norm_ay = law.assessment_year

        # Sec 115BAC(2) + CYLA/BFLA/CFL: Multi-property HP & Capital Gains loss set-off
        loss_res_new = cls.evaluate_loss_setoff_and_carryforward(income, is_new_regime=True, assessment_year=norm_ay)
        effective_hp = loss_res_new["effective_hp_head"]
        eff_total_cg = loss_res_new["post_setoff_total_cg"] if (income.house_properties or income.brought_forward_losses or income.capital_gains_scrips_112a or income.stcg_111a < 0 or income.stcg_slab < 0 or income.ltcg_112a < 0 or income.ltcg_112 < 0) else max(0.0, income.total_capital_gains)
        fp_ded = cls._compute_family_pension_deduction(income.family_pension_income, norm_ay, is_new_regime=True)
        other_src_gross = max(
            income.total_other_sources,
            round(income.savings_interest + income.fd_interest + income.dividend_income + income.other_sources_misc + income.family_pension_income, 2),
        )
        effective_other_sources = max(0.0, round(other_src_gross - fp_ded, 2))
        itr3_res_new = cls.evaluate_itr3_business_and_depreciation(income, is_new_regime=True, assessment_year=norm_ay)
        effective_pgbp = itr3_res_new["adjusted_pgbp_profit"] if (income.depreciation_blocks or income.business_adjustments_oi) else income.income_pgbp
        vda_res = cls.evaluate_vda_115bbh(income)
        sec115ad_res = cls.evaluate_sec_115ad(income, norm_ay)
        gross_income = (
            income.income_salaries
            + effective_hp
            + effective_pgbp
            + eff_total_cg
            + effective_other_sources
            + vda_res["taxable_vda_income"]
            + sec115ad_res["taxable_total"]
        )

        # Standard deduction + Employer NPS u/s 80CCD(2) allowable u/s 115BAC(2)
        std_ded = 0.0
        if income.income_salaries > 0:
            std_ded = min(income.income_salaries, law.new_regime_standard_deduction)
        emp_nps_80ccd2 = cls._compute_80ccd2_eligible(income, deductions, norm_ay, is_new_regime=True)

        # Chapter VI-A deductions cannot reduce VDA u/s 115BBH or special-rate CG/115AD
        non_vda_gross = max(0.0, gross_income - vda_res["taxable_vda_income"])
        total_deductions = min(non_vda_gross, std_ded + emp_nps_80ccd2)
        taxable_income = cls._round_sec_288b(max(0.0, gross_income - total_deductions))

        # Separate normal slab-rate taxable income from special-rate CG (111A/112A/112), VDA (115BBH) & FII (115AD)
        special_cg_total, special_rate_cg_tax = cls._compute_special_cg_tax(
            income,
            norm_ay,
            cg_override={
                "stcg_111a": loss_res_new["post_setoff_stcg_111a"],
                "ltcg_112a": loss_res_new["post_setoff_ltcg_112a"],
                "ltcg_112": loss_res_new["post_setoff_ltcg_112"],
            },
        )
        special_all_total = round(special_cg_total + vda_res["taxable_vda_income"] + sec115ad_res["taxable_total"], 2)
        special_all_tax = round(special_rate_cg_tax + vda_res["vda_tax_115bbh_30pct"] + sec115ad_res["total_tax"], 2)
        slab_taxable_income = max(0.0, taxable_income - special_all_total)

        # Compute basic slab tax using AY-versioned slabs
        slabs = law.new_regime_slabs
        eff_slab_inc = slab_taxable_income if special_all_total > 0 else taxable_income
        slab_tax, slab_trace = cls.calculate_basic_tax_slabs_with_trace(eff_slab_inc, slabs)
        basic_tax = round(slab_tax + special_all_tax, 2)

        # Rebate under Section 87A applies strictly to normal slab-rate tax (special-rate 111A/112A/115BBH/115AD excluded),
        # with statutory marginal relief under proviso to Section 87A(1A).
        rebate_87a = 0.0
        threshold = law.rebate_87a_new_threshold
        if taxable_income <= threshold:
            rebate_87a = min(slab_tax, law.rebate_87a_new_max)
        else:
            diff = taxable_income - threshold
            if slab_tax > diff:
                rebate_87a = round(max(0.0, slab_tax - diff), 2)

        tax_after_rebate = round(max(0.0, slab_tax - rebate_87a) + special_all_tax, 2)
        div_capped_tax = cls._compute_dividend_capped_tax(eff_slab_inc, max(0.0, slab_tax - rebate_87a), income.dividend_income, slabs)

        # Surcharge with Marginal Relief (Capped at 25% under New Regime, 15% on CG & Dividends)
        surcharge = cls._calculate_surcharge_with_marginal_relief(
            taxable_income=taxable_income,
            tax_after_rebate=tax_after_rebate,
            slabs=slabs,
            surcharge_slabs=settings.SURCHARGE_SLABS_NEW_REGIME,
            special_cg_tax=round(special_rate_cg_tax + sec115ad_res["cg_part_tax"], 2),
            slab_tax_income=slab_taxable_income if special_all_total > 0 else None,
            capped_15pct_slab_tax=div_capped_tax,
        )

        # Health & Education Cess @ 4% on (Tax + Surcharge)
        cess = round((tax_after_rebate + surcharge) * law.cess_rate, 2)
        tax_before_rounding = round(tax_after_rebate + surcharge + cess, 2)
        total_liability = round(tax_before_rounding)
        raw_relief_89 = float(getattr(deductions, "relief_us_89", 0.0) or 0.0) if deductions else 0.0
        relief_89 = (
            min(max(0.0, round(raw_relief_89, 2)), float(total_liability))
            if (income.income_salaries > 0 or income.family_pension_income > 0)
            else 0.0
        )
        net_liability_after_89 = max(0.0, float(total_liability) - relief_89)
        rounded_base_liability = cls._round_sec_288b(net_liability_after_89)
        f10e_ok = bool(deductions and (getattr(deductions, "form_10e_filed", False) or getattr(deductions, "form_10e_ack_number", None)))
        relief_89_source = (
            (getattr(deductions, "relief_us_89_source", None) or ("CA_MANUAL_VERIFIED" if f10e_ok else "UNVERIFIED_MANUAL_PENDING_FORM_10E"))
            if relief_89 > 0
            else "NONE"
        )
        form_10e_warn = (
            f"Section 89(1) relief (₹{relief_89:,.0f}) requires mandatory Form 10E filing & acknowledgement prior to ITR submission (Rule 21AA)."
            if (relief_89 > 0 and not f10e_ok)
            else None
        )

        fee_res = cls.compute_interest_and_late_fee(
            assessment_year=assessment_year,
            total_tax_liability=net_liability_after_89,
            tds_tcs_credit=prepaid_tax,
            advance_tax_paid=advance_tax,
            taxable_income=taxable_income,
            filing_date=filing_date,
            due_date=due_date,
            advance_tax_installments=advance_tax_installments,
            self_assessment_tax_paid=self_assessment_tax,
        )

        # Net Tax / Refund (Round to nearest 10 as per Section 288B)
        total_prepaid = round(prepaid_tax + advance_tax + self_assessment_tax, 2)
        net_balance = net_liability_after_89 + fee_res["total_interest_and_fee"] - total_prepaid
        net_rounded = cls._round_sec_288b(net_balance)

        is_refund = net_rounded < 0
        refund_amount = abs(net_rounded) if is_refund else 0.0
        tax_due = net_rounded if not is_refund else 0.0
        eff_rate = round((net_liability_after_89 / gross_income * 100), 2) if gross_income > 0 else 0.0
        interest_note = (
            f"Tax ₹{rounded_base_liability:,.0f} + Sec 234A/B/C/F ₹{fee_res['total_interest_and_fee']:,.0f} "
            f"less prepaid tax ₹{total_prepaid:,.0f} yields net {'payable' if not is_refund else 'refund'} ₹{abs(net_rounded):,.0f}."
            if fee_res["resolved"]
            else (
                f"Base tax liability (Sec 288B rounded: ₹{rounded_base_liability:,.0f}; exact before rounding: ₹{tax_before_rounding:,.2f}) "
                f"less prepaid TDS/TCS ₹{total_prepaid:,.0f} yields remaining base tax {'payable' if not is_refund else 'refund'} ₹{abs(net_rounded):,.0f}. "
                "Sections 234A/234B/234C interest, Section 234F late fee, filing date, and additional self-assessment challans are UNRESOLVED and NOT treated as final portal payable balance."
            )
        )

        return TaxComputationResult(
            regime=TaxRegimeEnum.NEW_REGIME_115BAC,
            assessment_year=assessment_year,
            gross_total_income=gross_income,
            total_deductions=total_deductions,
            total_taxable_income=taxable_income,
            basic_tax=basic_tax,
            rebate_87a=rebate_87a,
            tax_after_rebate=tax_after_rebate,
            surcharge=surcharge,
            health_and_education_cess=cess,
            total_tax_liability=float(total_liability),
            family_pension_deduction=fp_ded,
            deduction_80ccd_2=emp_nps_80ccd2,
            relief_us_89=relief_89,
            relief_us_89_source=relief_89_source,
            form_10e_warning=form_10e_warn,
            tax_after_relief_89=float(net_liability_after_89),
            tds_tcs_credit=prepaid_tax,
            advance_tax_paid=advance_tax,
            self_assessment_tax_paid=float(self_assessment_tax),
            total_prepaid_tax=total_prepaid,
            net_tax_payable_or_refund=float(net_rounded),
            effective_tax_rate=eff_rate,
            is_refund=is_refund,
            refund_amount=float(refund_amount),
            tax_due_amount=float(tax_due),
            tax_before_rounding=float(tax_before_rounding),
            rounded_base_tax_liability=float(rounded_base_liability),
            base_tax_payable_before_interest_fees=float(cls._round_sec_288b(max(0.0, net_liability_after_89 - total_prepaid))),
            statutory_version_id=law.statutory_version_id,
            slab_trace=slab_trace,
            interest_234a=fee_res["interest_234a"],
            interest_234b=fee_res["interest_234b"],
            interest_234c=fee_res["interest_234c"],
            late_fee_234f=fee_res["late_fee_234f"],
            total_interest_and_fee=fee_res["total_interest_and_fee"],
            presumptive_summary=cls.evaluate_presumptive_income(income, assessment_year),
            loss_setoff_summary=loss_res_new,
            itr3_business_summary={**itr3_res_new, "manufacturing_account": cls.evaluate_manufacturing_account(income), "sec_115ad": sec115ad_res, "vda_115bbh": vda_res},
            special_rate_income_tax=special_all_tax,
            vda_taxable_income=vda_res["taxable_vda_income"],
            vda_tax_115bbh=vda_res["vda_tax_115bbh_30pct"],
            vda_disallowed_loss=vda_res["disallowed_loss"],
            sec_115ad_tax=sec115ad_res["total_tax"],
            interest_fee_status=fee_res["interest_fee_status"],
            unresolved_adjustments_note=interest_note,
        )

    @classmethod
    def compute_old_regime(
        cls,
        income: IncomeHeadDetails,
        deductions: DeductionsDetail,
        prepaid_tax: float = 0.0,
        advance_tax: float = 0.0,
        assessment_year: str = "2025-26",
        dob_or_doi: Optional[str] = None,
        taxpayer_age: Optional[int] = None,
        filing_date: Optional[str] = None,
        due_date: Optional[str] = None,
        advance_tax_installments: Optional[Dict[str, float]] = None,
        self_assessment_tax: float = 0.0,
    ) -> TaxComputationResult:
        """Computes tax under Old Tax Regime with age-based slabs, separate Self/Parents 80D, 80CCD(2), 80TTB, 80U, Sec 89, and special CG rates."""
        law = assert_statutory_period_supported(assessment_year)
        norm_ay = law.assessment_year
        resolved_age = taxpayer_age if taxpayer_age is not None else resolve_taxpayer_age(dob_or_doi, norm_ay)
        slabs, age_bracket = get_old_regime_slabs_for_age(resolved_age)

        # Sec 71(3A) + CYLA/BFLA/CFL: Multi-property HP & Capital Gains loss set-off
        loss_res_old = cls.evaluate_loss_setoff_and_carryforward(income, is_new_regime=False, assessment_year=norm_ay)
        effective_hp_old = loss_res_old["effective_hp_head"]
        eff_total_cg_old = loss_res_old["post_setoff_total_cg"] if (income.house_properties or income.brought_forward_losses or income.capital_gains_scrips_112a or income.stcg_111a < 0 or income.stcg_slab < 0 or income.ltcg_112a < 0 or income.ltcg_112 < 0) else max(0.0, income.total_capital_gains)
        fp_ded_old = cls._compute_family_pension_deduction(income.family_pension_income, norm_ay, is_new_regime=False)
        other_src_gross_old = max(
            income.total_other_sources,
            round(income.savings_interest + income.fd_interest + income.dividend_income + income.other_sources_misc + income.family_pension_income, 2),
        )
        effective_other_sources_old = max(0.0, round(other_src_gross_old - fp_ded_old, 2))
        itr3_res_old = cls.evaluate_itr3_business_and_depreciation(income, is_new_regime=False, assessment_year=norm_ay)
        effective_pgbp_old = itr3_res_old["adjusted_pgbp_profit"] if (income.depreciation_blocks or income.business_adjustments_oi) else income.income_pgbp
        vda_res_old = cls.evaluate_vda_115bbh(income)
        sec115ad_res_old = cls.evaluate_sec_115ad(income, norm_ay)
        gross_income = (
            income.income_salaries
            + effective_hp_old
            + effective_pgbp_old
            + eff_total_cg_old
            + effective_other_sources_old
            + vda_res_old["taxable_vda_income"]
            + sec115ad_res_old["taxable_total"]
        )

        # Standard deduction (₹50,000 for salaried in Old Regime)
        std_ded = min(income.income_salaries, law.old_regime_standard_deduction) if income.income_salaries > 0 else 0.0

        # Separate special-rate Capital Gains (111A / 112A / 112) upfront so Chapter VI-A never offsets CG/VDA/115AD
        special_cg_total, special_rate_cg_tax = cls._compute_special_cg_tax(
            income,
            norm_ay,
            cg_override={
                "stcg_111a": loss_res_old["post_setoff_stcg_111a"],
                "ltcg_112a": loss_res_old["post_setoff_ltcg_112a"],
                "ltcg_112": loss_res_old["post_setoff_ltcg_112"],
            },
        )
        special_all_total_old = round(special_cg_total + vda_res_old["taxable_vda_income"] + sec115ad_res_old["taxable_total"], 2)
        special_all_tax_old = round(special_rate_cg_tax + vda_res_old["vda_tax_115bbh_30pct"] + sec115ad_res_old["total_tax"], 2)

        # Chapter VI-A allowable limits (80CCD(2), 80D, 80DD, 80G, 80GGA, 80TTB/80TTA, 80U) — never against special-rate incomes
        normal_gti_old = max(0.0, gross_income - special_all_total_old)
        c_80c = min(deductions.sec_80c, settings.MAX_80C_LIMIT)
        c_80ccd = min(deductions.sec_80ccd_1b_nps, settings.MAX_80CCD_1B_NPS_LIMIT)
        c_80ccd2 = cls._compute_80ccd2_eligible(income, deductions, norm_ay, is_new_regime=False)
        c_80d = cls._compute_80d_eligible(deductions, resolved_age)
        if resolved_age is not None and resolved_age >= 60:
            senior_int_base = max(income.savings_interest + income.fd_interest, deductions.sec_80tta_ttb_interest)
            c_80tta_ttb = min(senior_int_base, settings.MAX_80TTB_SENIOR_INTEREST_LIMIT)
        else:
            c_80tta_ttb = min(income.savings_interest, settings.MAX_80TTA_SAVINGS_LIMIT)

        rem_before_dd_u_g = max(0.0, normal_gti_old - std_ded - deductions.professional_tax - (c_80c + c_80ccd + c_80ccd2 + c_80d + c_80tta_ttb + deductions.sec_80e_education_loan))
        res_80dd = cls._compute_80dd_eligible(deductions, rem_before_dd_u_g)
        c_80dd = res_80dd["eligible"]
        c_80u = cls._compute_80u_eligible(deductions, max(0.0, rem_before_dd_u_g - c_80dd))
        res_80gga = cls._compute_80gga_eligible(
            deductions,
            max(0.0, rem_before_dd_u_g - c_80dd - c_80u),
            has_pgbp_income=effective_pgbp_old > 0,
        )
        c_80gga = res_80gga["eligible"]
        agti_for_80g = max(0.0, rem_before_dd_u_g - c_80dd - c_80u - c_80gga)
        res_80g = cls._compute_80g_eligible(deductions, agti_for_80g)
        c_80g = res_80g["eligible"]

        total_via = (
            c_80c
            + c_80ccd
            + c_80ccd2
            + c_80d
            + c_80dd
            + c_80u
            + c_80tta_ttb
            + deductions.sec_80e_education_loan
            + c_80gga
            + c_80g
        )
        total_deductions = min(normal_gti_old, std_ded + deductions.professional_tax + total_via)

        taxable_income = cls._round_sec_288b(max(0.0, gross_income - total_deductions))
        slab_taxable_income = max(0.0, taxable_income - special_all_total_old)
        eff_slab_inc_old = slab_taxable_income if special_all_total_old > 0 else taxable_income
        slab_tax, slab_trace = cls.calculate_basic_tax_slabs_with_trace(eff_slab_inc_old, slabs)
        basic_tax = round(slab_tax + special_all_tax_old, 2)

        # Rebate 87A (Old Regime threshold: ₹5,00,000; Max rebate: ₹12,500; special-rate 112A/115BBH/115AD excluded)
        rebate_87a = 0.0
        if taxable_income <= law.rebate_87a_old_threshold:
            rebate_87a = min(slab_tax, law.rebate_87a_old_max)

        tax_after_rebate = round(max(0.0, slab_tax - rebate_87a) + special_all_tax_old, 2)
        div_capped_tax_old = cls._compute_dividend_capped_tax(eff_slab_inc_old, max(0.0, slab_tax - rebate_87a), income.dividend_income, slabs)

        # Surcharge with Marginal Relief (Up to 37% in Old Regime for >5 Cr, capped at 15% on CG & Dividends)
        surcharge = cls._calculate_surcharge_with_marginal_relief(
            taxable_income=taxable_income,
            tax_after_rebate=tax_after_rebate,
            slabs=slabs,
            surcharge_slabs=settings.SURCHARGE_SLABS_OLD_REGIME,
            special_cg_tax=round(special_rate_cg_tax + sec115ad_res_old["cg_part_tax"], 2),
            slab_tax_income=slab_taxable_income if special_all_total_old > 0 else None,
            capped_15pct_slab_tax=div_capped_tax_old,
        )

        cess = round((tax_after_rebate + surcharge) * law.cess_rate, 2)
        tax_before_rounding = round(tax_after_rebate + surcharge + cess, 2)
        total_liability = round(tax_before_rounding)
        raw_relief_89_old = float(getattr(deductions, "relief_us_89", 0.0) or 0.0)
        relief_89_old = (
            min(max(0.0, round(raw_relief_89_old, 2)), float(total_liability))
            if (income.income_salaries > 0 or income.family_pension_income > 0)
            else 0.0
        )
        net_liability_after_89_old = max(0.0, float(total_liability) - relief_89_old)
        rounded_base_liability = cls._round_sec_288b(net_liability_after_89_old)
        f10e_ok_old = bool(getattr(deductions, "form_10e_filed", False) or getattr(deductions, "form_10e_ack_number", None))
        relief_89_source_old = (
            (getattr(deductions, "relief_us_89_source", None) or ("CA_MANUAL_VERIFIED" if f10e_ok_old else "UNVERIFIED_MANUAL_PENDING_FORM_10E"))
            if relief_89_old > 0
            else "NONE"
        )
        form_10e_warn_old = (
            f"Section 89(1) relief (₹{relief_89_old:,.0f}) requires mandatory Form 10E filing & acknowledgement prior to ITR submission (Rule 21AA)."
            if (relief_89_old > 0 and not f10e_ok_old)
            else None
        )
        has_80u_cert = bool(getattr(deductions, "sec_80u_certificate_ref", None) or getattr(deductions, "sec_80u_udid_number", None))
        sec_80u_warn = (
            f"Section 80U deduction (₹{c_80u:,.0f}) requires valid Form 10-IA / CMHO disability certificate or UDID reference."
            if (c_80u > 0 and not has_80u_cert)
            else None
        )

        fee_res = cls.compute_interest_and_late_fee(
            assessment_year=assessment_year,
            total_tax_liability=net_liability_after_89_old,
            tds_tcs_credit=prepaid_tax,
            advance_tax_paid=advance_tax,
            taxable_income=taxable_income,
            filing_date=filing_date,
            due_date=due_date,
            advance_tax_installments=advance_tax_installments,
            self_assessment_tax_paid=self_assessment_tax,
        )

        total_prepaid = round(prepaid_tax + advance_tax + self_assessment_tax, 2)
        net_balance = net_liability_after_89_old + fee_res["total_interest_and_fee"] - total_prepaid
        net_rounded = cls._round_sec_288b(net_balance)

        is_refund = net_rounded < 0
        refund_amount = abs(net_rounded) if is_refund else 0.0
        tax_due = net_rounded if not is_refund else 0.0
        eff_rate = round((net_liability_after_89_old / gross_income * 100), 2) if gross_income > 0 else 0.0
        interest_note = (
            f"Tax ₹{rounded_base_liability:,.0f} + Sec 234A/B/C/F ₹{fee_res['total_interest_and_fee']:,.0f} "
            f"less prepaid tax ₹{total_prepaid:,.0f} yields net {'payable' if not is_refund else 'refund'} ₹{abs(net_rounded):,.0f}."
            if fee_res["resolved"]
            else (
                f"Base tax liability (Sec 288B rounded: ₹{rounded_base_liability:,.0f}; exact before rounding: ₹{tax_before_rounding:,.2f}) "
                f"less prepaid TDS/TCS ₹{total_prepaid:,.0f} yields remaining base tax {'payable' if not is_refund else 'refund'} ₹{abs(net_rounded):,.0f}. "
                "Sections 234A/234B/234C interest, Section 234F late fee, filing date, and additional self-assessment challans are UNRESOLVED and NOT treated as final portal payable balance."
            )
        )

        return TaxComputationResult(
            regime=TaxRegimeEnum.OLD_REGIME,
            assessment_year=assessment_year,
            gross_total_income=gross_income,
            total_deductions=total_deductions,
            total_taxable_income=taxable_income,
            basic_tax=basic_tax,
            rebate_87a=rebate_87a,
            tax_after_rebate=tax_after_rebate,
            surcharge=surcharge,
            health_and_education_cess=cess,
            total_tax_liability=float(total_liability),
            family_pension_deduction=fp_ded_old,
            deduction_80ccd_2=c_80ccd2,
            deduction_80d_eligible=c_80d,
            deduction_80dd_eligible=c_80dd,
            deduction_80g_eligible=c_80g,
            deduction_80gga_eligible=c_80gga,
            deduction_80u_eligible=c_80u,
            vda_taxable_income=vda_res_old["taxable_vda_income"],
            vda_tax_115bbh=vda_res_old["vda_tax_115bbh_30pct"],
            vda_disallowed_loss=vda_res_old["disallowed_loss"],
            sec_115ad_tax=sec115ad_res_old["total_tax"],
            relief_us_89=relief_89_old,
            relief_us_89_source=relief_89_source_old,
            form_10e_warning=form_10e_warn_old,
            sec_80u_certificate_warning=sec_80u_warn,
            tax_after_relief_89=float(net_liability_after_89_old),
            tds_tcs_credit=prepaid_tax,
            advance_tax_paid=advance_tax,
            self_assessment_tax_paid=float(self_assessment_tax),
            total_prepaid_tax=total_prepaid,
            net_tax_payable_or_refund=float(net_rounded),
            effective_tax_rate=eff_rate,
            is_refund=is_refund,
            refund_amount=float(refund_amount),
            tax_due_amount=float(tax_due),
            tax_before_rounding=float(tax_before_rounding),
            rounded_base_tax_liability=float(rounded_base_liability),
            base_tax_payable_before_interest_fees=float(cls._round_sec_288b(max(0.0, net_liability_after_89_old - total_prepaid))),
            statutory_version_id=law.statutory_version_id,
            taxpayer_age_used=resolved_age,
            age_bracket_label=age_bracket,
            slab_trace=slab_trace,
            interest_234a=fee_res["interest_234a"],
            interest_234b=fee_res["interest_234b"],
            interest_234c=fee_res["interest_234c"],
            late_fee_234f=fee_res["late_fee_234f"],
            total_interest_and_fee=fee_res["total_interest_and_fee"],
            presumptive_summary=cls.evaluate_presumptive_income(income, assessment_year),
            loss_setoff_summary=loss_res_old,
            itr3_business_summary={**itr3_res_old, "manufacturing_account": cls.evaluate_manufacturing_account(income), "sec_115ad": sec115ad_res_old, "vda_115bbh": vda_res_old, "sec_80g_detail": res_80g, "sec_80gga_detail": res_80gga, "sec_80dd_detail": res_80dd},
            special_rate_income_tax=special_all_tax_old,
            interest_fee_status=fee_res["interest_fee_status"],
            unresolved_adjustments_note=interest_note,
        )

    @classmethod
    def compare_and_optimize(
        cls,
        client_pan: str,
        client_name: str,
        income: IncomeHeadDetails,
        deductions: Optional[DeductionsDetail] = None,
        prepaid_tax: float = 0.0,
        advance_tax: float = 0.0,
        assessment_year: str = "2025-26",
        dob_or_doi: Optional[str] = None,
        taxpayer_age: Optional[int] = None,
        filing_date: Optional[str] = None,
        due_date: Optional[str] = None,
        advance_tax_installments: Optional[Dict[str, float]] = None,
        self_assessment_tax: float = 0.0,
    ) -> RegimeComparisonResult:
        """Runs side-by-side computation of New vs Old Regime and selects optimal statutory regime."""
        assert_statutory_period_supported(assessment_year)
        if deductions is None:
            deductions = DeductionsDetail()

        new_res = cls.compute_new_regime(
            income=income,
            prepaid_tax=prepaid_tax,
            advance_tax=advance_tax,
            assessment_year=assessment_year,
            filing_date=filing_date,
            due_date=due_date,
            advance_tax_installments=advance_tax_installments,
            self_assessment_tax=self_assessment_tax,
            deductions=deductions,
        )

        old_res = cls.compute_old_regime(
            income=income,
            deductions=deductions,
            prepaid_tax=prepaid_tax,
            advance_tax=advance_tax,
            assessment_year=assessment_year,
            dob_or_doi=dob_or_doi,
            taxpayer_age=taxpayer_age,
            filing_date=filing_date,
            due_date=due_date,
            advance_tax_installments=advance_tax_installments,
            self_assessment_tax=self_assessment_tax,
        )

        # Determine optimal regime (lower total liability)
        if new_res.total_tax_liability <= old_res.total_tax_liability:
            rec = TaxRegimeEnum.NEW_REGIME_115BAC
            savings = old_res.total_tax_liability - new_res.total_tax_liability
            reason = (
                f"New Tax Regime (Sec 115BAC) is optimal: saves ₹{savings:,.2f} over Old Regime. "
                f"The enhanced Standard Deduction of ₹{new_res.total_deductions:,.0f} (AY {assessment_year}) "
                f"and wider concessional slabs (5%-20%) yield lower net tax liability than available Old Regime deductions."
            )
        else:
            rec = TaxRegimeEnum.OLD_REGIME
            savings = new_res.total_tax_liability - old_res.total_tax_liability
            reason = (
                f"Old Tax Regime is optimal: Chapter VI-A deductions and allowances (₹{old_res.total_deductions:,.2f}) "
                f"reduce net taxable income to ₹{old_res.total_taxable_income:,.2f}, saving ₹{savings:,.2f} over New Regime."
            )

        # Flag missing information requiring CA verification
        missing_flags = []
        if deductions.sec_80d_health > 0:
            missing_flags.append(
                "Verify Section 80D health insurance premium payment mode (cash ineligible except preventive checkup max ₹5,000)."
            )
        if deductions.sec_80c > 0:
            missing_flags.append(
                "Verify Section 80C investment proofs (ELSS statement, PPF deposit receipt, EPF statement, LIC receipts)."
            )
        if income.savings_interest > 10000.0 and deductions.sec_80tta_ttb_interest == 0:
            missing_flags.append(
                "Savings interest exceeds ₹10,000 limit; confirm eligibility for Section 80TTA deduction under Old Regime."
            )
        if prepaid_tax == 0.0 and advance_tax == 0.0:
            missing_flags.append(
                "No prepaid tax credit recorded; verify 26AS/AIS SFT records to ensure all TDS/TCS entries are claimed."
            )
        if new_res.presumptive_summary.get("active"):
            missing_flags.extend(new_res.presumptive_summary.get("violations") or [])
            if rec == TaxRegimeEnum.OLD_REGIME:
                missing_flags.append(
                    "Old Regime elected with Business/Profession income: Form 10-IEA filing acknowledgement before Sec 139(1) due date is mandatory u/s 115BAC(6)."
                )

        breakdown = {
            "income_heads": {
                "salary": income.income_salaries,
                "house_property": income.income_house_property,
                "pgbp": income.income_pgbp,
                "capital_gains": income.total_capital_gains,
                "other_sources": income.total_other_sources,
                "gross_total_income": new_res.gross_total_income,
            },
            "new_regime_steps": {
                "statutory_version_id": new_res.statutory_version_id,
                "standard_deduction": new_res.total_deductions,
                "taxable_income": new_res.total_taxable_income,
                "slab_tax": new_res.basic_tax,
                "slab_trace": new_res.slab_trace,
                "rebate_87a": new_res.rebate_87a,
                "tax_after_rebate": new_res.tax_after_rebate,
                "surcharge": new_res.surcharge,
                "cess_4pct": new_res.health_and_education_cess,
                "tax_before_rounding": new_res.tax_before_rounding,
                "rounded_base_tax_liability": new_res.rounded_base_tax_liability,
                "total_liability": new_res.total_tax_liability,
                "total_prepaid_tax": new_res.total_prepaid_tax,
                "net_tax_payable_or_refund": new_res.net_tax_payable_or_refund,
                "base_tax_payable_before_interest_fees": new_res.base_tax_payable_before_interest_fees,
                "interest_fee_status": new_res.interest_fee_status,
                "unresolved_adjustments_note": new_res.unresolved_adjustments_note,
            },
            "old_regime_steps": {
                "statutory_version_id": old_res.statutory_version_id,
                "standard_deduction": min(income.income_salaries, 50000.0) if income.income_salaries > 0 else 0.0,
                "professional_tax": deductions.professional_tax,
                "chapter_via_deductions": max(
                    0.0,
                    old_res.total_deductions
                    - (50000.0 if income.income_salaries > 0 else 0.0)
                    - deductions.professional_tax,
                ),
                "total_deductions": old_res.total_deductions,
                "taxable_income": old_res.total_taxable_income,
                "slab_tax": old_res.basic_tax,
                "slab_trace": old_res.slab_trace,
                "rebate_87a": old_res.rebate_87a,
                "tax_after_rebate": old_res.tax_after_rebate,
                "surcharge": old_res.surcharge,
                "cess_4pct": old_res.health_and_education_cess,
                "tax_before_rounding": old_res.tax_before_rounding,
                "rounded_base_tax_liability": old_res.rounded_base_tax_liability,
                "total_liability": old_res.total_tax_liability,
                "total_prepaid_tax": old_res.total_prepaid_tax,
                "net_tax_payable_or_refund": old_res.net_tax_payable_or_refund,
                "base_tax_payable_before_interest_fees": old_res.base_tax_payable_before_interest_fees,
                "interest_fee_status": old_res.interest_fee_status,
                "unresolved_adjustments_note": old_res.unresolved_adjustments_note,
            },
        }

        return RegimeComparisonResult(
            client_pan=client_pan,
            client_name=client_name,
            assessment_year=assessment_year,
            new_regime=new_res,
            old_regime=old_res,
            recommended_regime=rec,
            tax_savings=round(savings, 2),
            ca_sign_off_status="PENDING_CA_REVIEW",
            regime_comparison_reason=reason,
            missing_information_flags=missing_flags,
            calculation_breakdown=breakdown,
        )

    @classmethod
    def compute_firm_llp_tax(
        cls,
        *,
        entity_type: str = "PARTNERSHIP_FIRM",
        income: IncomeHeadDetails,
        assessment_year: str = "2026-27",
        prepaid_tax: float = 0.0,
        advance_tax: float = 0.0,
        self_assessment_tax: float = 0.0,
        deductions_vi_a_profit_linked: float = 0.0,
        deduction_35ad: float = 0.0,
        deduction_10aa: float = 0.0,
        amt_credit_bf_115jd: float = 0.0,
    ) -> TaxComputationResult:
        """ITR-5 Statutory Computation (Partnership Firms, LLPs, AOPs, BOIs)."""
        from .entity_tax_engines import compute_itr5_firm_llp_aop_tax
        return compute_itr5_firm_llp_aop_tax(
            entity_type=entity_type,
            income=income,
            assessment_year=assessment_year,
            prepaid_tax=prepaid_tax,
            advance_tax=advance_tax,
            self_assessment_tax=self_assessment_tax,
            deductions_vi_a_profit_linked=deductions_vi_a_profit_linked,
            deduction_35ad=deduction_35ad,
            deduction_10aa=deduction_10aa,
            amt_credit_bf_115jd=amt_credit_bf_115jd,
        )

    @classmethod
    def compute_corporate_tax(
        cls,
        *,
        income: IncomeHeadDetails,
        assessment_year: str = "2026-27",
        corporate_regime: str = "115BAA",
        gross_turnover_prior_2yr: float = 0.0,
        book_profit_115jb: Optional[float] = None,
        mat_credit_bf_115jaa: float = 0.0,
        prepaid_tax: float = 0.0,
        advance_tax: float = 0.0,
        self_assessment_tax: float = 0.0,
        deduction_80jjiaa_or_80m: float = 0.0,
    ) -> TaxComputationResult:
        """ITR-6 Statutory Corporate Tax Computation (115BAA, 115BAB, Normal Domestic, Foreign, MAT 115JB)."""
        from .entity_tax_engines import compute_itr6_corporate_tax
        return compute_itr6_corporate_tax(
            income=income,
            assessment_year=assessment_year,
            corporate_regime=corporate_regime,
            gross_turnover_prior_2yr=gross_turnover_prior_2yr,
            book_profit_115jb=book_profit_115jb,
            mat_credit_bf_115jaa=mat_credit_bf_115jaa,
            prepaid_tax=prepaid_tax,
            advance_tax=advance_tax,
            self_assessment_tax=self_assessment_tax,
            deduction_80jjiaa_or_80m=deduction_80jjiaa_or_80m,
        )

    @classmethod
    def compute_trust_itr7_tax(
        cls,
        *,
        trust_inputs: Dict[str, Any],
        assessment_year: str = "2026-27",
        prepaid_tax: float = 0.0,
        advance_tax: float = 0.0,
        self_assessment_tax: float = 0.0,
    ) -> TaxComputationResult:
        """ITR-7 Statutory Trust / Charitable Institution Tax Computation (11, 12, 12AB, 115BBC, Form 10/9A/10B)."""
        from .entity_tax_engines import compute_itr7_trust_tax
        return compute_itr7_trust_tax(
            trust_inputs=trust_inputs,
            assessment_year=assessment_year,
            prepaid_tax=prepaid_tax,
            advance_tax=advance_tax,
            self_assessment_tax=self_assessment_tax,
        )
