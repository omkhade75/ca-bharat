# Task 3 — Official AY 2026-27 ITR Field Verification Matrix

> **Scope Note:** Local disk bundles official AY 2026-27 CBDT JSON Schemas (`ITR-1_2026_Main_V1.1.json`, `ITR-3_2026_Main_V1.1.json`) verified by SHA-256 (`OfficialSchemaRegistry`). Official government printable PDF form booklets are referenced by portal URL and not bundled locally; `ITR-6` official schema JSON is not bundled locally and remains unverified Corporate Preview only.

## 01_salary — Rahul Sharma (ITR-1 | ITR-1_2026_Main_V1.1 | Bundled Schema Verified: True)
- Schema Path Alignment: **52** verified against official AY 2026-27 JSON Schema, **2** internal/eligibility-only, **0** mismatches.

| Schedule | Official Field Label | Official Field Identifier (`json_schema_path`) | Prepared Value | Source Evidence | Applicability | Status |
|---|---|---|---|---|---|---|
| `PartA_GEN` | Permanent Account Number (PAN) | `ITR.ITR1.PersonalInfo.PAN` | DEMO-01 | Part A — General Information | APPLICABLE | POPULATED |
| `PartA_GEN` | Taxpayer Legal Name | `ITR.ITR1.PersonalInfo.AssesseeName.SurNameOrOrgName` | Rahul Sharma | Part A — General Information | APPLICABLE | POPULATED |
| `PartA_GEN` | Date of Birth / Incorporation (YYYY-MM-DD) | `ITR.ITR1.PersonalInfo.DOB` | MANUAL_INPUT_REQUIRED | Part A — General Information | APPLICABLE | MANUAL_INPUT_REQUIRED |
| `PartA_GEN` | Father's Name (Verification Declaration) | `ITR.ITR1.Verification.Declaration.FatherName` | MANUAL_INPUT_REQUIRED | Part A — General Information | APPLICABLE | MANUAL_INPUT_REQUIRED |
| `PartA_GEN` | Street / Flat / Locality Address | `ITR.ITR1.PersonalInfo.Address.LocalityOrArea` | Demo locality, Pune, Maharashtra | Part A — General Information | APPLICABLE | POPULATED |
| `PartA_GEN` | City / Town / District | `ITR.ITR1.PersonalInfo.Address.CityOrTownOrDistrict` | MISSING | Part A — General Information | APPLICABLE | MISSING |
| `PartA_GEN` | State Code (CBDT 01-37) | `ITR.ITR1.PersonalInfo.Address.StateCode` | 27 | Part A — General Information | APPLICABLE | POPULATED |
| `PartA_GEN` | PIN Code (6 digits) | `ITR.ITR1.PersonalInfo.Address.PinCode` | MISSING | Part A — General Information | APPLICABLE | MISSING |
| `PartA_GEN` | Registered Email | `ITR.ITR1.PersonalInfo.Address.EmailAddress` | MISSING | Part A — General Information | APPLICABLE | MISSING |
| `PartA_GEN` | Mobile Number | `ITR.ITR1.PersonalInfo.Address.MobileNo` | MISSING | Part A — General Information | APPLICABLE | MISSING |
| `FilingStatus` | Residential Status | `ResidentialStatus (Internal CA/Preview)` | RESIDENT | Part A — Filing Status & Regime Option | APPLICABLE | POPULATED |
| `FilingStatus` | Filing Section (139(1)/139(4)) | `ITR.ITR1.FilingStatus.ReturnFileSec` | 139(1) - On or Before Due Date | Part A — Filing Status & Regime Option | APPLICABLE | POPULATED |
| `FilingStatus` | Tax Regime Selection | `ITR.ITR1.FilingStatus.OptOutNewTaxRegime` | NEW_REGIME_115BAC | Part A — Filing Status & Regime Option | APPLICABLE | POPULATED |
| `FilingStatus` | Assessment Year / Tax Year | `ITR.ITR1.Form_ITR1.AssessmentYear` | AY 2026-27 (1961_AY2026_27) | Part A — Filing Status & Regime Option | APPLICABLE | POPULATED |
| `Schedule_S` | Salary u/s 17(1) | `ITR.ITR1.ITR1_IncomeDeductions.Salary` | 960000 | form16_part_b.pdf (p.1) | APPLICABLE | POPULATED |
| `Schedule_S` | Value of Perquisites u/s 17(2) | `ITR.ITR1.ITR1_IncomeDeductions.PerquisitesValue` | 0 | form16_part_b.pdf (p.1) | APPLICABLE | POPULATED |
| `Schedule_S` | Exempt Allowances u/s 10 (HRA/LTA) | `ITR.ITR1.ITR1_IncomeDeductions.AllwncExemptUs10.TotalAllwncExemptUs10` | 0 | form16_part_b.pdf (p.1) | APPLICABLE | POPULATED |
| `Schedule_S` | Standard Deduction u/s 16(ia) | `ITR.ITR1.ITR1_IncomeDeductions.DeductionUs16ia` | 75000 | form16_part_b.pdf (p.1) | APPLICABLE | POPULATED |
| `Schedule_S` | Professional Tax u/s 16(iii) | `ITR.ITR1.ITR1_IncomeDeductions.ProfessionalTaxUs16iii` | 0 | form16_part_b.pdf (p.1) | APPLICABLE | POPULATED |
| `Schedule_S` | Income Chargeable under Head Salaries | `ITR.ITR1.ITR1_IncomeDeductions.IncomeFromSal` | 885000 | Schedule S — Details of Income from Salary | APPLICABLE | POPULATED |
| `Schedule_HP` | Gross Annual Rent Received | `ITR.ITR1.ITR1_IncomeDeductions.PropertyDetails[].Rentdetails.AnnualLetableValue` | 0 | Schedule HP — Details of Income from House Property | NOT_APPLICABLE | NOT_APPLICABLE |
| `Schedule_HP` | Municipal Taxes Paid | `ITR.ITR1.ITR1_IncomeDeductions.PropertyDetails[].Rentdetails.LocalTaxes` | NOT_APPLICABLE | Schedule HP — Details of Income from House Property | NOT_APPLICABLE | NOT_APPLICABLE |
| `Schedule_HP` | Home Loan Interest u/s 24(b) | `ITR.ITR1.ITR1_IncomeDeductions.PropertyDetails[].Rentdetails.IntOnBorwCap` | 0 | Schedule HP — Details of Income from House Property | NOT_APPLICABLE | NOT_APPLICABLE |
| `Schedule_HP` | Net Income / (Loss) from House Property | `ITR.ITR1.ITR1_IncomeDeductions.TotalIncomeChargeableUnHP` | 0 | Schedule HP — Details of Income from House Property | APPLICABLE | POPULATED |
| `Schedule_OS` | Savings Bank Interest | `ITR.ITR1.ITR1_IncomeDeductions.OthersInc.OthersIncDtlsOthSrc[].OthSrcOthAmount` | 0 | ais.pdf (p.1) | APPLICABLE | POPULATED |
| `Schedule_OS` | Fixed Deposit / Other Interest | `ITR.ITR1.ITR1_IncomeDeductions.OthersInc.OthersIncDtlsOthSrc[].OthSrcOthAmount` | 0 | ais.pdf (p.1) | APPLICABLE | POPULATED |
| `Schedule_OS` | Dividend Income | `ITR.ITR1.ITR1_IncomeDeductions.OthersInc.OthersIncDtlsOthSrc[].DividendInc.DateRange.Upto15Of6` | 0 | ais.pdf (p.1) | APPLICABLE | POPULATED |
| `Schedule_OS` | Total Income from Other Sources | `ITR.ITR1.ITR1_IncomeDeductions.IncomeOthSrc` | 0 | Schedule OS — Income from Other Sources | APPLICABLE | POPULATED |
| `Schedule_VIA` | Section 80C (PPF, ELSS, LIC, EPF) | `ITR.ITR1.ITR1_IncomeDeductions.UsrDeductUndChapVIA.Section80C` | 0 | form16_part_b.pdf (p.1) | APPLICABLE | POPULATED |
| `Schedule_VIA` | Section 80CCD(1B) NPS | `ITR.ITR1.ITR1_IncomeDeductions.UsrDeductUndChapVIA.Section80CCD1B` | 0 | form16_part_b.pdf (p.1) | APPLICABLE | POPULATED |
| `Schedule_VIA` | Section 80D Health Insurance | `ITR.ITR1.ITR1_IncomeDeductions.UsrDeductUndChapVIA.Section80D` | 0 | form16_part_b.pdf (p.1) | APPLICABLE | POPULATED |
| `Schedule_VIA` | Section 80TTA/80TTB Interest Deduction | `ITR.ITR1.ITR1_IncomeDeductions.UsrDeductUndChapVIA.Section80TTA` | 0 | ais.pdf (p.1) | APPLICABLE | POPULATED |
| `Schedule_TaxesPaid` | TDS on Salary (Sec 192 / Form 16) | `ITR.ITR1.TDSonSalaries.TotalTDSonSalaries` | 48000 | form26as.pdf (p.1) | APPLICABLE | POPULATED |
| `Schedule_TaxesPaid` | TDS Non-Salary (194A / 194J / Other) | `ITR.ITR1.TDSonOthThanSals.TotalTDSonOthThanSals` | 0 | form26as.pdf (p.1) | APPLICABLE | POPULATED |
| `Schedule_TaxesPaid` | TCS Collected (Form 26AS) | `ITR.ITR1.ScheduleTCS.TotalSchTCS` | 0 | form26as.pdf (p.1) | APPLICABLE | POPULATED |
| `Schedule_TaxesPaid` | Advance Tax Paid | `ITR.ITR1.TaxPaid.TaxesPaid.AdvanceTax` | 0 | form26as.pdf (p.1) | APPLICABLE | POPULATED |
| `Schedule_TaxesPaid` | Self-Assessment Tax Paid | `ITR.ITR1.TaxPaid.TaxesPaid.SelfAssessmentTax` | 0 | form26as.pdf (p.1) | APPLICABLE | POPULATED |
| `Schedule_TaxesPaid` | Total Prepaid Taxes | `ITR.ITR1.TaxPaid.TaxesPaid.TotalTaxesPaid` | 48000 | Schedule TDS / TCS / IT — Taxes Paid | APPLICABLE | POPULATED |
| `PartB_TI` | Gross Total Income (5 Heads) | `ITR.ITR1.ITR1_IncomeDeductions.GrossTotIncome` | 960000 | Part B-TI — Computation of Total Income | APPLICABLE | POPULATED |
| `PartB_TI` | Total Deductions Allowed (Chosen Regime) | `ITR.ITR1.ITR1_IncomeDeductions.DeductUndChapVIA.TotalChapVIADeductions` | 75000 | Part B-TI — Computation of Total Income | APPLICABLE | POPULATED |
| `PartB_TI` | Net Taxable Total Income (Sec 288A) | `ITR.ITR1.ITR1_IncomeDeductions.TotalIncome` | 885000 | Part B-TI — Computation of Total Income | APPLICABLE | POPULATED |
| `PartB_TTI` | Tax Payable on Total Income | `ITR.ITR1.ITR1_TaxComputation.TotalTaxPayable` | 28500 | Part B-TTI — Computation of Tax Liability | APPLICABLE | POPULATED |
| `PartB_TTI` | Rebate u/s 87A | `ITR.ITR1.ITR1_TaxComputation.Rebate87A` | 28500 | Part B-TTI — Computation of Tax Liability | APPLICABLE | POPULATED |
| `PartB_TTI` | Health & Education Cess (4%) | `ITR.ITR1.ITR1_TaxComputation.EducationCess` | 0 | Part B-TTI — Computation of Tax Liability | APPLICABLE | POPULATED |
| `PartB_TTI` | Gross Tax Liability | `ITR.ITR1.ITR1_TaxComputation.GrossTaxLiability` | 0 | Part B-TTI — Computation of Tax Liability | APPLICABLE | POPULATED |
| `PartB_TTI` | Net Tax Payable (Sec 288B) | `ITR.ITR1.TaxPaid.BalTaxPayable` | 0 | Part B-TTI — Computation of Tax Liability | APPLICABLE | POPULATED |
| `PartB_TTI` | Direct Tax Refund Due | `ITR.ITR1.Refund.RefundDue` | 48000 | Part B-TTI — Computation of Tax Liability | APPLICABLE | POPULATED |
| `Schedule_Bank` | Primary Bank Name | `ITR.ITR1.Refund.BankAccountDtls.AddtnlBankDetails[].BankName` | Synthetic Demo Bank | Schedule Bank Details (Refund Mandate) | APPLICABLE | POPULATED |
| `Schedule_Bank` | IFSC Code (11 chars) | `ITR.ITR1.Refund.BankAccountDtls.AddtnlBankDetails[].IFSCCode` | MISSING | Schedule Bank Details (Refund Mandate) | APPLICABLE | MISSING |
| `Schedule_Bank` | Refund Bank Account Number | `ITR.ITR1.Refund.BankAccountDtls.AddtnlBankDetails[].BankAccountNo` | DEMO-ACCOUNT-01 | Schedule Bank Details (Refund Mandate) | APPLICABLE | POPULATED |
| `Schedule_Bank` | Account Type (SB/CA) | `ITR.ITR1.Refund.BankAccountDtls.AddtnlBankDetails[].AccountType` | SB | Schedule Bank Details (Refund Mandate) | APPLICABLE | POPULATED |
| `Verification` | Verification Capacity (Self / Karta / Partner / Director) | `ITR.ITR1.Verification.Capacity` | Self | Verification & Statutory Sign-Off | APPLICABLE | POPULATED |
| `Verification` | Verification Place | `ITR.ITR1.Verification.Place` | India | Verification & Statutory Sign-Off | APPLICABLE | POPULATED |
| `Verification` | CA Review & Partner Sign-Off Status | `CAReviewStatus (Internal CA/Preview)` | PENDING_CA_REVIEW | Verification & Statutory Sign-Off | APPLICABLE | POPULATED |

