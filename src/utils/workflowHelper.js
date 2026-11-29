// CA Bharat AI — Central Case Workflow Lifecycle & Status Model
// Single source of truth for taxpayer case states across all four modules

import { normalizeDocumentCategory } from './documentMapper'

export const WORKFLOW_STAGES = {
  ONBOARDING: 'ONBOARDING',
  CONSENT_PENDING: 'CONSENT_PENDING',
  DOCUMENTS_PENDING: 'DOCUMENTS_PENDING',
  DOCUMENTS_UPLOADED: 'DOCUMENTS_UPLOADED',
  EXTRACTION_IN_PROGRESS: 'EXTRACTION_IN_PROGRESS',
  VALIDATION_REQUIRED: 'VALIDATION_REQUIRED',
  RECONCILIATION_PENDING: 'RECONCILIATION_PENDING',
  DISCREPANCIES_FOUND: 'DISCREPANCIES_FOUND',
  READY_FOR_CA_REVIEW: 'READY_FOR_CA_REVIEW',
  CA_APPROVED: 'CA_APPROVED',
  REPORT_GENERATED: 'REPORT_GENERATED',
}

export const WORKFLOW_STATUS_META = {
  [WORKFLOW_STAGES.ONBOARDING]: {
    id: WORKFLOW_STAGES.ONBOARDING,
    label: 'Onboarding',
    stepNumber: 1,
    badgeVariant: 'neutral',
    colorClasses: 'text-slate-700 bg-slate-100 border-slate-200',
    description: 'Taxpayer master profile setup and PAN category verification.',
    sidebarBadge: 'Onboarding',
    sidebarColor: 'text-slate-400',
  },
  [WORKFLOW_STAGES.CONSENT_PENDING]: {
    id: WORKFLOW_STAGES.CONSENT_PENDING,
    label: 'Consent Pending',
    stepNumber: 2,
    badgeVariant: 'warning',
    colorClasses: 'text-amber-800 bg-amber-50 border-amber-200',
    description: 'Awaiting DPDP digital client consent authorization.',
    sidebarBadge: 'Consent Pending',
    sidebarColor: 'text-amber-400',
  },
  [WORKFLOW_STAGES.DOCUMENTS_PENDING]: {
    id: WORKFLOW_STAGES.DOCUMENTS_PENDING,
    label: 'Documents Pending',
    stepNumber: 3,
    badgeVariant: 'warning',
    colorClasses: 'text-amber-800 bg-amber-50 border-amber-200',
    description: 'Incomplete intake: required statutory documents awaiting upload in Vault.',
    sidebarBadge: 'Docs Pending',
    sidebarColor: 'text-amber-400',
  },
  [WORKFLOW_STAGES.DOCUMENTS_UPLOADED]: {
    id: WORKFLOW_STAGES.DOCUMENTS_UPLOADED,
    label: 'Documents Uploaded',
    stepNumber: 4,
    badgeVariant: 'azure',
    colorClasses: 'text-blue-800 bg-blue-50 border-blue-200',
    description: 'All required documents in Vault; ready for AI OCR extraction.',
    sidebarBadge: 'Ready to Extract',
    sidebarColor: 'text-blue-400',
  },
  [WORKFLOW_STAGES.EXTRACTION_IN_PROGRESS]: {
    id: WORKFLOW_STAGES.EXTRACTION_IN_PROGRESS,
    label: 'Extraction in Progress',
    stepNumber: 5,
    badgeVariant: 'azure',
    colorClasses: 'text-indigo-800 bg-indigo-50 border-indigo-200',
    description: 'AI OCR pipeline actively parsing tables, bounding coordinates & schedules.',
    sidebarBadge: 'Extracting...',
    sidebarColor: 'text-indigo-400',
  },
  [WORKFLOW_STAGES.VALIDATION_REQUIRED]: {
    id: WORKFLOW_STAGES.VALIDATION_REQUIRED,
    label: 'Validation Required',
    stepNumber: 6,
    badgeVariant: 'warning',
    colorClasses: 'text-amber-800 bg-amber-50 border-amber-200',
    description: 'Extracted schedules and mandatory fields require CA validation review.',
    sidebarBadge: 'Validation Due',
    sidebarColor: 'text-amber-400',
  },
  [WORKFLOW_STAGES.RECONCILIATION_PENDING]: {
    id: WORKFLOW_STAGES.RECONCILIATION_PENDING,
    label: 'Reconciliation Pending',
    stepNumber: 7,
    badgeVariant: 'azure',
    colorClasses: 'text-blue-800 bg-blue-50 border-blue-200',
    description: 'Documents extracted; 3-way cross-audit matrix ready for review.',
    sidebarBadge: 'Reconciliation Due',
    sidebarColor: 'text-blue-400',
  },
  [WORKFLOW_STAGES.DISCREPANCIES_FOUND]: {
    id: WORKFLOW_STAGES.DISCREPANCIES_FOUND,
    label: 'Discrepancies Found',
    stepNumber: 8,
    badgeVariant: 'danger',
    colorClasses: 'text-rose-800 bg-rose-50 border-rose-200',
    description: 'Cross-document mismatches detected between Form 16, 26AS, and AIS.',
    sidebarBadge: 'Discrepancies',
    sidebarColor: 'text-rose-400',
  },
  [WORKFLOW_STAGES.READY_FOR_CA_REVIEW]: {
    id: WORKFLOW_STAGES.READY_FOR_CA_REVIEW,
    label: 'Ready for CA Review',
    stepNumber: 9,
    badgeVariant: 'gold',
    colorClasses: 'text-purple-800 bg-purple-50 border-purple-200',
    description: 'Reconciled; deterministic tax calculation ready for CA sign-off.',
    sidebarBadge: 'Ready for Review',
    sidebarColor: 'text-purple-400',
  },
  [WORKFLOW_STAGES.CA_APPROVED]: {
    id: WORKFLOW_STAGES.CA_APPROVED,
    label: 'CA Approved',
    stepNumber: 10,
    badgeVariant: 'success',
    colorClasses: 'text-emerald-800 bg-emerald-50 border-emerald-200',
    description: 'Chartered Accountant simulated sign-off verified under ICAI standards.',
    sidebarBadge: 'CA Approved ✓',
    sidebarColor: 'text-emerald-400',
  },
  [WORKFLOW_STAGES.REPORT_GENERATED]: {
    id: WORKFLOW_STAGES.REPORT_GENERATED,
    label: 'Report Generated',
    stepNumber: 11,
    badgeVariant: 'success',
    colorClasses: 'text-emerald-900 bg-emerald-100 border-emerald-300',
    description: 'Filing pack JSON and 2-page Financial Eye-Opener report generated.',
    sidebarBadge: 'Report Generated ✓',
    sidebarColor: 'text-emerald-400',
  },
}

