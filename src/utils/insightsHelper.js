// Insights & Financial Intelligence Helper for Module 4 (Engine 2)
// Derives metrics strictly from canonical backend financials, reconciliation findings, and verified tax records.
// Never invents historical trajectory multiples, unverified savings, or fake corporate tax liabilities.

import { formatINR } from './formatters'
import { normalizeDocumentCategory } from './documentMapper'

/**
 * Checks whether the active client's case lacks extracted/backend financial data.
 */
export function isClientDataIncomplete(
  client,
  taxCase,
  clientDocs = [],
  backendTaxComparison = null,
  backendReconciliation = null
) {
  if (!client) return true

  const hasBackendParsedDocs = (clientDocs || []).some(
    (d) => d.processingStatus === 'PARSED'
  )
  const hasBackendTax = Boolean(
    backendTaxComparison &&
      (backendTaxComparison.isCorporatePreview ||
        Number(backendTaxComparison.incomeSummary?.grossTotalIncome || 0) > 0 ||
        Number(backendTaxComparison.businessFinancials?.gross_revenue || 0) > 0 ||
        Number(backendTaxComparison.tdsPaid || 0) > 0)
  )
  const hasBackendRecon = Boolean(
    backendReconciliation?.rows?.length > 0 ||
      backendReconciliation?.validationSummary?.parsed_docs > 0
  )

  if (hasBackendTax || hasBackendRecon || hasBackendParsedDocs) {
    return false
  }

  if (!taxCase) return true
  if (
    client.status === 'Onboarding' ||
    client.status === 'Documents Pending' ||
    client.status === 'Pending Intake' ||
    client.status === 'Consent Pending'
  ) {
    return true
  }
  const uploadedCount = clientDocs.length || client.docsUploaded || 0
  const requiredCount = client.docsRequired || 3
  if (uploadedCount < requiredCount) return true

  const totalIncomes =
    (taxCase.incomes?.salary || 0) +
    (taxCase.incomes?.businessProfession || 0) +
    (taxCase.incomes?.otherSources || 0) +
    (taxCase.incomes?.capitalGainsLTCG || 0) +
    (taxCase.incomes?.capitalGainsSTCG || 0)
  return totalIncomes === 0
}

/**
 * Derives truthful financial & CA review metrics from backend canonical outputs.
 */