## 02_shopkeeper — Amit Patil (ITR-3 | ITR-3_2026_Main_V1.1 | Bundled Schema Verified: True)
- Schema Path Alignment: **73** verified against official AY 2026-27 JSON Schema, **1** internal/eligibility-only, **0** mismatches.

| Schedule | Official Field Label | Official Field Identifier (`json_schema_path`) | Prepared Value | Source Evidence | Applicability | Status |
|---|---|---|---|---|---|---|
| `PartA_GEN` | Permanent Account Number (PAN) | `ITR.ITR3.PartA_GEN1.PersonalInfo.PAN` | DEMO-02 | Part A — General Information | APPLICABLE | POPULATED |
| `PartA_GEN` | Taxpayer Legal Name | `ITR.ITR3.PartA_GEN1.PersonalInfo.AssesseeName.SurNameOrOrgName` | Amit Patil | Part A — General Information | APPLICABLE | POPULATED |
| `PartA_GEN` | Date of Birth / Incorporation (YYYY-MM-DD) | `ITR.ITR3.PartA_GEN1.PersonalInfo.DOB` | MANUAL_INPUT_REQUIRED | Part A — General Information | APPLICABLE | MANUAL_INPUT_REQUIRED |
| `PartA_GEN` | Father's Name (Verification Declaration) | `ITR.ITR3.Verification.Declaration.FatherName` | MANUAL_INPUT_REQUIRED | Part A — General Information | APPLICABLE | MANUAL_INPUT_REQUIRED |
| `PartA_GEN` | Street / Flat / Locality Address | `ITR.ITR3.PartA_GEN1.PersonalInfo.Address.LocalityOrArea` | Demo locality, Kolhapur, Maharashtra | Part A — General Information | APPLICABLE | POPULATED |
| `PartA_GEN` | City / Town / District | `ITR.ITR3.PartA_GEN1.PersonalInfo.Address.CityOrTownOrDistrict` | MISSING | Part A — General Information | APPLICABLE | MISSING |
| `PartA_GEN` | State Code (CBDT 01-37) | `ITR.ITR3.PartA_GEN1.PersonalInfo.Address.StateCode` | 27 | Part A — General Information | APPLICABLE | POPULATED |
| `PartA_GEN` | PIN Code (6 digits) | `ITR.ITR3.PartA_GEN1.PersonalInfo.Address.PinCode` | MISSING | Part A — General Information | APPLICABLE | MISSING |
| `PartA_GEN` | Registered Email | `ITR.ITR3.PartA_GEN1.PersonalInfo.Address.EmailAddress` | MISSING | Part A — General Information | APPLICABLE | MISSING |
| `PartA_GEN` | Mobile Number | `ITR.ITR3.PartA_GEN1.PersonalInfo.Address.MobileNo` | MISSING | Part A — General Information | APPLICABLE | MISSING |
| `FilingStatus` | Residential Status | `ITR.ITR3.PartA_GEN1.FilingStatus.ResidentialStatus` | RESIDENT | Part A — Filing Status & Regime Option | APPLICABLE | POPULATED |
| `FilingStatus` | Filing Section (139(1)/139(4)) | `ITR.ITR3.PartA_GEN1.FilingStatus.ReturnFileSec` | 139(1) - On or Before Due Date | Part A — Filing Status & Regime Option | APPLICABLE | POPULATED |
| `FilingStatus` | Tax Regime Selection | `ITR.ITR3.PartA_GEN1.FilingStatus.IncFrmBusOrProf` | NEW_REGIME_115BAC | Part A — Filing Status & Regime Option | APPLICABLE | POPULATED |
| `FilingStatus` | Assessment Year / Tax Year | `ITR.ITR3.Form_ITR3.AssessmentYear` | AY 2026-27 (1961_AY2026_27) | Part A — Filing Status & Regime Option | APPLICABLE | POPULATED |
| `Schedule_S` | Salary u/s 17(1) | `ITR.ITR3.ScheduleS.Salaries[].Salarys.Salary` | 0 | Schedule S — Details of Income from Salary | NOT_APPLICABLE | NOT_APPLICABLE |
| `Schedule_S` | Value of Perquisites u/s 17(2) | `ITR.ITR3.ScheduleS.Salaries[].Salarys.ValueOfPerquisites` | 0 | Schedule S — Details of Income from Salary | NOT_APPLICABLE | NOT_APPLICABLE |
| `Schedule_S` | Exempt Allowances u/s 10 (HRA/LTA) | `ITR.ITR3.ScheduleS.AllwncExemptUs10.AllwncExemptUs10Dtls[].SalOthAmount` | 0 | Schedule S — Details of Income from Salary | NOT_APPLICABLE | NOT_APPLICABLE |
| `Schedule_S` | Standard Deduction u/s 16(ia) | `ITR.ITR3.ScheduleS.DeductionUnderSection16ia` | 0 | Schedule S — Details of Income from Salary | NOT_APPLICABLE | NOT_APPLICABLE |
| `Schedule_S` | Professional Tax u/s 16(iii) | `ITR.ITR3.ScheduleS.ProfessionalTaxUs16iii` | 0 | Schedule S — Details of Income from Salary | NOT_APPLICABLE | NOT_APPLICABLE |
| `Schedule_S` | Income Chargeable under Head Salaries | `ITR.ITR3.ScheduleS.TotIncUnderHeadSalaries` | 0 | Schedule S — Details of Income from Salary | APPLICABLE | POPULATED |
| `Schedule_HP` | Gross Annual Rent Received | `ITR.ITR3.ScheduleHP.PropertyDetails[].Rentdetails.AnnualLetableValue` | 180000 | rent_statement.pdf (p.1) | APPLICABLE | POPULATED |
| `Schedule_HP` | Municipal Taxes Paid | `ITR.ITR3.ScheduleHP.PropertyDetails[].Rentdetails.LocalTaxes` | 12000 | rent_statement.pdf (p.1) | APPLICABLE | POPULATED |
| `Schedule_HP` | Home Loan Interest u/s 24(b) | `ITR.ITR3.ScheduleHP.PropertyDetails[].Rentdetails.IntOnBorwCap` | 0 | rent_statement.pdf (p.1) | APPLICABLE | POPULATED |
| `Schedule_HP` | Net Income / (Loss) from House Property | `ITR.ITR3.ScheduleHP.TotalIncomeChargeableUnHP` | 117600 | Schedule HP — Details of Income from House Property | APPLICABLE | POPULATED |
| `Schedule_BP` | Gross Business Turnover / Revenue / Receipts | `ITR.ITR3.TradingAccount.SalesGrossReceiptsTotal` | 4200000 | profit_loss.pdf (p.1) | APPLICABLE | POPULATED |
| `Schedule_BP` | Total Recorded Business Expenses | `ITR.ITR3.TradingAccount.DirectExpensesTotal` | 3100000 | profit_loss.pdf (p.1) | APPLICABLE | POPULATED |
| `Schedule_BP` | Digital / UPI / Bank Turnover | `ITR.ITR3.PARTA_PL.NoBooksOfAccPL.GrsRcptAccPayeeOrBankMode` | 0 | profit_loss.pdf (p.1) | APPLICABLE | POPULATED |
| `Schedule_BP` | Cash Turnover / Counter Sales | `ITR.ITR3.PARTA_PL.NoBooksOfAccPL.GrsRcptOtherMode` | 0 | profit_loss.pdf (p.1) | APPLICABLE | POPULATED |
| `Schedule_BP` | Book Profit / Declared Presumptive Profit | `ITR.ITR3.ITR3ScheduleBP.BusinessIncOthThanSpec.ProfBfrTaxPL` | 1100000 | profit_loss.pdf (p.1) | APPLICABLE | POPULATED |
| `PartA_BS` | Fixed Assets (Net Block) | `ITR.ITR3.PARTA_BS.FundApply.FixedAsset.NetBlock` | NOT_APPLICABLE | Part A-BS — Balance Sheet (Assets, Liabilities & Equity) | NOT_APPLICABLE | NOT_APPLICABLE |
| `PartA_BS` | Trade Receivables / Sundry Debtors | `ITR.ITR3.PARTA_BS.FundApply.CurrAssetLoanAdv.CurrAsset.SndryDebtors` | NOT_APPLICABLE | Part A-BS — Balance Sheet (Assets, Liabilities & Equity) | NOT_APPLICABLE | NOT_APPLICABLE |
| `PartA_BS` | Bank & Cash Balances | `ITR.ITR3.PARTA_BS.FundApply.CurrAssetLoanAdv.CurrAsset.CashOrBankBal.TotCashOrBankBal` | NOT_APPLICABLE | Part A-BS — Balance Sheet (Assets, Liabilities & Equity) | NOT_APPLICABLE | NOT_APPLICABLE |
| `PartA_BS` | Total Application of Funds (Assets) | `ITR.ITR3.PARTA_BS.FundApply.TotFundApply` | NOT_APPLICABLE | Part A-BS — Balance Sheet (Assets, Liabilities & Equity) | NOT_APPLICABLE | NOT_APPLICABLE |
| `PartA_BS` | Share Capital / Proprietor Capital | `ITR.ITR3.PARTA_BS.FundSrc.PropFund.PropCap` | NOT_APPLICABLE | Part A-BS — Balance Sheet (Assets, Liabilities & Equity) | NOT_APPLICABLE | NOT_APPLICABLE |
| `PartA_BS` | Total Borrowings / Loan Funds | `ITR.ITR3.PARTA_BS.FundSrc.LoanFunds.TotLoanFund` | NOT_APPLICABLE | Part A-BS — Balance Sheet (Assets, Liabilities & Equity) | NOT_APPLICABLE | NOT_APPLICABLE |
| `PartA_BS` | Trade Payables / Current Liabilities | `ITR.ITR3.PARTA_BS.FundApply.CurrAssetLoanAdv.CurrLiabilitiesProv.CurrLiabilities.SundryCred` | NOT_APPLICABLE | Part A-BS — Balance Sheet (Assets, Liabilities & Equity) | NOT_APPLICABLE | NOT_APPLICABLE |
| `PartA_BS` | Total Liabilities & Equity | `ITR.ITR3.PARTA_BS.FundSrc.TotFundSrc` | NOT_APPLICABLE | Part A-BS — Balance Sheet (Assets, Liabilities & Equity) | NOT_APPLICABLE | NOT_APPLICABLE |
| `Schedule_CG` | Short-Term Capital Gains (u/s 111A Equity) | `ITR.ITR3.ScheduleCGFor23.CurrYrLosses.InStcg20Per.CurrYrCapGain` | 0 | ais.pdf (p.1) | APPLICABLE | POPULATED |
| `Schedule_CG` | Long-Term Capital Gains (u/s 112A Listed Equity) | `ITR.ITR3.ScheduleCGFor23.LongTermCapGain23.SaleOfEquityShareUs112A.CapgainonAssets` | 0 | ais.pdf (p.1) | APPLICABLE | POPULATED |
| `Schedule_CG` | Long-Term Capital Gains (Property / Other u/s 112) | `ITR.ITR3.ScheduleCGFor23.LongTermCapGain23.SaleofLandBuild.TotalLTCGImmblPrprty` | 0 | ais.pdf (p.1) | APPLICABLE | POPULATED |
| `Schedule_CG` | Total Capital Gains | `ITR.ITR3.ScheduleCGFor23.TotScheduleCGFor23` | 0 | Schedule CG — Capital Gains | APPLICABLE | POPULATED |
| `Schedule_OS` | Savings Bank Interest | `ITR.ITR3.ScheduleOS.IncOthThanOwnRaceHorse.IntrstFrmSavingBank` | 18000 | bank_receipts.pdf (p.1) | APPLICABLE | POPULATED |
| `Schedule_OS` | Fixed Deposit / Other Interest | `ITR.ITR3.ScheduleOS.IncOthThanOwnRaceHorse.IntrstFrmTermDeposit` | 0 | bank_receipts.pdf (p.1) | APPLICABLE | POPULATED |
| `Schedule_OS` | Dividend Income | `ITR.ITR3.ScheduleOS.IncOthThanOwnRaceHorse.DividendGross` | 0 | bank_receipts.pdf (p.1) | APPLICABLE | POPULATED |
| `Schedule_OS` | Total Income from Other Sources | `ITR.ITR3.ScheduleOS.IncOthThanOwnRaceHorse.GrossIncChrgblTaxAtAppRate` | 18000 | Schedule OS — Income from Other Sources | APPLICABLE | POPULATED |
| `Schedule_VIA` | Section 80C (PPF, ELSS, LIC, EPF) | `ITR.ITR3.ScheduleVIA.UsrDeductUndChapVIA.Section80C` | 0 | Schedule VI-A — Chapter VI-A Deductions | APPLICABLE | POPULATED |
| `Schedule_VIA` | Section 80CCD(1B) NPS | `ITR.ITR3.ScheduleVIA.UsrDeductUndChapVIA.Section80CCD1B` | 0 | Schedule VI-A — Chapter VI-A Deductions | APPLICABLE | POPULATED |
| `Schedule_VIA` | Section 80D Health Insurance | `ITR.ITR3.ScheduleVIA.UsrDeductUndChapVIA.Section80D` | 0 | Schedule VI-A — Chapter VI-A Deductions | APPLICABLE | POPULATED |
| `Schedule_VIA` | Section 80TTA/80TTB Interest Deduction | `ITR.ITR3.ScheduleVIA.UsrDeductUndChapVIA.Section80TTA` | 10000 | bank_receipts.pdf (p.1) | APPLICABLE | POPULATED |
| `Schedule_TaxesPaid` | TDS on Salary (Sec 192 / Form 16) | `ITR.ITR3.ScheduleTDS1.TotalTDSonSalaries` | 0 | Engine (p.1) | APPLICABLE | POPULATED |
| `Schedule_TaxesPaid` | TDS Non-Salary (194A / 194J / Other) | `ITR.ITR3.ScheduleTDS2.TotalTDSonOthThanSals` | 0 | Schedule TDS / TCS / IT — Taxes Paid | APPLICABLE | POPULATED |
| `Schedule_TaxesPaid` | TCS Collected (Form 26AS) | `ITR.ITR3.ScheduleTCS.TotalSchTCS` | 0 | Schedule TDS / TCS / IT — Taxes Paid | APPLICABLE | POPULATED |
| `Schedule_TaxesPaid` | Advance Tax Paid | `ITR.ITR3.PartB_TTI.TaxPaid.TaxesPaid.AdvanceTax` | 0 | Schedule TDS / TCS / IT — Taxes Paid | APPLICABLE | POPULATED |
| `Schedule_TaxesPaid` | Self-Assessment Tax Paid | `ITR.ITR3.PartB_TTI.TaxPaid.TaxesPaid.SelfAssessmentTax` | 0 | Schedule TDS / TCS / IT — Taxes Paid | APPLICABLE | POPULATED |
| `Schedule_TaxesPaid` | Total Prepaid Taxes | `ITR.ITR3.PartB_TTI.TaxPaid.TaxesPaid.TotalTaxesPaid` | 0 | Schedule TDS / TCS / IT — Taxes Paid | APPLICABLE | POPULATED |
| `Schedule_FA_Disclosures` | Directorship in Any Company | `ITR.ITR3.PartA_GEN1.FilingStatus.CompDirectorPrvYrFlg` | MANUAL_INPUT_REQUIRED | Schedule FA / AL / Directorship Disclosures | APPLICABLE | MANUAL_INPUT_REQUIRED |
| `Schedule_FA_Disclosures` | Held Unlisted Equity Shares | `ITR.ITR3.PartA_GEN1.FilingStatus.HeldUnlistedEqShrPrYrFlg` | MANUAL_INPUT_REQUIRED | Schedule FA / AL / Directorship Disclosures | APPLICABLE | MANUAL_INPUT_REQUIRED |
| `Schedule_FA_Disclosures` | Foreign Assets / Foreign Income | `ITR.ITR3.PartB_TTI.AssetOutIndiaFlag` | MANUAL_INPUT_REQUIRED | Schedule FA / AL / Directorship Disclosures | APPLICABLE | MANUAL_INPUT_REQUIRED |
| `PartB_TI` | Gross Total Income (5 Heads) | `ITR.ITR3.PartB-TI.GrossTotalIncome` | 1235600 | Part B-TI — Computation of Total Income | APPLICABLE | POPULATED |
| `PartB_TI` | Total Deductions Allowed (Chosen Regime) | `ITR.ITR3.PartB-TI.DeductionsUndSchVIADtl.TotDeductUndSchVIA` | 0 | Part B-TI — Computation of Total Income | APPLICABLE | POPULATED |
| `PartB_TI` | Net Taxable Total Income (Sec 288A) | `ITR.ITR3.PartB-TI.TotalIncome` | 1235600 | Part B-TI — Computation of Total Income | APPLICABLE | POPULATED |
| `PartB_TTI` | Tax Payable on Total Income | `ITR.ITR3.PartB_TTI.ComputationOfTaxLiability.TaxPayableOnTI.TaxPayableOnTotInc` | 65340 | Part B-TTI — Computation of Tax Liability | APPLICABLE | POPULATED |
| `PartB_TTI` | Rebate u/s 87A | `ITR.ITR3.PartB_TTI.ComputationOfTaxLiability.TaxPayableOnTI.Rebate87A` | 29740 | Part B-TTI — Computation of Tax Liability | APPLICABLE | POPULATED |
| `PartB_TTI` | Health & Education Cess (4%) | `ITR.ITR3.PartB_TTI.ComputationOfTaxLiability.TaxPayableOnTI.EducationCess` | 1424 | Part B-TTI — Computation of Tax Liability | APPLICABLE | POPULATED |
| `PartB_TTI` | Gross Tax Liability | `ITR.ITR3.PartB_TTI.ComputationOfTaxLiability.TaxPayableOnTI.GrossTaxLiability` | 37024 | Part B-TTI — Computation of Tax Liability | APPLICABLE | POPULATED |
| `PartB_TTI` | Net Tax Payable (Sec 288B) | `ITR.ITR3.PartB_TTI.TaxPaid.BalTaxPayable` | 37020 | Part B-TTI — Computation of Tax Liability | APPLICABLE | POPULATED |
| `PartB_TTI` | Direct Tax Refund Due | `ITR.ITR3.PartB_TTI.Refund.RefundDue` | 0 | Part B-TTI — Computation of Tax Liability | APPLICABLE | POPULATED |
| `Schedule_Bank` | Primary Bank Name | `ITR.ITR3.PartB_TTI.Refund.BankAccountDtls.AddtnlBankDetails[].BankName` | Synthetic Demo Bank | Schedule Bank Details (Refund Mandate) | APPLICABLE | POPULATED |
| `Schedule_Bank` | IFSC Code (11 chars) | `ITR.ITR3.PartB_TTI.Refund.BankAccountDtls.AddtnlBankDetails[].IFSCCode` | MISSING | Schedule Bank Details (Refund Mandate) | APPLICABLE | MISSING |
| `Schedule_Bank` | Refund Bank Account Number | `ITR.ITR3.PartB_TTI.Refund.BankAccountDtls.AddtnlBankDetails[].BankAccountNo` | DEMO-ACCOUNT-02 | Schedule Bank Details (Refund Mandate) | APPLICABLE | POPULATED |
| `Schedule_Bank` | Account Type (SB/CA) | `ITR.ITR3.PartB_TTI.Refund.BankAccountDtls.AddtnlBankDetails[].AccountType` | SB | Schedule Bank Details (Refund Mandate) | APPLICABLE | POPULATED |
| `Verification` | Verification Capacity (Self / Karta / Partner / Director) | `ITR.ITR3.Verification.Capacity` | Self | Verification & Statutory Sign-Off | APPLICABLE | POPULATED |
| `Verification` | Verification Place | `ITR.ITR3.Verification.Place` | India | Verification & Statutory Sign-Off | APPLICABLE | POPULATED |
| `Verification` | CA Review & Partner Sign-Off Status | `CAReviewStatus (Internal CA/Preview)` | PENDING_CA_REVIEW | Verification & Statutory Sign-Off | APPLICABLE | POPULATED |