export const REQUIRED_DOCUMENT_CATEGORIES = [
  {
    category: 'Form 16',
    title: 'Form 16 (Part A & B)',
    description: 'Employer TDS certificate, salary breakup & Chapter VI-A deductions.',
    isMandatory: true,
  },
  {
    category: 'Form 26AS',
    title: 'TRACES Form 26AS',
    description: 'Annual Tax Credit Statement showing OLTAS tax deposits & dividend TDS.',
    isMandatory: true,
  },
  {
    category: 'AIS / TIS',
    title: 'AIS & TIS Statement',
    description: 'Annual Information Statement covering savings interest, capital gains & dividends.',
    isMandatory: true,
  },
  {
    category: 'Bank Statement / Certificate',
    title: 'Bank Statement / Certificate / P&L',
    description: 'Section 24(b) home loan certificate, 80D receipts, or clinic/professional P&L.',
    isMandatory: false,
  },
]

/**
 * Determine the exact workflow stage for any taxpayer client.
 */
export function getClientWorkflowStage(client, taxCase, clientDocs = [], isSimulating = false) {
  if (!client) return WORKFLOW_STAGES.ONBOARDING

  // 1. Onboarding check
  if (client.status === 'Onboarding' && (!client.pan || !client.email)) {
    return WORKFLOW_STAGES.ONBOARDING
  }

  // 2. Consent check
  if (client.consentStatus === 'Pending' || client.consentStatus === 'Pending Renewal') {
    return WORKFLOW_STAGES.CONSENT_PENDING
  }

  // 3. Document check
  const uploadedCount = clientDocs.length || client.docsUploaded || 0
  const requiredCount = client.docsRequired || 3

  if (uploadedCount < requiredCount) {
    return WORKFLOW_STAGES.DOCUMENTS_PENDING
  }

  // 4. Extraction check
  if (isSimulating) {
    return WORKFLOW_STAGES.EXTRACTION_IN_PROGRESS
  }

  const hasUnprocessed = clientDocs.some((d) => d.status === 'Uploaded' || d.status === 'Processing')
  if (hasUnprocessed) {
    return WORKFLOW_STAGES.DOCUMENTS_UPLOADED
  }

  // 5. CA Approval & Report check
  if (taxCase?.approval?.isApproved) {
    if (
      taxCase?.reportGenerated ||
      client?.reportGenerated ||
      taxCase?.status === 'Report Generated' ||
      client?.status === 'Report Generated' ||
      taxCase?.reportGeneratedAt ||
      taxCase?.workflowStage === 'REPORT_GENERATED'
    ) {
      return WORKFLOW_STAGES.REPORT_GENERATED
    }
    return WORKFLOW_STAGES.CA_APPROVED
  }

  // 6. Reconciliation check
  const reconciliationItems = taxCase?.reconciliationItems || []
  if (reconciliationItems.length === 0) {
    // If documents are uploaded but reconciliation not yet created
    return WORKFLOW_STAGES.RECONCILIATION_PENDING
  }

  const unacceptedDiscrepancies = reconciliationItems.filter(
    (item) => !item.isAccepted && (item.status === 'MISMATCH_UNREPORTED' || item.status === 'MISMATCH_FORM_UPGRADE' || item.status?.includes('MISMATCH'))
  )

  if (unacceptedDiscrepancies.length > 0 || (client.discrepancyCount && client.discrepancyCount > 0)) {
    return WORKFLOW_STAGES.DISCREPANCIES_FOUND
  }

  return WORKFLOW_STAGES.READY_FOR_CA_REVIEW
}