export function deriveClientFinancialSnapshot(
  client,
  taxCase,
  clientDocs = [],
  backendTaxComparison = null,
  backendReconciliation = null
) {
  const incomplete = isClientDataIncomplete(
    client,
    taxCase,
    clientDocs,
    backendTaxComparison,
    backendReconciliation
  )

  if (incomplete) {
    const uploadedCategories = new Set(
      (clientDocs || []).map((d) => normalizeDocumentCategory(d.category))
    )
    const missingDocs = []
    if (!uploadedCategories.has('Form 16') && client?.occupationProfile === 'SALARIED') {
      missingDocs.push('Form 16 (Part A & B)')
    }
    if (!uploadedCategories.has('Form 26AS')) missingDocs.push('TRACES Form 26AS')
    if (!uploadedCategories.has('AIS / TIS')) missingDocs.push('AIS / TIS Statement')
    if (!uploadedCategories.has('Bank Statement / Certificate')) {
      missingDocs.push('Bank Statement / Books / Financial Records')
    }

    return {
      isIncomplete: true,
      clientName: client?.name || 'Selected Client',
      pan: client?.pan || '—',
      grossIncome: 0,
      grossRevenue: 0,
      totalExpenses: 0,
      bookProfit: null,
      taxPaid: 0,
      taxLiability: null,
      refundAmount: 0,
      taxDueAmount: 0,
      isCorporatePreview: Boolean(client?.legalType === 'COMPANY'),
      isCaApproved: false,
      effectiveTaxRate: null,
      openDiscrepanciesCount: 0,
      totalFindingsCount: 0,
      missingIncomeIdentified: 0,
      discrepanciesResolvedCount: 0,
      incomeBreakdown: { salary: 0, hp: 0, pgbp: 0, cg: 0, os: 0 },
      missingDocs: missingDocs.length > 0 ? missingDocs : ['Source Financial Statements (PDF / XLSX / CSV)'],
      assumptions: [
        'Awaiting uploaded and extracted source documents before displaying financial totals.',
      ],
    }
  }

  const bt = backendTaxComparison
  const reconRows = backendReconciliation?.rows || []
  const findings =
    backendReconciliation?.validationSummary?.findings ||
    bt?.financialValidation?.findings ||
    []

  const isCorp = Boolean(bt?.isCorporatePreview || client?.legalType === 'COMPANY')
  const incSum = bt?.incomeSummary || {}
  const bizFin = bt?.businessFinancials || {}

  const salaryInc = Number(incSum.salary ?? taxCase?.incomes?.salary ?? 0)
  const hpInc = Number(incSum.houseProperty ?? taxCase?.incomes?.houseProperty ?? 0)
  const pgbpInc = Number(incSum.pgbp ?? taxCase?.incomes?.businessProfession ?? 0)
  const cgInc = Number(
    incSum.capitalGains ??
      ((taxCase?.incomes?.capitalGainsLTCG || 0) + (taxCase?.incomes?.capitalGainsSTCG || 0))
  )
  const osInc = Number(incSum.otherSources ?? taxCase?.incomes?.otherSources ?? 0)
  const gti = Number(
    incSum.grossTotalIncome || salaryInc + hpInc + pgbpInc + cgInc + osInc
  )

  const grossRevenue = Number(bizFin.gross_revenue || 0)
  const totalExpenses = Number(bizFin.total_expenses || 0)
  const hasActualBooks = Boolean(bizFin.has_actual_books || isCorp || grossRevenue > 0)
  const bookProfit =
    hasActualBooks && bizFin.book_profit !== null && bizFin.book_profit !== undefined
      ? Number(bizFin.book_profit)
      : null
  const profReceipts = Number(
    bizFin.gross_professional_receipts ||
      incSum.grossProfessionalReceipts ||
      (!hasActualBooks && pgbpInc > 0 ? pgbpInc : 0)
  )

  const headlineGross = grossRevenue > gti ? grossRevenue : gti
  const taxPaid = Number(
    bt?.totalPrepaidTax ??
      bt?.tdsPaid ??
      (taxCase?.taxesPaid?.totalTds || 0) + (taxCase?.taxesPaid?.advanceTax || 0)
  )

  const taxLiability = isCorp
    ? null
    : bt?.activeTaxLiability !== null && bt?.activeTaxLiability !== undefined
    ? Number(bt.activeTaxLiability)
    : null

  const refundAmount = isCorp ? 0 : Number(bt?.refundAmount ?? 0)
  const taxDueAmount = isCorp ? 0 : Number(bt?.taxDueAmount ?? 0)
  const effectiveTaxRate =
    !isCorp && gti > 0 && taxLiability !== null
      ? ((taxLiability / gti) * 100).toFixed(1)
      : null

  const openRows = reconRows.filter((r) => !r.isResolved && !r.isAccepted)
  const resolvedRows = reconRows.filter(
    (r) => (r.isResolved || r.isAccepted) && r.matchStatus !== 'MATCHED'
  )
  const nonPassedFindings = findings.filter(
    (f) => String(f.status || f.classification || '').toUpperCase() !== 'PASSED'
  )
  const missingIncomeIdentified = reconRows
    .filter((r) => Math.abs(Number(r.signedDifference ?? r.variance ?? 0)) > 0)
    .reduce((acc, r) => acc + Math.abs(Number(r.signedDifference ?? r.variance ?? 0)), 0)

  const sec80C = Number(bt?.deductionsSummary?.sec_80c ?? taxCase?.deductions?.sec80C ?? 0)
  const sec80CCD1B = Number(
    bt?.deductionsSummary?.sec_80ccd_1b_nps ?? taxCase?.deductions?.sec80CCD1B ?? 0
  )
  const sec80D = Number(bt?.deductionsSummary?.sec_80d_health ?? taxCase?.deductions?.sec80D ?? 0)
  const savingsInterest = Number(osInc || 0)
  const isCaApproved = Boolean(
    bt?.caSignOffStatus === 'CA_APPROVED' || taxCase?.approval?.isApproved
  )

  const occUpper = String(client?.occupationProfile || client?.legalType || 'INDIVIDUAL').toUpperCase()
  const customerSegment = isCorp
    ? 'COMPANY'
    : occUpper.includes('SHOP') || occUpper.includes('BUSINESS') || grossRevenue > 0
    ? 'SHOPKEEPER_BUSINESS'
    : occUpper.includes('STUDENT') || occUpper.includes('FREELANC') || occUpper.includes('PROFESSION') || (!hasActualBooks && profReceipts > 0)
    ? 'FREELANCER_STUDENT'
    : 'SALARIED'

  return {
    isIncomplete: false,
    clientName: client?.name || 'Taxpayer',
    pan: client?.pan || '—',
    isSyntheticDemo: Boolean(client?.isSyntheticDemo),
    taxpayerProfile: client?.occupationProfile || client?.legalType || 'INDIVIDUAL',
    customerSegment,
    hasActualBooks,
    isCorporatePreview: isCorp,
    isCaApproved,
    caReviewStatus: bt?.caReviewStatus || bt?.caSignOffStatus || 'DRAFT',
    selectedItrForm: bt?.selectedItrForm || client?.itrType || 'ITR-1',
    recommendedRegime: bt?.recommendedRegime || 'New Regime',
    grossIncome: headlineGross,
    grossTotalIncome: gti,
    grossRevenue,
    profReceipts,
    taxableProfit: pgbpInc,
    totalExpenses,
    bookProfit,
    taxPaid,
    taxLiability,
    refundAmount,
    taxDueAmount,
    effectiveTaxRate,
    estimatedExpenses: totalExpenses,
    savingsAndInvestments: sec80C + sec80CCD1B + sec80D,
    savingsInterest,
    ltcgUtilized: cgInc,
    sec80C,
    sec80CCD1B,
    sec80D,
    openDiscrepanciesCount: openRows.length,
    discrepanciesResolvedCount: resolvedRows.length,
    totalFindingsCount: nonPassedFindings.length,
    missingIncomeIdentified,
    incomeBreakdown: {
      salary: salaryInc,
      hp: hpInc,
      pgbp: pgbpInc,
      cg: cgInc,
      os: osInc,
    },
    findings,
    reconRows,
    assumptions: [
      'All income, revenue, expense, and tax credit figures come directly from validated backend documents and canonical records.',
      isCorp
        ? 'ITR-6 Preview: Book Profit (PBT) reflects P&L revenue minus operating expenses; Statutory Sec 32 depreciation & Sec 115BAA/MAT tax remain pending CA adjustment.'
        : 'Book Profit (where books exist) and Gross Receipts are strictly distinguished from Taxable Profit / GTI under Income Tax Act rules.',
    ],
  }
}