## 03_company — Apex Technologies Demo Pvt. Ltd. (ITR-6 | ITR-6_2026_Main_V1.0 | Bundled Schema Verified: False)
- Schema Path Alignment: **0** verified against official AY 2026-27 JSON Schema, **0** internal/eligibility-only, **0** mismatches.

| Schedule | Official Field Label | Official Field Identifier (`json_schema_path`) | Prepared Value | Source Evidence | Applicability | Status |
|---|---|---|---|---|---|---|
| `PartA_GEN` | Permanent Account Number (PAN) | `PAN (Internal CA/Preview)` | DEMO-03 | Part A — General Information | APPLICABLE | POPULATED |
| `PartA_GEN` | Taxpayer Legal Name | `AssesseeName (Internal CA/Preview)` | Apex Technologies Demo Pvt. Ltd. | Part A — General Information | APPLICABLE | POPULATED |
| `PartA_GEN` | Date of Birth / Incorporation (YYYY-MM-DD) | `DOB (Internal CA/Preview)` | MANUAL_INPUT_REQUIRED | Part A — General Information | APPLICABLE | MANUAL_INPUT_REQUIRED |
| `PartA_GEN` | Father's Name (Verification Declaration) | `FatherName (Internal CA/Preview)` | MANUAL_INPUT_REQUIRED | Part A — General Information | APPLICABLE | MANUAL_INPUT_REQUIRED |
| `PartA_GEN` | Street / Flat / Locality Address | `Address (Internal CA/Preview)` | Demo locality, Mumbai, Maharashtra | Part A — General Information | APPLICABLE | POPULATED |
| `PartA_GEN` | City / Town / District | `City (Internal CA/Preview)` | MISSING | Part A — General Information | APPLICABLE | MISSING |
| `PartA_GEN` | State Code (CBDT 01-37) | `StateCode (Internal CA/Preview)` | 27 | Part A — General Information | APPLICABLE | POPULATED |
| `PartA_GEN` | PIN Code (6 digits) | `PinCode (Internal CA/Preview)` | MISSING | Part A — General Information | APPLICABLE | MISSING |
| `PartA_GEN` | Registered Email | `EmailAddress (Internal CA/Preview)` | MISSING | Part A — General Information | APPLICABLE | MISSING |
| `PartA_GEN` | Mobile Number | `MobileNo (Internal CA/Preview)` | MISSING | Part A — General Information | APPLICABLE | MISSING |
| `FilingStatus` | Residential Status | `ResidentialStatus (Internal CA/Preview)` | RESIDENT | Part A — Filing Status & Regime Option | APPLICABLE | POPULATED |
| `FilingStatus` | Filing Section (139(1)/139(4)) | `ReturnFileSec (Internal CA/Preview)` | 139(1) - On or Before Due Date | Part A — Filing Status & Regime Option | APPLICABLE | POPULATED |
| `FilingStatus` | Tax Regime Selection | `OptOutNewTaxRegime (Internal CA/Preview)` | CORPORATE_PENDING_CA_INPUT | Part A — Filing Status & Regime Option | APPLICABLE | POPULATED |
| `FilingStatus` | Assessment Year / Tax Year | `TaxYear (Internal CA/Preview)` | AY 2026-27 (1961_AY2026_27) | Part A — Filing Status & Regime Option | APPLICABLE | POPULATED |
| `Schedule_HP` | Gross Annual Rent Received | `AnnualRentReceived (Internal CA/Preview)` | 0 | Schedule HP — Details of Income from House Property | NOT_APPLICABLE | NOT_APPLICABLE |
| `Schedule_HP` | Municipal Taxes Paid | `MunicipalTaxPaid (Internal CA/Preview)` | NOT_APPLICABLE | Schedule HP — Details of Income from House Property | NOT_APPLICABLE | NOT_APPLICABLE |
| `Schedule_HP` | Home Loan Interest u/s 24(b) | `InterestBorrowedCapital24b (Internal CA/Preview)` | 0 | Schedule HP — Details of Income from House Property | NOT_APPLICABLE | NOT_APPLICABLE |
| `Schedule_HP` | Net Income / (Loss) from House Property | `NetHousePropertyIncome (Internal CA/Preview)` | 0 | Schedule HP — Details of Income from House Property | APPLICABLE | POPULATED |
| `Schedule_BP` | Gross Business Turnover / Revenue / Receipts | `PartA_PL.1 (Internal CA/Preview)` | 8650000 | profit_loss.pdf (p.1) | APPLICABLE | POPULATED |
| `Schedule_BP` | Total Recorded Business Expenses | `PartA_PL.TotExp (Internal CA/Preview)` | 7100000 | profit_loss.pdf (p.1) | APPLICABLE | POPULATED |
| `Schedule_BP` | Digital / UPI / Bank Turnover | `E2(i) (Internal CA/Preview)` | 0 | profit_loss.pdf (p.1) | APPLICABLE | POPULATED |
| `Schedule_BP` | Cash Turnover / Counter Sales | `E2(ii) (Internal CA/Preview)` | 0 | profit_loss.pdf (p.1) | APPLICABLE | POPULATED |
| `Schedule_BP` | Book Profit / Declared Presumptive Profit | `BP.A1 (Internal CA/Preview)` | 1550000 | profit_loss.pdf (p.1) | APPLICABLE | POPULATED |
| `PartA_BS` | Fixed Assets (Net Block) | `II.1 (Internal CA/Preview)` | 2000000 | profit_loss.pdf (p.1) | APPLICABLE | POPULATED |
| `PartA_BS` | Trade Receivables / Sundry Debtors | `II.3(b)(ii) (Internal CA/Preview)` | 2350000 | profit_loss.pdf (p.1) | APPLICABLE | POPULATED |
| `PartA_BS` | Bank & Cash Balances | `II.3(b)(iii) (Internal CA/Preview)` | 1800000 | profit_loss.pdf (p.1) | APPLICABLE | POPULATED |
| `PartA_BS` | Total Application of Funds (Assets) | `II.Total (Internal CA/Preview)` | 6150000 | profit_loss.pdf (p.1) | APPLICABLE | POPULATED |
| `PartA_BS` | Share Capital / Proprietor Capital | `I.1(a) (Internal CA/Preview)` | 2000000 | profit_loss.pdf (p.1) | APPLICABLE | POPULATED |
| `PartA_BS` | Total Borrowings / Loan Funds | `I.2 (Internal CA/Preview)` | 1500000 | profit_loss.pdf (p.1) | APPLICABLE | POPULATED |
| `PartA_BS` | Trade Payables / Current Liabilities | `II.3(c)(i) (Internal CA/Preview)` | 1100000 | profit_loss.pdf (p.1) | APPLICABLE | POPULATED |
| `PartA_BS` | Total Liabilities & Equity | `I.Total (Internal CA/Preview)` | 6150000 | profit_loss.pdf (p.1) | APPLICABLE | POPULATED |
| `ITR6_StatutoryPending` | Income-tax Act Depreciation u/s 32 (Unsupported Preview) | `TaxDepreciation32 (Internal CA/Preview)` | UNSUPPORTED | ITR-6 Statutory Corporate Compute (Unsupported — Schedule DEP / MAT / 115BAA) | UNSUPPORTED | UNSUPPORTED |
| `ITR6_StatutoryPending` | Minimum Alternate Tax u/s 115JB / 115BAA Election (Unsupported Preview) | `BookProfit115JB (Internal CA/Preview)` | UNSUPPORTED | ITR-6 Statutory Corporate Compute (Unsupported — Schedule DEP / MAT / 115BAA) | UNSUPPORTED | UNSUPPORTED |
| `Schedule_CG` | Short-Term Capital Gains (u/s 111A Equity) | `STCG111A (Internal CA/Preview)` | 0 | Engine (p.1) | APPLICABLE | POPULATED |
| `Schedule_CG` | Long-Term Capital Gains (u/s 112A Listed Equity) | `LTCG112A (Internal CA/Preview)` | 0 | Engine (p.1) | APPLICABLE | POPULATED |
| `Schedule_CG` | Long-Term Capital Gains (Property / Other u/s 112) | `LTCG112 (Internal CA/Preview)` | 0 | Engine (p.1) | APPLICABLE | POPULATED |
| `Schedule_CG` | Total Capital Gains | `TotalCapitalGains (Internal CA/Preview)` | 0 | Schedule CG — Capital Gains | APPLICABLE | POPULATED |
| `Schedule_OS` | Savings Bank Interest | `SavingsInterest (Internal CA/Preview)` | 0 | Schedule OS — Income from Other Sources | APPLICABLE | POPULATED |
| `Schedule_OS` | Fixed Deposit / Other Interest | `FDAndOtherInterest (Internal CA/Preview)` | 0 | Schedule OS — Income from Other Sources | APPLICABLE | POPULATED |
| `Schedule_OS` | Dividend Income | `DividendIncome (Internal CA/Preview)` | 0 | Schedule OS — Income from Other Sources | APPLICABLE | POPULATED |
| `Schedule_OS` | Total Income from Other Sources | `TotalOtherSources (Internal CA/Preview)` | 0 | Schedule OS — Income from Other Sources | APPLICABLE | POPULATED |
| `Schedule_VIA` | Section 80C (PPF, ELSS, LIC, EPF) | `Sec80C (Internal CA/Preview)` | 0 | Schedule VI-A — Chapter VI-A Deductions | APPLICABLE | POPULATED |
| `Schedule_VIA` | Section 80CCD(1B) NPS | `Sec80CCD1B (Internal CA/Preview)` | 0 | Schedule VI-A — Chapter VI-A Deductions | APPLICABLE | POPULATED |
| `Schedule_VIA` | Section 80D Health Insurance | `Sec80D (Internal CA/Preview)` | 0 | Schedule VI-A — Chapter VI-A Deductions | APPLICABLE | POPULATED |
| `Schedule_VIA` | Section 80TTA/80TTB Interest Deduction | `Sec80TTA (Internal CA/Preview)` | 0 | Schedule VI-A — Chapter VI-A Deductions | APPLICABLE | POPULATED |
| `Schedule_TaxesPaid` | TDS on Salary (Sec 192 / Form 16) | `TDSSalary (Internal CA/Preview)` | 0 | Schedule TDS / TCS / IT — Taxes Paid | APPLICABLE | POPULATED |
| `Schedule_TaxesPaid` | TDS Non-Salary (194A / 194J / Other) | `TDSNonSalary (Internal CA/Preview)` | 0 | Schedule TDS / TCS / IT — Taxes Paid | APPLICABLE | POPULATED |
| `Schedule_TaxesPaid` | TCS Collected (Form 26AS) | `TCSCredits (Internal CA/Preview)` | 0 | Schedule TDS / TCS / IT — Taxes Paid | APPLICABLE | POPULATED |
| `Schedule_TaxesPaid` | Advance Tax Paid | `AdvanceTax (Internal CA/Preview)` | 0 | Schedule TDS / TCS / IT — Taxes Paid | APPLICABLE | POPULATED |
| `Schedule_TaxesPaid` | Self-Assessment Tax Paid | `SelfAssessmentTax (Internal CA/Preview)` | 0 | Schedule TDS / TCS / IT — Taxes Paid | APPLICABLE | POPULATED |
| `Schedule_TaxesPaid` | Total Prepaid Taxes | `TotalTaxesPaid (Internal CA/Preview)` | 0 | Schedule TDS / TCS / IT — Taxes Paid | APPLICABLE | POPULATED |
| `PartB_TI` | Gross Total Income (5 Heads) | `GrossTotalIncome (Internal CA/Preview)` | 1550000 | Part B-TI — Computation of Total Income | APPLICABLE | POPULATED |
| `PartB_TI` | Total Deductions Allowed (Chosen Regime) | `TotalDeductionsApplied (Internal CA/Preview)` | UNSUPPORTED | Part B-TI — Computation of Total Income | UNSUPPORTED | UNSUPPORTED |
| `PartB_TI` | Net Taxable Total Income (Sec 288A) | `TotalIncome (Internal CA/Preview)` | UNSUPPORTED | Part B-TI — Computation of Total Income | UNSUPPORTED | UNSUPPORTED |
| `PartB_TTI` | Tax Payable on Total Income | `BasicTax (Internal CA/Preview)` | UNSUPPORTED | Part B-TTI — Computation of Tax Liability | UNSUPPORTED | UNSUPPORTED |
| `PartB_TTI` | Rebate u/s 87A | `Rebate87A (Internal CA/Preview)` | UNSUPPORTED | Part B-TTI — Computation of Tax Liability | UNSUPPORTED | UNSUPPORTED |
| `PartB_TTI` | Health & Education Cess (4%) | `Cess4Pct (Internal CA/Preview)` | UNSUPPORTED | Part B-TTI — Computation of Tax Liability | UNSUPPORTED | UNSUPPORTED |
| `PartB_TTI` | Gross Tax Liability | `TotalTaxLiability (Internal CA/Preview)` | UNSUPPORTED | Part B-TTI — Computation of Tax Liability | UNSUPPORTED | UNSUPPORTED |
| `PartB_TTI` | Net Tax Payable (Sec 288B) | `NetTaxPayable (Internal CA/Preview)` | UNSUPPORTED | Part B-TTI — Computation of Tax Liability | UNSUPPORTED | UNSUPPORTED |
| `PartB_TTI` | Direct Tax Refund Due | `RefundDue (Internal CA/Preview)` | UNSUPPORTED | Part B-TTI — Computation of Tax Liability | UNSUPPORTED | UNSUPPORTED |
| `Schedule_Bank` | Primary Bank Name | `BankName (Internal CA/Preview)` | Synthetic Demo Bank | Schedule Bank Details (Refund Mandate) | APPLICABLE | POPULATED |
| `Schedule_Bank` | IFSC Code (11 chars) | `IFSCCode (Internal CA/Preview)` | MISSING | Schedule Bank Details (Refund Mandate) | APPLICABLE | MISSING |
| `Schedule_Bank` | Refund Bank Account Number | `BankAccountNo (Internal CA/Preview)` | DEMO-ACCOUNT-03 | Schedule Bank Details (Refund Mandate) | APPLICABLE | POPULATED |
| `Schedule_Bank` | Account Type (SB/CA) | `AccountType (Internal CA/Preview)` | SB | Schedule Bank Details (Refund Mandate) | APPLICABLE | POPULATED |
| `Verification` | Verification Capacity (Self / Karta / Partner / Director) | `Capacity (Internal CA/Preview)` | Self | Verification & Statutory Sign-Off | APPLICABLE | POPULATED |
| `Verification` | Verification Place | `Place (Internal CA/Preview)` | India | Verification & Statutory Sign-Off | APPLICABLE | POPULATED |
| `Verification` | CA Review & Partner Sign-Off Status | `CAReviewStatus (Internal CA/Preview)` | PENDING_CA_REVIEW | Verification & Statutory Sign-Off | APPLICABLE | POPULATED |

