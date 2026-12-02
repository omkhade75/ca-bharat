// CA Bharat AI — Step 1 Client Intake & Tax Discovery Standard Schema
// Compliant with Section 2(31), 5 Income Heads, CBDT ITR Filing & DPDP Act 2023

export const DEFAULT_INTAKE_DISCOVERY = {
  // 1. Prior-Year Information & Benchmarking
  previousYear: {
    hasPriorYearFiling: 'YES', // YES | NO | NOT_SURE
    priorItrForm: 'ITR-1 (Sahaj)',
    priorAckNumber: '192837465019283',
    priorAssessmentYear: 'AY 2024-25',
    priorRegime: 'NEW', // OLD | NEW
    priorGrossIncome: 1350000,
    priorTotalTaxPaid: 98400,
    priorRefundReceived: 18400,
    // Brought-forward losses
    hasBroughtForwardLosses: 'NO', // YES | NO | NOT_SURE
    losses: {
      shortTermCapitalLoss: 0,
      longTermCapitalLoss: 0,
      businessLoss: 0,
      unabsorbedDepreciation: 0,
    },
    priorNoticesOrAppeals: 'None. AY 2024-25 processed smoothly u/s 143(1).',
  },

  // 2. Head 1: Income from Salaries (Section 15-17)
  salary: {
    hasIncome: 'YES', // YES | NO | NOT_SURE
    hasMultipleEmployers: 'NO', // YES | NO | NOT_SURE
    hasJobChangeInYear: 'NO', // YES | NO | NOT_SURE
    employers: [
      {
        employerName: 'Tata Consultancy Services Ltd',
        tan: 'BLRT01928F',
        grossSalary: 1442600,
        tdsDeducted: 135000,
        hasForm16: 'YES',
      },
    ],
    receivedAllowancesOrBonus: 'YES',
    pensionIncome: 0,
    caNotes: '',
  },

  // 3. Head 2: Income from House Property (Section 22-27)
  houseProperty: {
    hasIncome: 'NO', // YES | NO | NOT_SURE
    properties: [
      {
        propertyType: 'SELF_OCCUPIED', // SELF_OCCUPIED | LET_OUT | DEEMED_LET_OUT
        ownershipSharePercentage: 100,
        annualRentReceived: 0,
        municipalTaxesPaid: 0,
        hasHousingLoan: 'NO',
        housingLoanInterest24b: 0,
        lenderName: '',
      },
    ],
    caNotes: '',
  },

  // 4. Head 3: Profits and Gains from Business or Profession (Section 28-44D)
  businessProfession: {
    hasIncome: 'NO', // YES | NO | NOT_SURE
    businessName: '',
    businessType: 'PROFESSION', // PROFESSION | TRADING | MANUFACTURING | SERVICES
    grossTurnoverOrReceipts: 0,
    netProfitOrLoss: 0,
    isBooksMaintained: 'NO',
    // Presumptive applicability subject to CA validation:
    presumptiveElection: 'NONE', // NONE | 44AD | 44ADA | 44AE
    caPresumptiveValidated: false,
    hasGstin: 'NO',
    gstin: '',
    caNotes: '',
  },

  // 5. Head 4: Capital Gains (Section 45-55)
  capitalGains: {
    hasIncome: 'NO', // YES | NO | NOT_SURE
    tradedEquitiesOrMutualFunds: 'NO',
    soldImmovableProperty: 'NO',
    soldUnlistedSharesOrOtherAssets: 'NO',
    hasBrokerPnlStatement: 'NO',
    summary: {
      equityStcg111A: 0,
      equityLtcg112A: 0,
      propertyLtcg: 0,
      otherGains: 0,
    },
    caNotes: '',
  },

  // 6. Head 5: Income from Other Sources (Section 56-59)
  otherSources: {
    hasIncome: 'YES', // YES | NO | NOT_SURE
    hasSavingsBankInterest: 'YES',
    estimatedSavingsInterest: 18500,
    hasFdRdInterest: 'NO',
    estimatedFdInterest: 0,
    hasDividends: 'YES',
    estimatedDividends: 24500,
    hasFamilyPension: 'NO',
    hasGiftsOrOtherReceipts: 'NO',
    caNotes: '',
  },

  // 7. Special Disclosures & Statutory Questions
  specialDisclosures: {
    hasAgriculturalIncome: 'NO', // YES | NO | NOT_SURE
    agriculturalIncomeAmount: 0,
    hasForeignAssetsOrIncome: 'NO', // YES | NO | NOT_SURE (Schedule FA)
    foreignAssetsCountry: '',
    hasCryptoOrVDA: 'NO', // YES | NO | NOT_SURE (Sec 115BBH)
    hasDirectorship: 'NO', // YES | NO | NOT_SURE
    directorDin: '',
    companyName: '',
    hasUnlistedEquityShares: 'NO', // YES | NO | NOT_SURE
    receivedTaxNotice: 'NO', // YES | NO | NOT_SURE
  },

  // 8. Deductions and Investments (Chapter VI-A)
  deductions: {
    claimed80C: 150000,
    proof80CStatus: 'RECEIVED', // REQUIRED | REQUESTED | RECEIVED | UNDER_REVIEW | NA | WAIVED
    claimed80DHealth: 25000,
    proof80DStatus: 'RECEIVED',
    claimed80CCD1B_NPS: 50000,
    proofNPSStatus: 'RECEIVED',
    claimed80EEducationLoan: 0,
    proof80EStatus: 'NA',
    claimed80GDonation: 0,
    proof80GStatus: 'NA',
    claimed80GGRent: 0,
    proof80GGStatus: 'NA',
    otherDeductions: 0,
    caEligibilityNotes: 'Deductions documented for verification under Old Regime comparison. Final regime optimal under 115BAC.',
  },

  // 9. Tax Credits & Bank Details
  taxCreditsAndBank: {
    advanceTaxChallans: [],
    selfAssessmentChallans: [],
    bankAccounts: [
      {
        accountNumber: '50100294819281',
        ifscCode: 'HDFC0000060',
        bankName: 'HDFC Bank Ltd',
        accountType: 'SAVINGS',
        isPrimaryForRefund: true,
        isPrevalidated: true,
      },
    ],
  },
}