/**
 * Generates Bar Chart data strictly from current AY canonical financial streams (no fabricated multi-year multipliers).
 */
export function generateYoYData(client, snapshot) {
  if (!snapshot || snapshot.isIncomplete) return []

  const rows = []
  const profile = String(snapshot.taxpayerProfile || '').toUpperCase()
  if (snapshot.isCorporatePreview || profile === 'COMPANY') {
    rows.push({
      year: 'Corporate Revenue',
      income: snapshot.grossRevenue || 0,
      tax: 0,
      savings: 0,
    })
    rows.push({
      year: 'Operating Expenses',
      income: snapshot.totalExpenses || 0,
      tax: 0,
      savings: 0,
    })
    rows.push({
      year: 'Pre-Tax Profit (PBT)',
      income: snapshot.bookProfit ?? 0,
      tax: 0,
      savings: snapshot.taxPaid || 0,
    })
    return rows
  }

  if (snapshot.grossRevenue > 0) {
    rows.push({
      year: profile.includes('STUDENT') || profile.includes('FREELANC') ? 'Prof. Receipts' : 'Shop Sales',
      income: snapshot.grossRevenue,
      tax: 0,
      savings: 0,
    })
    if (snapshot.totalExpenses > 0) {
      rows.push({
        year: 'Operating Expenses',
        income: snapshot.totalExpenses,
        tax: 0,
        savings: 0,
      })
    }
    if (snapshot.bookProfit !== null) {
      rows.push({
        year: 'Net Book Profit / PGBP',
        income: snapshot.bookProfit,
        tax: 0,
        savings: 0,
      })
    }
    if ((snapshot.incomeBreakdown?.hp || 0) > 0 || (snapshot.incomeBreakdown?.os || 0) > 0) {
      rows.push({
        year: 'Rent & Interest',
        income: (snapshot.incomeBreakdown?.hp || 0) + (snapshot.incomeBreakdown?.os || 0),
        tax: 0,
        savings: 0,
      })
    }
  } else {
    rows.push({
      year: 'Gross Salary / GTI',
      income: snapshot.grossTotalIncome || snapshot.grossIncome || 0,
      tax: 0,
      savings: snapshot.savingsAndInvestments || 0,
    })
  }

  rows.push({
    year: 'Tax vs Credits',
    income: 0,
    tax: snapshot.taxLiability ?? 0,
    savings: snapshot.taxPaid || 0,
  })
  return rows
}