/**
 * Identify uploaded vs missing document categories for a client aligned with Step 1 discovery
 * and Step 5 supporting-document workflow:
 * - Core statutory tax statements (Form 16 where applicable, Form 26AS, AIS/TIS) are mandatory
 *   for deterministic 3-way reconciliation.
 * - Additional supporting categories (Bank Statements, Investment Proofs, Business Records,
 *   Property Documents, Capital Gains Statements) are contextual: mandatory only when
 *   triggered by the taxpayer's Step 1 discovery profile, and optional supporting otherwise.
 */
/**
 * Build real-world, taxpayer-specific Document Vault upload dropzones.
 * A pure salaried employee never sees business/GST dropzones; a Kirana store shopkeeper
 * never sees Form 16 salary dropzones unless salary income is also reported.
 */
export function getAdaptiveVaultDropzones(client, clientDocs = []) {
  const discovery = client?.intakeDiscovery || {}
  const legalType = client?.legalType || 'INDIVIDUAL'
  const occupation = client?.occupationProfile || 'SALARIED'
  const catLower = String(client?.category || '').toLowerCase()

  const isShopkeeper =
    occupation === 'SHOPKEEPER_RETAIL' ||
    catLower.includes('shopkeeper') ||
    catLower.includes('kirana')
  const isBusinessOwner =
    isShopkeeper ||
    occupation === 'BUSINESS_OWNER' ||
    discovery?.businessProfession?.hasIncome === 'YES'
  const isProfessional =
    occupation === 'PROFESSIONAL' ||
    catLower.includes('professional') ||
    discovery?.businessProfession?.presumptiveElection === '44ADA'
  const isTraderInvestor =
    occupation === 'TRADER_INVESTOR' ||
    catLower.includes('investor') ||
    discovery?.capitalGains?.hasIncome === 'YES'
  const hasHouseProperty =
    discovery?.houseProperty?.hasIncome === 'YES' &&
    discovery?.houseProperty?.properties?.length > 0
  const hasSalary =
    !isShopkeeper &&
    (discovery?.salary?.hasIncome === 'YES' ||
      (legalType === 'INDIVIDUAL' && (occupation === 'SALARIED' || occupation === 'PENSIONER' || occupation === 'MULTI_INCOME_UNSURE')))

  const rawCats = new Set(
    (clientDocs || []).map((d) => String(d.rawCategory || d.category || '').trim().toUpperCase())
  )
  const normCats = new Set((clientDocs || []).map((d) => normalizeDocumentCategory(d.category)))

  const cards = []

  // Case A: Shopkeeper / Kirana Store / Proprietary Retail Business (Sec 44AD)
  if (isShopkeeper || (isBusinessOwner && !hasSalary)) {
    cards.push({
      id: 'slot-bank-upi',
      category: 'BANK_STATEMENT',
      checklistItemIds: ['biz-bank-statements'],
      badge: 'Mandatory • Banking',
      title: 'Business & Savings Bank Statements (12 Months)',
      description: 'Current/OD & Savings statements to split UPI/digital receipts (6%) vs cash deposits (8%) u/s 44AD.',
      isMandatory: true,
      isPresent: rawCats.has('BANK_STATEMENT') || normCats.has('Bank Statement / Certificate'),
    })
    cards.push({
      id: 'slot-kirana-sales',
      category: 'BUSINESS_RECORD',
      checklistItemIds: ['biz-sales-stock'],
      badge: 'Mandatory • Sec 44AD',
      title: 'Sales Register & Stock / Debtors / Creditors / Cash Summary',
      description: 'Annual turnover summary plus mandatory 31-Mar Closing Stock, Sundry Debtors, Creditors & Cash-in-Hand.',
      isMandatory: true,
      isPresent: rawCats.has('BUSINESS_RECORD'),
    })
    cards.push({
      id: 'slot-gst-return',
      category: 'GST_RETURN',
      checklistItemIds: ['biz-gst-returns'],
      badge: discovery?.businessProfession?.hasGstin === 'YES' ? 'Mandatory • GST' : 'GST / Udyam',
      title: 'GST Returns (GSTR-3B / GSTR-1 / CMP-08) or Udyam',
      description: 'Annual outward taxable supply summary to reconcile declared retail turnover against GST portal.',
      isMandatory: discovery?.businessProfession?.hasGstin === 'YES',
      isPresent: rawCats.has('GST_RETURN'),
    })
    cards.push({
      id: 'slot-26as',
      category: 'FORM_26AS',
      checklistItemIds: ['tax-26as-traces'],
      badge: 'Tax Credit',
      title: 'Form 26AS (TRACES)',
      description: 'Verifies TDS u/s 194C/194O/194Q, TCS u/s 206C, and advance tax challan credits.',
      isMandatory: true,
      isPresent: rawCats.has('FORM_26AS') || normCats.has('Form 26AS'),
    })
    cards.push({
      id: 'slot-ais',
      category: 'AIS',
      checklistItemIds: ['tax-ais-tis'],
      badge: 'SFT & Interest',
      title: 'AIS & TIS Statement',
      description: 'Annual Information Statement checking SFT cash deposits, merchant settlements, and bank interest.',
      isMandatory: true,
      isPresent: rawCats.has('AIS') || rawCats.has('TIS') || rawCats.has('AIS_TIS') || normCats.has('AIS / TIS'),
    })
    return cards
  }

  // Case B: Salaried / Professional / Investor / Multi-Source
  if (hasSalary) {
    cards.push({
      id: 'slot-form16',
      category: 'FORM_16',
      checklistItemIds: ['salary-form16', 'ded-80c-receipts'],
      badge: 'Mandatory • Salary',
      title: 'Form 16 (Part A & B)',
      description: 'Employer TDS certificate, salary breakup u/s 17(1), standard deduction & Chapter VI-A claims.',
      isMandatory: true,
      isPresent: rawCats.has('FORM_16') || normCats.has('Form 16'),
    })
  } else if (isProfessional) {
    cards.push({
      id: 'slot-prof-receipts',
      category: 'BUSINESS_RECORD',
      checklistItemIds: ['biz-sales-stock'],
      badge: 'Mandatory • Sec 44ADA',
      title: 'Professional Fee Register / Form 16A Receipts',
      description: 'Gross clinic/consulting receipts ledger & expense summary for Sec 44ADA (50% presumptive profit).',
      isMandatory: true,
      isPresent: rawCats.has('BUSINESS_RECORD'),
    })
  }

  cards.push({
    id: 'slot-26as',
    category: 'FORM_26AS',
    checklistItemIds: ['tax-26as-traces'],
    badge: 'Mandatory • TRACES',
    title: 'Form 26AS (TRACES)',
    description: isProfessional
      ? 'Annual Tax Credit Statement showing Sec 194J professional TDS & advance tax challans.'
      : 'Annual Tax Credit Statement from TRACES: Employer TDS (192), FD/bank interest (194A), dividends.',
    isMandatory: true,
    isPresent: rawCats.has('FORM_26AS') || normCats.has('Form 26AS'),
  })

  cards.push({
    id: 'slot-ais',
    category: 'AIS',
    checklistItemIds: ['tax-ais-tis', 'os-bank-interest'],
    badge: 'Mandatory • SFT',
    title: 'AIS & TIS Statement',
    description: 'Annual Information Statement tracking savings/FD interest, dividends & securities transactions.',
    isMandatory: true,
    isPresent: rawCats.has('AIS') || rawCats.has('TIS') || rawCats.has('AIS_TIS') || normCats.has('AIS / TIS'),
  })

  if (isTraderInvestor) {
    cards.push({
      id: 'slot-cg',
      category: 'CAPITAL_GAINS_STATEMENT',
      checklistItemIds: ['cg-broker-pnl'],
      badge: 'Capital Gains',
      title: 'Broker Tax P&L / Mutual Fund CG Statement',
      description: 'Zerodha / Groww / CAMS realized STCG u/s 111A & LTCG u/s 112A report for Schedule CG.',
      isMandatory: true,
      isPresent: rawCats.has('CAPITAL_GAINS_STATEMENT'),
    })
  }

  if (hasHouseProperty) {
    cards.push({
      id: 'slot-property',
      category: 'PROPERTY_DOCUMENT',
      checklistItemIds: ['hp-loan-cert', 'hp-rent-agreement'],
      badge: 'House Property',
      title: 'Home Loan 24(b) Interest & Rent Receipts',
      description: 'Bank home loan interest certificate u/s 24(b), principal repayment, or rental/municipal tax receipts.',
      isMandatory: false,
      isPresent: rawCats.has('PROPERTY_DOCUMENT'),
    })
  }

  if (!isTraderInvestor && !hasHouseProperty) {
    cards.push({
      id: 'slot-bank-supporting',
      category: 'BANK_STATEMENT',
      checklistItemIds: ['os-bank-interest', 'ded-80c-receipts'],
      badge: 'Supporting',
      title: 'Savings Bank Interest & Chapter VI-A Proofs',
      description: 'Savings/FD interest certificates plus LIC, PPF, ELSS (80C) or 80D health insurance receipts if opting Old Regime.',
      isMandatory: false,
      isPresent:
        rawCats.has('BANK_STATEMENT') ||
        rawCats.has('INVESTMENT_PROOF') ||
        rawCats.has('PROPERTY_DOCUMENT') ||
        rawCats.has('CAPITAL_GAINS_STATEMENT'),
    })
  }

  if (isBusinessOwner && hasSalary) {
    cards.push({
      id: 'slot-biz-extra',
      category: 'BUSINESS_RECORD',
      checklistItemIds: ['biz-sales-stock'],
      badge: 'Business Side-Income',
      title: 'Business Turnover / Sales Register (44AD)',
      description: 'Turnover & profit summary for secondary proprietorship / retail trade alongside salary.',
      isMandatory: true,
      isPresent: rawCats.has('BUSINESS_RECORD'),
    })
  }

  return cards
}