## 04_student — Rohan Deshmukh (ITR-3 | ITR-3_2026_Main_V1.1 | Bundled Schema Verified: True)
- Schema Path Alignment: **73** verified against official AY 2026-27 JSON Schema, **1** internal/eligibility-only, **0** mismatches.

| Schedule | Official Field Label | Official Field Identifier (`json_schema_path`) | Prepared Value | Source Evidence | Applicability | Status |
|---|---|---|---|---|---|---|
| `PartA_GEN` | Permanent Account Number (PAN) | `ITR.ITR3.PartA_GEN1.PersonalInfo.PAN` | DEMO-04 | Part A — General Information | APPLICABLE | POPULATED |
| `PartA_GEN` | Taxpayer Legal Name | `ITR.ITR3.PartA_GEN1.PersonalInfo.AssesseeName.SurNameOrOrgName` | Rohan Deshmukh | Part A — General Information | APPLICABLE | POPULATED |
| `PartA_GEN` | Date of Birth / Incorporation (YYYY-MM-DD) | `ITR.ITR3.PartA_GEN1.PersonalInfo.DOB` | MANUAL_INPUT_REQUIRED | Part A — General Information | APPLICABLE | MANUAL_INPUT_REQUIRED |
| `PartA_GEN` | Father's Name (Verification Declaration) | `ITR.ITR3.Verification.Declaration.FatherName` | MANUAL_INPUT_REQUIRED | Part A — General Information | APPLICABLE | MANUAL_INPUT_REQUIRED |
| `PartA_GEN` | Street / Flat / Locality Address | `ITR.ITR3.PartA_GEN1.PersonalInfo.Address.LocalityOrArea` | Demo locality, Solapur, Maharashtra | Part A — General Information | APPLICABLE | POPULATED |
| `PartA_GEN` | City / Town / District | `ITR.ITR3.PartA_GEN1.PersonalInfo.Address.CityOrTownOrDistrict` | MISSING | Part A — General Information | APPLICABLE | MISSING |
| `PartA_GEN` | State Code (CBDT 01-37) | `ITR.ITR3.PartA_GEN1.PersonalInfo.Address.StateCode` | 27 | Part A — General Information | APPLICABLE | POPULATED |
| `PartA_GEN` | PIN Code (6 digits) | `ITR.ITR3.PartA_GEN1.PersonalInfo.Address.PinCode` | MISSING | Part A — General Information | APPLICABLE | MISSING |
| `PartA_GEN` | Registered Email | `ITR.ITR3.PartA_GEN1.PersonalInfo.Address.EmailAddress` | MISSING | Part A — General Information | APPLICABLE | MISSING |
| `PartA_GEN` | Mobile Number | `ITR.ITR3.PartA_GEN1.PersonalInfo.Address.MobileNo` | MISSING | Part A — General Information | APPLICABLE | MISSING |
| `FilingStatus` | Residential Status | `ITR.ITR3.PartA_GEN1.FilingStatus.ResidentialStatus` | RESIDENT | Part A — Filing Status & Regime Option | APPLICABLE | POPULATED |
| `FilingStatus` | Filing Section (139(1)/139(4)) | `ITR.ITR3.PartA_GEN1.FilingStatus.ReturnFileSec` | 139(1) - On or Before Due Date | Part A — Filing Status & Regime Option | APPLICABLE | POPULATED |
| `FilingStatus` | Tax Regime Selection | `ITR.ITR3.PartA_GEN1.FilingStatus.IncFrmBusOrProf` | NEW_REGIME_115BAC | Part A — Filing Status & Regime Option | APPLICABLE | POPULATED |
| `FilingStatus` | Assessment Year / Tax Year | `ITR.ITR3.Form_ITR3.AssessmentYear` | AY 2026-27 (1961_AY2026_27) | Part A — Filing Status & Regime Option | APPLICABLE | POPULATED |
| `Schedule_S` | Salary u/s 17(1) | `ITR.ITR3.ScheduleS.Salaries[].Salarys.Salary` | 0 | Schedule S — Details of Income from Salary | NOT_APPLICABLE | NOT_APPLICABLE |
| `Schedule_S` | Value of Perquisites u/s 17(2) | `ITR.ITR3.ScheduleS.Salaries[].Salarys.ValueOfPerquisites` | 0 | Schedule S — Details of Income from Salary | NOT_APPLICABLE | NOT_APPLICABLE |
| `Schedule_S` | Exempt Allowances u/s 10 (HRA/LTA) | `ITR.ITR3.ScheduleS.AllwncExemptUs10.AllwncExemptUs10Dtls[].SalOthAmount` | 0 | Schedule S — Details of Income from Salary | NOT_APPLICABLE | NOT_APPLICABLE |
| `Schedule_S` | Standard Deduction u/s 16(ia) | `ITR.ITR3.ScheduleS.DeductionUnderSection16ia` | 0 | Schedule S — Details of Income from Salary | NOT_APPLICABLE | NOT_APPLICABLE |
| `Schedule_S` | Professional Tax u/s 16(iii) | `ITR.ITR3.ScheduleS.ProfessionalTaxUs16iii` | 0 | Schedule S — Details of Income from Salary | NOT_APPLICABLE | NOT_APPLICABLE |
| `Schedule_S` | Income Chargeable under Head Salaries | `ITR.ITR3.ScheduleS.TotIncUnderHeadSalaries` | 0 | Schedule S — Details of Income from Salary | APPLICABLE | POPULATED |
| `Schedule_HP` | Gross Annual Rent Received | `ITR.ITR3.ScheduleHP.PropertyDetails[].Rentdetails.AnnualLetableValue` | 0 | Schedule HP — Details of Income from House Property | NOT_APPLICABLE | NOT_APPLICABLE |
| `Schedule_HP` | Municipal Taxes Paid | `ITR.ITR3.ScheduleHP.PropertyDetails[].Rentdetails.LocalTaxes` | NOT_APPLICABLE | Schedule HP — Details of Income from House Property | NOT_APPLICABLE | NOT_APPLICABLE |
| `Schedule_HP` | Home Loan Interest u/s 24(b) | `ITR.ITR3.ScheduleHP.PropertyDetails[].Rentdetails.IntOnBorwCap` | 0 | Schedule HP — Details of Income from House Property | NOT_APPLICABLE | NOT_APPLICABLE |
| `Schedule_HP` | Net Income / (Loss) from House Property | `ITR.ITR3.ScheduleHP.TotalIncomeChargeableUnHP` | 0 | Schedule HP — Details of Income from House Property | APPLICABLE | POPULATED |
| `Schedule_BP` | Gross Business Turnover / Revenue / Receipts | `ITR.ITR3.TradingAccount.SalesGrossReceiptsTotal` | 348000 | freelance_invoices.pdf (p.1) | APPLICABLE | POPULATED |
| `Schedule_BP` | Total Recorded Business Expenses | `ITR.ITR3.TradingAccount.DirectExpensesTotal` | 0 | freelance_invoices.pdf (p.1) | APPLICABLE | POPULATED |
| `Schedule_BP` | Digital / UPI / Bank Turnover | `ITR.ITR3.PARTA_PL.NoBooksOfAccPL.GrsRcptAccPayeeOrBankMode` | 0 | freelance_invoices.pdf (p.1) | APPLICABLE | POPULATED |
| `Schedule_BP` | Cash Turnover / Counter Sales | `ITR.ITR3.PARTA_PL.NoBooksOfAccPL.GrsRcptOtherMode` | 0 | freelance_invoices.pdf (p.1) | APPLICABLE | POPULATED |
| `Schedule_BP` | Book Profit / Declared Presumptive Profit | `ITR.ITR3.ITR3ScheduleBP.BusinessIncOthThanSpec.ProfBfrTaxPL` | 320000 | freelance_invoices.pdf (p.1) | APPLICABLE | POPULATED |
| `PartA_BS` | Fixed Assets (Net Block) | `ITR.ITR3.PARTA_BS.FundApply.FixedAsset.NetBlock` | NOT_APPLICABLE | Part A-BS — Balance Sheet (Assets, Liabilities & Equity) | NOT_APPLICABLE | NOT_APPLICABLE |
| `PartA_BS` | Trade Receivables / Sundry Debtors | `ITR.ITR3.PARTA_BS.FundApply.CurrAssetLoanAdv.CurrAsset.SndryDebtors` | NOT_APPLICABLE | Part A-BS — Balance Sheet (Assets, Liabilities & Equity) | NOT_APPLICABLE | NOT_APPLICABLE |
| `PartA_BS` | Bank & Cash Balances | `ITR.ITR3.PARTA_BS.FundApply.CurrAssetLoanAdv.CurrAsset.CashOrBankBal.TotCashOrBankBal` | NOT_APPLICABLE | Part A-BS — Balance Sheet (Assets, Liabilities & Equity) | NOT_APPLICABLE | NOT_APPLICABLE |
| `PartA_BS` | Total Application of Funds (Assets) | `ITR.ITR3.PARTA_BS.FundApply.TotFundApply` | NOT_APPLICABLE | Part A-BS — Balance Sheet (Assets, Liabilities & Equity) | NOT_APPLICABLE | NOT_APPLICABLE |
| `PartA_BS` | Share Capital / Proprietor Capital | `ITR.ITR3.PARTA_BS.FundSrc.PropFund.PropCap` | NOT_APPLICABLE | Part A-BS — Balance Sheet (Assets, Liabilities & Equity) | NOT_APPLICABLE | NOT_APPLICABLE |
| `PartA_BS` | Total Borrowings / Loan Funds | `ITR.ITR3.PARTA_BS.FundSrc.LoanFunds.TotLoanFund` | NOT_APPLICABLE | Part A-BS — Balance Sheet (Assets, Liabilities & Equity) | NOT_APPLICABLE | NOT_APPLICABLE |
| `PartA_BS` | Trade Payables / Current Liabilities | `ITR.ITR3.PARTA_BS.FundApply.CurrAssetLoanAdv.CurrLiabilitiesProv.CurrLiabilities.SundryCred` | NOT_APPLICABLE | Part A-BS — Balance Sheet (Assets, Liabilities & Equity) | NOT_APPLICABLE | NOT_APPLICABLE |
| `PartA_BS` | Total Liabilities & Equity | `ITR.ITR3.PARTA_BS.FundSrc.TotFundSrc` | NOT_APPLICABLE | Part A-BS — Balance Sheet (Assets, Liabilities & Equity) | NOT_APPLICABLE | NOT_APPLICABLE |
| `Schedule_CG` | Short-Term Capital Gains (u/s 111A Equity) | `ITR.ITR3.ScheduleCGFor23.CurrYrLosses.InStcg20Per.CurrYrCapGain` | 0 | Schedule CG — Capital Gains | APPLICABLE | POPULATED |
| `Schedule_CG` | Long-Term Capital Gains (u/s 112A Listed Equity) | `ITR.ITR3.ScheduleCGFor23.LongTermCapGain23.SaleOfEquityShareUs112A.CapgainonAssets` | 0 | Schedule CG — Capital Gains | APPLICABLE | POPULATED |
| `Schedule_CG` | Long-Term Capital Gains (Property / Other u/s 112) | `ITR.ITR3.ScheduleCGFor23.LongTermCapGain23.SaleofLandBuild.TotalLTCGImmblPrprty` | 0 | Schedule CG — Capital Gains | APPLICABLE | POPULATED |
| `Schedule_CG` | Total Capital Gains | `ITR.ITR3.ScheduleCGFor23.TotScheduleCGFor23` | 0 | Schedule CG — Capital Gains | APPLICABLE | POPULATED |
| `Schedule_OS` | Savings Bank Interest | `ITR.ITR3.ScheduleOS.IncOthThanOwnRaceHorse.IntrstFrmSavingBank` | 8000 | bank_transactions.csv (p.1) | APPLICABLE | POPULATED |
| `Schedule_OS` | Fixed Deposit / Other Interest | `ITR.ITR3.ScheduleOS.IncOthThanOwnRaceHorse.IntrstFrmTermDeposit` | 0 | bank_transactions.csv (p.1) | APPLICABLE | POPULATED |
| `Schedule_OS` | Dividend Income | `ITR.ITR3.ScheduleOS.IncOthThanOwnRaceHorse.DividendGross` | 0 | bank_transactions.csv (p.1) | APPLICABLE | POPULATED |
| `Schedule_OS` | Total Income from Other Sources | `ITR.ITR3.ScheduleOS.IncOthThanOwnRaceHorse.GrossIncChrgblTaxAtAppRate` | 8000 | Schedule OS — Income from Other Sources | APPLICABLE | POPULATED |
| `Schedule_VIA` | Section 80C (PPF, ELSS, LIC, EPF) | `ITR.ITR3.ScheduleVIA.UsrDeductUndChapVIA.Section80C` | 0 | Schedule VI-A — Chapter VI-A Deductions | APPLICABLE | POPULATED |
| `Schedule_VIA` | Section 80CCD(1B) NPS | `ITR.ITR3.ScheduleVIA.UsrDeductUndChapVIA.Section80CCD1B` | 0 | Schedule VI-A — Chapter VI-A Deductions | APPLICABLE | POPULATED |
| `Schedule_VIA` | Section 80D Health Insurance | `ITR.ITR3.ScheduleVIA.UsrDeductUndChapVIA.Section80D` | 0 | Schedule VI-A — Chapter VI-A Deductions | APPLICABLE | POPULATED |
| `Schedule_VIA` | Section 80TTA/80TTB Interest Deduction | `ITR.ITR3.ScheduleVIA.UsrDeductUndChapVIA.Section80TTA` | 8000 | bank_transactions.csv (p.1) | APPLICABLE | POPULATED |
| `Schedule_TaxesPaid` | TDS on Salary (Sec 192 / Form 16) | `ITR.ITR3.ScheduleTDS1.TotalTDSonSalaries` | 0 | Schedule TDS / TCS / IT — Taxes Paid | APPLICABLE | POPULATED |
| `Schedule_TaxesPaid` | TDS Non-Salary (194A / 194J / Other) | `ITR.ITR3.ScheduleTDS2.TotalTDSonOthThanSals` | 0 | Schedule TDS / TCS / IT — Taxes Paid | APPLICABLE | POPULATED |
| `Schedule_TaxesPaid` | TCS Collected (Form 26AS) | `ITR.ITR3.ScheduleTCS.TotalSchTCS` | 0 | Schedule TDS / TCS / IT — Taxes Paid | APPLICABLE | POPULATED |
| `Schedule_TaxesPaid` | Advance Tax Paid | `ITR.ITR3.PartB_TTI.TaxPaid.TaxesPaid.AdvanceTax` | 0 | Schedule TDS / TCS / IT — Taxes Paid | APPLICABLE | POPULATED |
| `Schedule_TaxesPaid` | Self-Assessment Tax Paid | `ITR.ITR3.PartB_TTI.TaxPaid.TaxesPaid.SelfAssessmentTax` | 0 | Schedule TDS / TCS / IT — Taxes Paid | APPLICABLE | POPULATED |
| `Schedule_TaxesPaid` | Total Prepaid Taxes | `ITR.ITR3.PartB_TTI.TaxPaid.TaxesPaid.TotalTaxesPaid` | 0 | Schedule TDS / TCS / IT — Taxes Paid | APPLICABLE | POPULATED |
| `Schedule_FA_Disclosures` | Directorship in Any Company | `ITR.ITR3.PartA_GEN1.FilingStatus.CompDirectorPrvYrFlg` | MANUAL_INPUT_REQUIRED | Schedule FA / AL / Directorship Disclosures | APPLICABLE | MANUAL_INPUT_REQUIRED |
| `Schedule_FA_Disclosures` | Held Unlisted Equity Shares | `ITR.ITR3.PartA_GEN1.FilingStatus.HeldUnlistedEqShrPrYrFlg` | MANUAL_INPUT_REQUIRED | Schedule FA / AL / Directorship Disclosures | APPLICABLE | MANUAL_INPUT_REQUIRED |
| `Schedule_FA_Disclosures` | Foreign Assets / Foreign Income | `ITR.ITR3.PartB_TTI.AssetOutIndiaFlag` | MANUAL_INPUT_REQUIRED | Schedule FA / AL / Directorship Disclosures | APPLICABLE | MANUAL_INPUT_REQUIRED |
| `PartB_TI` | Gross Total Income (5 Heads) | `ITR.ITR3.PartB-TI.GrossTotalIncome` | 328000 | Part B-TI — Computation of Total Income | APPLICABLE | POPULATED |
| `PartB_TI` | Total Deductions Allowed (Chosen Regime) | `ITR.ITR3.PartB-TI.DeductionsUndSchVIADtl.TotDeductUndSchVIA` | 0 | Part B-TI — Computation of Total Income | APPLICABLE | POPULATED |
| `PartB_TI` | Net Taxable Total Income (Sec 288A) | `ITR.ITR3.PartB-TI.TotalIncome` | 328000 | Part B-TI — Computation of Total Income | APPLICABLE | POPULATED |
| `PartB_TTI` | Tax Payable on Total Income | `ITR.ITR3.PartB_TTI.ComputationOfTaxLiability.TaxPayableOnTI.TaxPayableOnTotInc` | 0 | Part B-TTI — Computation of Tax Liability | APPLICABLE | POPULATED |
| `PartB_TTI` | Rebate u/s 87A | `ITR.ITR3.PartB_TTI.ComputationOfTaxLiability.TaxPayableOnTI.Rebate87A` | 0 | Part B-TTI — Computation of Tax Liability | APPLICABLE | POPULATED |
| `PartB_TTI` | Health & Education Cess (4%) | `ITR.ITR3.PartB_TTI.ComputationOfTaxLiability.TaxPayableOnTI.EducationCess` | 0 | Part B-TTI — Computation of Tax Liability | APPLICABLE | POPULATED |
| `PartB_TTI` | Gross Tax Liability | `ITR.ITR3.PartB_TTI.ComputationOfTaxLiability.TaxPayableOnTI.GrossTaxLiability` | 0 | Part B-TTI — Computation of Tax Liability | APPLICABLE | POPULATED |
| `PartB_TTI` | Net Tax Payable (Sec 288B) | `ITR.ITR3.PartB_TTI.TaxPaid.BalTaxPayable` | 0 | Part B-TTI — Computation of Tax Liability | APPLICABLE | POPULATED |
| `PartB_TTI` | Direct Tax Refund Due | `ITR.ITR3.PartB_TTI.Refund.RefundDue` | 0 | Part B-TTI — Computation of Tax Liability | APPLICABLE | POPULATED |
| `Schedule_Bank` | Primary Bank Name | `ITR.ITR3.PartB_TTI.Refund.BankAccountDtls.AddtnlBankDetails[].BankName` | Synthetic Demo Bank | Schedule Bank Details (Refund Mandate) | APPLICABLE | POPULATED |
| `Schedule_Bank` | IFSC Code (11 chars) | `ITR.ITR3.PartB_TTI.Refund.BankAccountDtls.AddtnlBankDetails[].IFSCCode` | MISSING | Schedule Bank Details (Refund Mandate) | APPLICABLE | MISSING |
| `Schedule_Bank` | Refund Bank Account Number | `ITR.ITR3.PartB_TTI.Refund.BankAccountDtls.AddtnlBankDetails[].BankAccountNo` | DEMO-ACCOUNT-04 | Schedule Bank Details (Refund Mandate) | APPLICABLE | POPULATED |
| `Schedule_Bank` | Account Type (SB/CA) | `ITR.ITR3.PartB_TTI.Refund.BankAccountDtls.AddtnlBankDetails[].AccountType` | SB | Schedule Bank Details (Refund Mandate) | APPLICABLE | POPULATED |
| `Verification` | Verification Capacity (Self / Karta / Partner / Director) | `ITR.ITR3.Verification.Capacity` | Self | Verification & Statutory Sign-Off | APPLICABLE | POPULATED |
| `Verification` | Verification Place | `ITR.ITR3.Verification.Place` | India | Verification & Statutory Sign-Off | APPLICABLE | POPULATED |
| `Verification` | CA Review & Partner Sign-Off Status | `CAReviewStatus (Internal CA/Preview)` | PENDING_CA_REVIEW | Verification & Statutory Sign-Off | APPLICABLE | POPULATED |