/**
 * Generates Pie Chart data strictly from actual populated income / revenue heads.
 */
export function generateAllocationData(client, snapshot) {
  if (!snapshot || snapshot.isIncomplete) return []

  const items = []
  const b = snapshot.incomeBreakdown || {}
  if (b.salary > 0) items.push({ name: 'Salary Income', value: b.salary, color: '#0f2b46' })
  if (b.pgbp > 0) items.push({ name: 'Business / PGBP', value: b.pgbp, color: '#0d9488' })
  if (b.hp > 0) items.push({ name: 'House Property', value: b.hp, color: '#3b82f6' })
  if (b.cg > 0) items.push({ name: 'Capital Gains', value: b.cg, color: '#8b5cf6' })
  if (b.os > 0) items.push({ name: 'Other Sources (Interest/Div)', value: b.os, color: '#f59e0b' })
  if (items.length === 0 && snapshot.grossIncome > 0) {
    items.push({ name: 'Gross Revenue / Income', value: snapshot.grossIncome, color: '#0f2b46' })
  }
  return items
}

/**
 * Generates 3 genuine CA Audit, Discrepancy & Compliance Insights grounded in real validation/reconciliation items.
 */
export function generateClientWealthInsights(client, taxCase, snapshot) {
  if (!snapshot || snapshot.isIncomplete) return []

  const insights = []
  const findings = snapshot.findings || []
  const reconRows = snapshot.reconRows || []

  // Insight 1: Primary Discrepancy / Missing Income / Corporate Preview Status
  const firstOpen = reconRows.find((r) => !r.isResolved && !r.isAccepted) || findings.find((f) => f.status !== 'PASSED')
  if (firstOpen) {
    insights.push({
      id: 'ins-recon',
      dotColor: 'bg-rose-400',
      title: `1. ${firstOpen.fieldLabel || firstOpen.title || 'Reconciliation Finding'}`,
      narrative:
        firstOpen.simpleExplanation ||
        firstOpen.explanation ||
        'Cross-document discrepancy flagged for CA review before approval.',
      action:
        firstOpen.recommendedAction ||
        'CA Action: Review & resolve variance in Reconciliation Matrix',
      badge: 'Discrepancy / Missing Info Identified',
    })
  } else {
    insights.push({
      id: 'ins-recon-clean',
      dotColor: 'bg-emerald-400',
      title: '1. Cross-Document Reconciliation Complete',
      narrative: `${reconRows.length} financial cross-check(s) verified across uploaded primary records, bank statements, and government tax credits (${snapshot.discrepanciesResolvedCount} variance(s) resolved).`,
      action: 'Ready for Workbench review & Final CA Preparation PDF generation',
      badge: 'Verified Multi-Source Integrity',
    })
  }

  // Insight 2: Regime / Corporate Preview Tax Insight
  if (snapshot.isCorporatePreview) {
    insights.push({
      id: 'ins-tax',
      dotColor: 'bg-amber-400',
      title: '2. Corporate Return Preview (ITR-6 Unsupported)',
      narrative: `P&L (${formatINR(snapshot.grossRevenue)} revenue, ${formatINR(snapshot.bookProfit ?? 0)} pre-tax profit) is extracted cleanly. Corporate tax calculation under Sec 115BAA or MAT u/s 115JB and Sec 32 tax depreciation require certified CA adjustments.`,
      action: 'Review P&L / Part A-BS schedules & export 19-sheet Excel workpaper',
      badge: 'Corporate Advisory Scope',
    })
  } else {
    const balanceLine =
      snapshot.refundAmount > 0
        ? `Estimated net refund due: ${formatINR(snapshot.refundAmount)}.`
        : `Estimated net tax payable: ${formatINR(snapshot.taxDueAmount)}.`
    insights.push({
      id: 'ins-tax',
      dotColor: 'bg-sky-400',
      title: `2. ${snapshot.selectedItrForm} • ${snapshot.recommendedRegime}`,
      narrative: `Gross Total Income is ${formatINR(snapshot.grossTotalIncome)} with computed tax liability of ${formatINR(snapshot.taxLiability ?? 0)} and prepaid tax credits of ${formatINR(snapshot.taxPaid)}. ${balanceLine}`,
      action: `Confirm schedule fields inside ${snapshot.selectedItrForm} Workbench`,
      badge: 'Deterministic Tax Position',
    })
  }

  // Insight 3: Governance / Non-Revenue & Source Evidence Status
  insights.push({
    id: 'ins-gov',
    dotColor: snapshot.isCaApproved ? 'bg-emerald-400' : 'bg-amber-400',
    title: snapshot.isCaApproved
      ? '3. CA Partner Governance: Approved'
      : '3. Governance State: Draft Workpaper',
    narrative: `Current snapshot is ${snapshot.isCaApproved ? 'CA Partner Approved' : 'in Draft preparation'}. Non-revenue credits (loan proceeds, family transfers) and missing receipts remain explicitly separated from taxable income.`,
    action: snapshot.isCaApproved
      ? 'Download Final Preparation PDF & 19-Sheet Workpaper'
      : 'Complete missing items & Partner sign-off before external utility filing',
    badge: snapshot.isCaApproved ? 'Partner Sign-Off Recorded' : 'Draft Review Pending',
  })

  return insights
}