export function createBlankDiscovery() {
  return {
    residentialStatus: 'RESIDENT',
    filingDueDateType: 'NON_AUDIT_JULY_31',
    isTaxAuditApplicable: false,
    salary: {
      hasIncome: 'NO',
      hasMultipleEmployers: 'NO',
      hasJobChangeInYear: 'NO',
      employers: [],
      hasPerquisitesOrESOPs: false,
      claimsHraExemption: false,
    },
    houseProperty: {
      hasIncome: 'NO',
      propertyCount: 0,
      properties: [],
    },
    businessProfession: {
      hasIncome: 'NO',
      businessName: '',
      businessType: 'NONE',
      presumptiveElection: 'NONE',
      caPresumptiveValidated: false,
      hasGstin: 'NO',
      gstin: '',
      digitalReceiptsPctEstimate: 0,
      hasBankStatementReady: 'NO',
      hasBalanceSheetParticulars: 'NO',
      needs44ABTaxAudit: 'NO',
    },
    capitalGains: {
      hasIncome: 'NO',
      tradedEquitiesOrMutualFunds: 'NO',
      brokers: [],
      soldImmovableProperty: 'NO',
      hasForeignESOPsOrRSUs: 'NO',
      hasCryptoVDA: 'NO',
    },
    otherSources: {
      savingsInterestBankEstimate: 0,
      fdInterestEstimate: 0,
      dividendIncomeEstimate: 0,
      familyPension: 0,
      agriculturalIncome: 0,
      hasForeignIncomeOrAssets: 'NO',
    },
    specialDisclosures: {
      hasDirectorship: 'NO',
      holdsUnlistedShares: 'NO',
      hasForeignAssetsOrIncome: 'NO',
      hasCryptoOrVDA: 'NO',
    },
    deductions: {
      claimed80C: 0,
      proof80CStatus: 'NA',
      claimed80DHealth: 0,
      proof80DStatus: 'NA',
      claimed80CCD1B_NPS: 0,
      proofNPSStatus: 'NA',
      claimed80EEducationLoan: 0,
      proof80EStatus: 'NA',
      claimed80GDonation: 0,
      proof80GStatus: 'NA',
      claimed80GGRent: 0,
      proof80GGStatus: 'NA',
      otherDeductions: 0,
      caEligibilityNotes: '',
    },
    taxCreditsAndBank: {
      advanceTaxChallans: [],
      selfAssessmentChallans: [],
      bankAccounts: [],
    },
  }
}