export function getClientDocumentBreakdown(client, clientDocs = []) {
  const dropzones = getAdaptiveVaultDropzones(client, clientDocs)
  const effectiveCategories = dropzones.map((dz) => ({
    category: dz.category,
    title: dz.title,
    description: dz.description,
    isMandatory: dz.isMandatory,
    isSupportingCategory:
      ['BANK_STATEMENT', 'INVESTMENT_PROOF', 'PROPERTY_DOCUMENT', 'CAPITAL_GAINS_STATEMENT', 'GST_RETURN'].includes(
        dz.category
      ) || !dz.isMandatory,
    isUploaded: dz.isPresent,
    matchingDocs: clientDocs.filter(
      (d) =>
        String(d.rawCategory || d.category || '').toUpperCase() === dz.category ||
        normalizeDocumentCategory(d.category) === normalizeDocumentCategory(dz.category)
    ),
  }))

  const missingCategories = effectiveCategories.filter((c) => !c.isUploaded)
  const missingMandatoryCategories = effectiveCategories.filter((c) => c.isMandatory && !c.isUploaded)
  const isComplete = missingMandatoryCategories.length === 0

  return {
    categoriesStatus: effectiveCategories,
    missingCategories,
    missingMandatoryCategories,
    isComplete,
    uploadedCount: clientDocs.length,
    requiredCount: effectiveCategories.filter((c) => c.isMandatory).length,
  }
}