/**
 * Generates Advance Tax Schedule strictly from actual prepaid / computed liability.
 */
export function generateAdvanceTaxSchedule(client, snapshot) {
  if (!snapshot || snapshot.isIncomplete || snapshot.isCorporatePreview || !snapshot.taxLiability) {
    return [
      { quarter: 'Q1 (June 15)', percentage: '15%', targetAmount: 0, paidAmount: 0, status: 'N/A', dueDate: '15 June' },
      { quarter: 'Q2 (Sept 15)', percentage: '45%', targetAmount: 0, paidAmount: 0, status: 'N/A', dueDate: '15 Sept' },
      { quarter: 'Q3 (Dec 15)', percentage: '75%', targetAmount: 0, paidAmount: 0, status: 'N/A', dueDate: '15 Dec' },
      { quarter: 'Q4 (March 15)', percentage: '100%', targetAmount: 0, paidAmount: 0, status: 'N/A', dueDate: '15 March' },
    ]
  }

  const netNeeded = Math.max(0, Number(snapshot.taxLiability || 0))
  const paid = Number(snapshot.taxPaid || 0)
  return [
    { quarter: 'Q1 (June 15)', percentage: '15%', targetAmount: Math.round(netNeeded * 0.15), paidAmount: Math.min(paid, Math.round(netNeeded * 0.15)), status: paid >= netNeeded * 0.15 ? 'COVERED' : 'CHECK_234C', dueDate: '15 June' },
    { quarter: 'Q2 (Sept 15)', percentage: '45%', targetAmount: Math.round(netNeeded * 0.45), paidAmount: Math.min(paid, Math.round(netNeeded * 0.45)), status: paid >= netNeeded * 0.45 ? 'COVERED' : 'CHECK_234C', dueDate: '15 Sept' },
    { quarter: 'Q3 (Dec 15)', percentage: '75%', targetAmount: Math.round(netNeeded * 0.75), paidAmount: Math.min(paid, Math.round(netNeeded * 0.75)), status: paid >= netNeeded * 0.75 ? 'COVERED' : 'CHECK_234C', dueDate: '15 Dec' },
    { quarter: 'Q4 (March 15)', percentage: '100%', targetAmount: netNeeded, paidAmount: paid, status: paid >= netNeeded ? 'COVERED' : 'BALANCE_DUE', dueDate: '15 March' },
  ]
}

