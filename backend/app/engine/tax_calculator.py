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
    def calculate_basic_tax_slabs(income: float, slabs: list) -> float:
        """Calculates slab-based tax for a given taxable income."""
        tax, _ = TaxCalculator.calculate_basic_tax_slabs_with_trace(income, slabs)
        return tax

    @staticmethod
    def _compute_special_cg_tax(income: IncomeHeadDetails, norm_ay: str) -> Tuple[float, float]:
        """Separates special-rate Capital Gains (Sec 111A/112A/112) and computes tax deterministically by AY."""
        special_cg_total = round(income.stcg_111a + income.ltcg_112a + income.ltcg_112, 2)
        stcg_111a_rate = 0.20 if norm_ay in ("2025-26", "2026-27") else 0.15
        ltcg_112a_exempt = 125000.0 if norm_ay in ("2025-26", "2026-27") else 100000.0
        ltcg_112a_taxable = max(0.0, income.ltcg_112a - ltcg_112a_exempt)
        ltcg_112a_rate = 0.125 if norm_ay in ("2025-26", "2026-27") else 0.10
        ltcg_112_rate = 0.125 if norm_ay in ("2025-26", "2026-27") else 0.20
        special_rate_cg_tax = round(
            income.stcg_111a * stcg_111a_rate
            + ltcg_112a_taxable * ltcg_112a_rate
            + income.ltcg_112 * ltcg_112_rate,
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

        # Sec 115BAC(2): House Property loss cannot be set off against Salary/other heads under New Regime
        effective_hp = max(0.0, income.income_house_property)
        fp_ded = cls._compute_family_pension_deduction(income.family_pension_income, norm_ay, is_new_regime=True)
        other_src_gross = max(
            income.total_other_sources,
            round(income.savings_interest + income.fd_interest + income.dividend_income + income.other_sources_misc + income.family_pension_income, 2),
        )
        effective_other_sources = max(0.0, round(other_src_gross - fp_ded, 2))
        gross_income = (
            income.income_salaries
            + effective_hp
            + income.income_pgbp
            + income.total_capital_gains
            + effective_other_sources
        )

        # Standard deduction + Employer NPS u/s 80CCD(2) allowable u/s 115BAC(2)
        std_ded = 0.0
        if income.income_salaries > 0:
            std_ded = min(income.income_salaries, law.new_regime_standard_deduction)
        emp_nps_80ccd2 = cls._compute_80ccd2_eligible(income, deductions, norm_ay, is_new_regime=True)

        # Most Chapter VI-A deductions (80C, 80D, 80TTA, 80U) are disallowable u/s 115BAC(2)
        total_deductions = std_ded + emp_nps_80ccd2
        taxable_income = cls._round_sec_288b(max(0.0, gross_income - total_deductions))

        # Separate normal slab-rate taxable income from special-rate capital gains (Sec 111A / 112A / 112)
        special_cg_total, special_rate_cg_tax = cls._compute_special_cg_tax(income, norm_ay)
        slab_taxable_income = max(0.0, taxable_income - special_cg_total)

        # Compute basic slab tax using AY-versioned slabs
        slabs = law.new_regime_slabs
        eff_slab_inc = slab_taxable_income if special_cg_total > 0 else taxable_income
        slab_tax, slab_trace = cls.calculate_basic_tax_slabs_with_trace(eff_slab_inc, slabs)
        basic_tax = round(slab_tax + special_rate_cg_tax, 2)

        # Rebate under Section 87A applies strictly to normal slab-rate tax (special-rate 111A/112A excluded),
        # with statutory marginal relief under proviso to Section 87A(1A).
        rebate_87a = 0.0
        threshold = law.rebate_87a_new_threshold
        if taxable_income <= threshold:
            rebate_87a = min(slab_tax, law.rebate_87a_new_max)
        else:
            diff = taxable_income - threshold
            if slab_tax > diff:
                rebate_87a = round(max(0.0, slab_tax - diff), 2)

        tax_after_rebate = round(max(0.0, slab_tax - rebate_87a) + special_rate_cg_tax, 2)
        div_capped_tax = cls._compute_dividend_capped_tax(eff_slab_inc, max(0.0, slab_tax - rebate_87a), income.dividend_income, slabs)

        # Surcharge with Marginal Relief (Capped at 25% under New Regime, 15% on CG & Dividends)
        surcharge = cls._calculate_surcharge_with_marginal_relief(
            taxable_income=taxable_income,
            tax_after_rebate=tax_after_rebate,
            slabs=slabs,
            surcharge_slabs=settings.SURCHARGE_SLABS_NEW_REGIME,
            special_cg_tax=special_rate_cg_tax,
            slab_tax_income=slab_taxable_income if special_cg_total > 0 else None,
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

        # Sec 71(3A): Inter-head House Property loss set-off capped at ₹2,00,000 in Old Regime
        effective_hp_old = max(-200000.0, income.income_house_property)
        fp_ded_old = cls._compute_family_pension_deduction(income.family_pension_income, norm_ay, is_new_regime=False)
        other_src_gross_old = max(
            income.total_other_sources,
            round(income.savings_interest + income.fd_interest + income.dividend_income + income.other_sources_misc + income.family_pension_income, 2),
        )
        effective_other_sources_old = max(0.0, round(other_src_gross_old - fp_ded_old, 2))
        gross_income = (
            income.income_salaries
            + effective_hp_old
            + income.income_pgbp
            + income.total_capital_gains
            + effective_other_sources_old
        )

        # Standard deduction (₹50,000 for salaried in Old Regime)
        std_ded = min(income.income_salaries, law.old_regime_standard_deduction) if income.income_salaries > 0 else 0.0

        # Chapter VI-A allowable limits (80CCD(2) govt/other split; separate Self/Parents 80D; 80TTB/80TTA; 80U)
        c_80c = min(deductions.sec_80c, settings.MAX_80C_LIMIT)
        c_80ccd = min(deductions.sec_80ccd_1b_nps, settings.MAX_80CCD_1B_NPS_LIMIT)
        c_80ccd2 = cls._compute_80ccd2_eligible(income, deductions, norm_ay, is_new_regime=False)
        c_80d = cls._compute_80d_eligible(deductions, resolved_age)
        if resolved_age is not None and resolved_age >= 60:
            senior_int_base = max(income.savings_interest + income.fd_interest, deductions.sec_80tta_ttb_interest)
            c_80tta_ttb = min(senior_int_base, settings.MAX_80TTB_SENIOR_INTEREST_LIMIT)
        else:
            c_80tta_ttb = min(income.savings_interest, settings.MAX_80TTA_SAVINGS_LIMIT)

        via_before_80u = (
            c_80c
            + c_80ccd
            + c_80ccd2
            + c_80d
            + c_80tta_ttb
            + deductions.sec_80e_education_loan
            + deductions.sec_80g_donations
        )
        c_80u = cls._compute_80u_eligible(deductions, max(0.0, gross_income - std_ded - deductions.professional_tax - via_before_80u))
        total_via = via_before_80u + c_80u
        total_deductions = std_ded + deductions.professional_tax + total_via

        taxable_income = cls._round_sec_288b(max(0.0, gross_income - total_deductions))

        # Separate special-rate Capital Gains (111A / 112A / 112) from slab income
        special_cg_total, special_rate_cg_tax = cls._compute_special_cg_tax(income, norm_ay)
        slab_taxable_income = max(0.0, taxable_income - special_cg_total)
        eff_slab_inc_old = slab_taxable_income if special_cg_total > 0 else taxable_income
        slab_tax, slab_trace = cls.calculate_basic_tax_slabs_with_trace(eff_slab_inc_old, slabs)
        basic_tax = round(slab_tax + special_rate_cg_tax, 2)

        # Rebate 87A (Old Regime threshold: ₹5,00,000; Max rebate: ₹12,500; special-rate 112A excluded)
        rebate_87a = 0.0
        if taxable_income <= law.rebate_87a_old_threshold:
            rebate_87a = min(slab_tax, law.rebate_87a_old_max)

        tax_after_rebate = round(max(0.0, slab_tax - rebate_87a) + special_rate_cg_tax, 2)
        div_capped_tax_old = cls._compute_dividend_capped_tax(eff_slab_inc_old, max(0.0, slab_tax - rebate_87a), income.dividend_income, slabs)

        # Surcharge with Marginal Relief (Up to 37% in Old Regime for >5 Cr, capped at 15% on CG & Dividends)
        surcharge = cls._calculate_surcharge_with_marginal_relief(
            taxable_income=taxable_income,
            tax_after_rebate=tax_after_rebate,
            slabs=slabs,
            surcharge_slabs=settings.SURCHARGE_SLABS_OLD_REGIME,
            special_cg_tax=special_rate_cg_tax,
            slab_tax_income=slab_taxable_income if special_cg_total > 0 else None,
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
            deduction_80u_eligible=c_80u,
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