// DYNAMIC CHECKLIST GENERATOR ENGINE
// Generates personalized CA checklist based on taxpayer entity, occupation (e.g. Salaried vs Kirana Store Sec 44AD),
// discovery questionnaire, and actual uploaded documents in Vault.
export function generateDynamicChecklist(client, discovery = createBlankDiscovery(), clientDocs = []) {
  const checklist = []
  const legalType = client?.legalType || 'INDIVIDUAL'
  const occupation = client?.occupationProfile || 'SALARIED'
  const categoryText = String(client?.category || '').toLowerCase()
  const isShopkeeper =
    occupation === 'SHOPKEEPER_RETAIL' ||
    categoryText.includes('shopkeeper') ||
    categoryText.includes('kirana')
  const isFreelancerOrStudent =
    occupation === 'FREELANCER_PROFESSIONAL' || occupation === 'STUDENT' || occupation === 'PROFESSIONAL'
  const isBusinessOnly =
    isShopkeeper ||
    isFreelancerOrStudent ||
    ((occupation === 'BUSINESS_OWNER' || occupation === 'PROFESSIONAL') &&
      discovery?.salary?.hasIncome !== 'YES')

  const uploadedCats = new Set(
    (clientDocs || []).map((d) => String(d.rawCategory || d.category || '').trim().toUpperCase())
  )
  const uploadedItemIds = new Set(
    (clientDocs || []).flatMap((d) => (Array.isArray(d.checklistItemIds) ? d.checklistItemIds : []))
  )
  const docStatusFor = (itemId, categories = [], fallback = 'REQUIRED') => {
    if (uploadedItemIds.has(itemId)) return 'RECEIVED'
    if (categories.some((c) => uploadedCats.has(c))) return 'RECEIVED'
    return fallback
  }

  // Tax Credit Statements — Always required
  checklist.push({
    id: 'tax-26as-traces',
    title: 'Form 26AS (TRACES Tax Credit Statement)',
    name: 'Form 26AS (TRACES Tax Credit Statement)',
    category: 'TAX_CREDITS',
    uploadCategory: 'FORM_26AS',
    head: 'Tax Credits',
    status: docStatusFor('tax-26as-traces', ['FORM_26AS', 'FORM 26AS']),
    mandatory: true,
    whyNeeded: isShopkeeper
      ? 'Verifies 194Q/206C TCS, buyer/platform TDS u/s 194C/194O & advance tax challans.'
      : 'Verification of tax deducted at source (TDS) and collected at source (TCS).',
  })

  checklist.push({
    id: 'tax-ais-tis',
    title: 'Annual Information Statement (AIS) & TIS',
    name: 'Annual Information Statement (AIS) & TIS',
    category: 'TAX_CREDITS',
    uploadCategory: 'AIS',
    head: 'SFT / Income Match',
    status: docStatusFor('tax-ais-tis', ['AIS', 'TIS', 'AIS_TIS', 'AIS / TIS']),
    mandatory: true,
    whyNeeded: isShopkeeper
      ? 'Cross-checks annual cash deposits, UPI/GST turnover SFT entries & interest.'
      : 'Reconciliation of interest, dividends, SFT transactions, and securities trading.',
  })

  // Income Head 1: Salary (Skip completely for pure Shopkeepers/Businesses without salary!)
  const hasSalary =
    !isShopkeeper &&
    (discovery?.salary?.hasIncome === 'YES' ||
      (legalType === 'INDIVIDUAL' && (occupation === 'SALARIED' || occupation === 'PENSIONER' || occupation === 'MULTI_INCOME_UNSURE')))

  if (hasSalary) {
    checklist.push({
      id: 'salary-form16',
      title: 'Form 16 (Part A & B) from Employer(s)',
      name: 'Form 16 (Part A & B) from Employer(s)',
      category: 'SALARY',
      uploadCategory: 'FORM_16',
      head: 'Salary',
      status: docStatusFor('salary-form16', ['FORM_16', 'FORM 16']),
      mandatory: true,
      whyNeeded: 'Certificate u/s 203 for salary breakup, standard deduction & employer TDS u/s 192.',
    })
    if (discovery?.salary?.hasMultipleEmployers === 'YES' || discovery?.salary?.hasJobChangeInYear === 'YES') {
      checklist.push({
        id: 'salary-form16-prev',
        title: 'Form 16 / Salary Slips from Previous Employer(s)',
        name: 'Form 16 / Salary Slips from Previous Employer(s)',
        category: 'SALARY',
        uploadCategory: 'FORM_16',
        head: 'Salary',
        status: docStatusFor('salary-form16-prev', ['FORM_16', 'FORM 16'], 'REQUESTED'),
        mandatory: true,
        whyNeeded: 'Required to aggregate multi-employer salary and recompute slab tax correctly.',
      })
    }
  }

  // Shopkeeper / Retail / Business Specific Records (Sec 44AD)
  if (isShopkeeper || isBusinessOnly || discovery?.businessProfession?.hasIncome === 'YES') {
    const isRetail44AD =
      isShopkeeper ||
      occupation === 'BUSINESS_OWNER' ||
      discovery?.businessProfession?.presumptiveElection === '44AD'

    checklist.push({
      id: 'biz-bank-statements',
      title: '12-Month Business Current & Savings Bank Statements',
      name: '12-Month Business Current & Savings Bank Statements',
      category: 'BANKING',
      uploadCategory: 'BANK_STATEMENT',
      head: 'Banking (UPI vs Cash)',
      status: docStatusFor('biz-bank-statements', ['BANK_STATEMENT', 'BANK STATEMENT']),
      mandatory: true,
      whyNeeded: isRetail44AD
        ? 'Separates UPI/QR/POS digital receipts (6% deemed profit u/s 44AD) from cash deposits (8%).'
        : 'Verification of business receipts, bank interest, and OLTAS payments.',
    })

    checklist.push({
      id: 'biz-sales-stock',
      title: isRetail44AD
        ? 'Sales Register, UPI Summary & Closing Stock / Debtors / Creditors / Cash-in-Hand'
        : 'Gross Receipts Ledger / P&L & Balance Sheet Summary',
      name: isRetail44AD
        ? 'Sales Register, UPI Summary & Closing Stock / Debtors / Creditors / Cash-in-Hand'
        : 'Gross Receipts Ledger / P&L & Balance Sheet Summary',
      category: 'BUSINESS',
      uploadCategory: 'BUSINESS_RECORD',
      head: 'Business (Sec 44AD/44ADA)',
      status: docStatusFor('biz-sales-stock', ['BUSINESS_RECORD']),
      mandatory: true,
      whyNeeded: isRetail44AD
        ? 'Required under ITR-4 to declare 6%/8% presumptive profit + mandatory 31-Mar balance sheet particulars.'
        : 'Verification of turnover, professional receipts, and net taxable business profit.',
    })

    if (isRetail44AD || discovery?.businessProfession?.hasGstin === 'YES') {
      checklist.push({
        id: 'biz-gst-returns',
        title: 'GST Returns (GSTR-3B / GSTR-1 / CMP-08 or Udyam Certificate)',
        name: 'GST Returns (GSTR-3B / GSTR-1 / CMP-08 or Udyam Certificate)',
        category: 'GST',
        uploadCategory: 'GST_RETURN',
        head: 'GST Turnover Match',
        status: docStatusFor('biz-gst-returns', ['GST_RETURN']),
        mandatory: discovery?.businessProfession?.hasGstin === 'YES',
        whyNeeded: 'Reconciles annual GST outward taxable turnover against AIS & ITR declared turnover.',
      })
    }
  } else {
    checklist.push({
      id: 'os-bank-interest',
      title: 'Savings / FD Bank Passbook & Interest Certificate',
      name: 'Savings / FD Bank Passbook & Interest Certificate',
      category: 'BANKING',
      uploadCategory: 'BANK_STATEMENT',
      head: 'Other Sources',
      status: docStatusFor('os-bank-interest', ['BANK_STATEMENT', 'BANK STATEMENT']),
      mandatory: false,
      whyNeeded: 'Confirms Section 80TTA/80TTB eligible savings & FD interest across banks.',
    })
  }

  // Entity-specific documents
  if (legalType === 'HUF') {
    checklist.push({
      id: 'chk-huf-deed',
      title: 'HUF Deed of Declaration & Karta PAN Copy',
      name: 'HUF Deed of Declaration & Karta PAN Copy',
      category: 'ENTITY_LEGAL',
      uploadCategory: 'OTHER_PROOF',
      head: 'Entity Constitution',
      status: docStatusFor('chk-huf-deed', ['OTHER_PROOF']),
      mandatory: true,
      whyNeeded: 'Mandatory proof of constitution of the Hindu Undivided Family.',
    })
  }
  if (legalType === 'PARTNERSHIP_FIRM' || legalType === 'LLP') {
    checklist.push({
      id: 'chk-firm-deed',
      title: 'Partnership Deed / LLP Agreement & Audited Financials',
      name: 'Partnership Deed / LLP Agreement & Audited Financials',
      category: 'ENTITY_LEGAL',
      uploadCategory: 'BUSINESS_RECORD',
      head: 'ITR-5 Statutory',
      status: docStatusFor('chk-firm-deed', ['BUSINESS_RECORD', 'OTHER_PROOF']),
      mandatory: true,
      whyNeeded: 'Partner remuneration u/s 40(b), P&L and Balance Sheet schedules for ITR-5.',
    })
  }
  if (legalType === 'COMPANY' || legalType === 'TRUST') {
    checklist.push({
      id: 'chk-entity-audit',
      title: legalType === 'COMPANY' ? 'MCA Incorporation & Form 3CA/3CD Tax Audit Report' : 'Sec 12AB Registration & Form 10B/10BB Audit',
      name: legalType === 'COMPANY' ? 'MCA Incorporation & Form 3CA/3CD Tax Audit Report' : 'Sec 12AB Registration & Form 10B/10BB Audit',
      category: 'ENTITY_LEGAL',
      uploadCategory: 'BUSINESS_RECORD',
      head: 'Entity Statutory',
      status: docStatusFor('chk-entity-audit', ['BUSINESS_RECORD', 'OTHER_PROOF']),
      mandatory: true,
      whyNeeded: 'Mandatory statutory audit and constitutional records for corporate/trust filing.',
    })
  }

  // Income Head 2: House Property
  if (discovery?.houseProperty?.hasIncome === 'YES') {
    const hasLoan = discovery.houseProperty.properties?.some((p) => p.hasHousingLoan === 'YES')
    if (hasLoan) {
      checklist.push({
        id: 'hp-loan-cert',
        title: 'Housing Loan Interest u/s 24(b) & Principal Certificate',
        name: 'Housing Loan Interest u/s 24(b) & Principal Certificate',
        category: 'HOUSE_PROPERTY',
        uploadCategory: 'PROPERTY_DOCUMENT',
        head: 'House Property',
        status: docStatusFor('hp-loan-cert', ['PROPERTY_DOCUMENT'], 'REQUESTED'),
        mandatory: true,
        whyNeeded: 'Statutory proof of home loan interest deduction up to ₹2,00,000.',
      })
    }
    const hasLetOut = discovery.houseProperty.properties?.some((p) => p.propertyType === 'LET_OUT')
    if (hasLetOut) {
      checklist.push({
        id: 'hp-rent-agreement',
        title: 'Rent Agreement & Municipal Property Tax Receipts',
        name: 'Rent Agreement & Municipal Property Tax Receipts',
        category: 'HOUSE_PROPERTY',
        uploadCategory: 'PROPERTY_DOCUMENT',
        head: 'House Property',
        status: docStatusFor('hp-rent-agreement', ['PROPERTY_DOCUMENT'], 'REQUESTED'),
        mandatory: true,
        whyNeeded: 'Verification of annual rental income and municipal tax deductions.',
      })
    }
  }

  // Income Head 4: Capital Gains
  if (discovery?.capitalGains?.hasIncome === 'YES' || occupation === 'TRADER_INVESTOR') {
    checklist.push({
      id: 'cg-broker-pnl',
      title: 'Broker Tax P&L / Mutual Fund Capital Gains Statement (Zerodha / Groww / CAMS)',
      name: 'Broker Tax P&L / Mutual Fund Capital Gains Statement',
      category: 'CAPITAL_GAINS',
      uploadCategory: 'CAPITAL_GAINS_STATEMENT',
      head: 'Capital Gains',
      status: docStatusFor('cg-broker-pnl', ['CAPITAL_GAINS_STATEMENT'], 'REQUESTED'),
      mandatory: true,
      whyNeeded: 'Required for Schedule CG (STCG 111A, LTCG 112A & ISIN reporting).',
    })
  }

  // Chapter VI-A Investment Proofs (Supporting for Old Regime optimization)
  if ((discovery?.deductions?.claimed80C > 0 || discovery?.deductions?.claimed80DHealth > 0) && !isShopkeeper) {
    checklist.push({
      id: 'ded-80c-receipts',
      title: 'Chapter VI-A Proofs (LIC, PPF, ELSS 80C, 80D Mediclaim, NPS)',
      name: 'Chapter VI-A Proofs (LIC, PPF, ELSS 80C, 80D Mediclaim)',
      category: 'DEDUCTIONS',
      uploadCategory: 'INVESTMENT_PROOF',
      head: 'Old Regime Deductions',
      status: docStatusFor('ded-80c-receipts', ['INVESTMENT_PROOF']),
      mandatory: false,
      whyNeeded: 'Optional proofs required if opting into the Old Tax Regime over Sec 115BAC.',
    })
  }

  return checklist
}