/**
 * Generates client-tailored communication drafts referencing genuine status and findings.
 */
export function generateClientCommsDrafts(client, taxCase, snapshot, firmDetails, activeAy) {
  const clientName = client?.name || 'Taxpayer'
  const clientPhone = client?.phone || 'On File'
  const clientEmail = client?.email || 'On File'
  const openCount = snapshot?.openDiscrepanciesCount || 0

  return {
    MISSING_DOCS: {
      title: `Missing Information / Clarification Request (${clientName})`,
      channel: 'Client Portal & Email',
      recipient: `${clientName} (${clientEmail})`,
      message: `Dear ${clientName},\n\nGreetings from ${firmDetails.firmName}.\n\nWhile preparing your return for ${activeAy}, our team noted ${openCount > 0 ? `${openCount} open verification item(s)` : 'supporting tax statements'} requiring your confirmation or updated document upload via the Client Portal.\n\nWarm regards,\n${firmDetails.firmName}`,
    },
    DISCREPANCY_ALERT: {
      title: `Reconciliation Findings Summary (${clientName})`,
      channel: 'Client Portal & WhatsApp',
      recipient: `${clientName} (${clientPhone})`,
      message: `Dear ${clientName},\n\nWe have reconciled your uploaded records for ${activeAy}.\n\nKey Metrics:\n• Total Income / Revenue: ${formatINR(snapshot?.grossIncome || 0)}\n• Variance / Missing Items Flagged: ${formatINR(snapshot?.missingIncomeIdentified || 0)}\n• Open Items Awaiting Confirmation: ${openCount}\n\nPlease respond on your Client Portal so we can finalize your return.\n\nRegards,\n${firmDetails.firmName}`,
    },
    FILING_READY: {
      title: `ITR Preparation Summary Ready (${clientName})`,
      channel: 'Email',
      recipient: `${clientName} (${clientEmail})`,
      message: `Dear ${clientName},\n\nYour ${snapshot?.selectedItrForm || client?.itrType || 'ITR'} preparation workpaper for ${activeAy} (${snapshot?.isCaApproved ? 'CA Partner Approved' : 'Draft Review'}) is ready.\n\nHighlights:\n• Gross Total Income / Revenue: ${formatINR(snapshot?.grossIncome || 0)}\n• Prepaid Tax Credits: ${formatINR(snapshot?.taxPaid || 0)}\n• ${snapshot?.isCorporatePreview ? 'Corporate Tax: Pending CA Adjustment' : snapshot?.refundAmount > 0 ? `Estimated Refund: ${formatINR(snapshot.refundAmount)}` : `Net Payable: ${formatINR(snapshot?.taxDueAmount || 0)}`}\n\nRegards,\n${firmDetails.firmName}`,
    },
  }
}
