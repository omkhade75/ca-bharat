// Unified 10-Stage Customer Workflow Registry (Centralized Single Source of Truth)
// Stage completion is derived strictly from persisted backend case/document/reconciliation/calculation/approval state.

export const TEN_WORKFLOW_STAGES = [
  {
    number: 1,
    key: 'customer_onboarding',
    label: 'Client Profile',
    shortLabel: '1. Client Info',
    engine: 'PRACTICE',
    engineLabel: 'Practice Setup',
    to: '/firm-clients?tab=CLIENTS&stage=1',
    happens: 'Add client details, PAN, and select their income sources (Salary, Business, Rent, Interest).',
    need: 'Name, PAN, contact details & income types',
    output: 'Active client file with matching document checklist',
  },
  {
    number: 2,
    key: 'doc_collection',
    label: 'Document Upload',
    shortLabel: '2. Documents',
    engine: 'ENGINE_1',
    engineLabel: 'Tax Filing',
    to: '/document-intelligence?tab=VAULT&stage=2',
    happens: 'Upload client PDFs, Excel, CSV, or scanned bills into the client folder.',
    need: 'Form 16/16A, 26AS, AIS/TIS, bank statements, P&L, balance sheet, GST, invoices',
    output: 'All required client documents saved with collection status',
  },
  {
    number: 3,
    key: 'doc_extraction',
    label: 'Read Documents',
    shortLabel: '3. Read Docs',
    engine: 'ENGINE_1',
    engineLabel: 'Tax Filing',
    to: '/document-intelligence?tab=EXTRACTED_REVIEW&stage=3',
    happens: 'Reads uploaded files and pulls out salary, TDS, bank interest, and income figures with page proofs.',
    need: 'Uploaded PDF, Excel, CSV, or photo files from Step 2',
    output: 'Extracted income & TDS figures with original page references',
  },
  {
    number: 4,
    key: 'financial_validation',
    label: 'Check Figures',
    shortLabel: '4. Check Data',
    engine: 'ENGINE_1',
    engineLabel: 'Tax Filing',
    to: '/document-intelligence?tab=VALIDATION&stage=4',
    happens: 'Checks for duplicate files, ledger totals, non-taxable transfers, and any missing proofs.',
    need: 'Figures read from tax, bank, and business statements',
    output: 'Checked figures ready for reconciliation with clear missing items',
  },
  {
    number: 5,
    key: 'reconciliation',
    label: 'Match 26AS & AIS',
    shortLabel: '5. Reconcile',
    engine: 'ENGINE_1',
    engineLabel: 'Tax Filing',
    to: '/tax-reconciliation?tab=RECONCILIATION&stage=5',
    happens: 'Compares salary, TDS, turnover, rent, and interest across Form 16, 26AS, AIS, and bank statements.',
    need: 'Form 16/16A, Form 26AS, AIS/TIS, GST summary & bank records',
    output: 'Mismatch list and CA resolution notes',
  },
  {
    number: 6,
    key: 'tax_computation',
    label: 'Tax Calculation',
    shortLabel: '6. Tax Summary',
    engine: 'ENGINE_1',
    engineLabel: 'Tax Filing',
    to: '/tax-reconciliation?tab=OPTIMIZER&stage=6',
    happens: 'Selects the right ITR form and compares Old vs New Tax Regime side by side.',
    need: 'Matched income heads, deductions, and verified TDS/advance tax',
    output: 'ITR form recommendation & Old vs New Regime tax summary',
  },
  {
    number: 7,
    key: 'itr_preparation',
    label: 'ITR Preparation',
    shortLabel: '7. Prepare ITR',
    engine: 'ENGINE_1',
    engineLabel: 'Tax Filing',
    to: '/itr-workbench?stage=7',
    happens: 'Review and edit ITR schedules side by side with client documents.',
    need: 'Verified income values and any manual CA adjustments',
    output: 'Completed ITR schedules with source proof for every figure',
  },
  {
    number: 8,
    key: 'ca_review',
    label: 'CA Review & Sign-Off',
    shortLabel: '8. CA Approval',
    engine: 'ENGINE_1',
    engineLabel: 'Tax Filing',
    to: '/tax-reconciliation?tab=CA_SIGN_OFF&stage=8',
    happens: 'CA Partner reviews final checks, resolves flags, and gives final filing approval.',
    need: 'Resolved mismatches, completed fields & CA Partner approval note',
    output: 'CA-approved filing record ready for report export',
  },
  {
    number: 9,
    key: 'filing_reports',
    label: 'Reports & Export',
    shortLabel: '9. Reports',
    engine: 'ENGINE_1',
    engineLabel: 'Tax Filing',
    to: '/tax-reconciliation?tab=CA_SIGN_OFF&stage=9',
    happens: 'Downloads ITR preparation PDF, Excel computation workbook, and filing summary.',
    need: 'CA-approved tax computation',
    output: 'Client computation PDF & Excel files ready for portal filing',
  },
  {
    number: 10,
    key: 'financial_insights',
    label: 'Client Insights',
    shortLabel: '10. Insights',
    engine: 'ENGINE_2',
    engineLabel: 'Client Advisory',
    to: '/insights-delivery?stage=10',
    happens: 'Turns the client return into an annual financial summary and tax-saving tips.',
    need: 'Completed income, tax, and deduction summary',
    output: 'Client-friendly Annual Report & Tax Advisory notes',
  },
]

export function detectCurrentStageNumber(pathname = '', search = '') {
  const params = new URLSearchParams(search || '')
  const explicitStage = Number(params.get('stage'))
  if (explicitStage >= 1 && explicitStage <= 10) {
    return explicitStage
  }
  const tab = (params.get('tab') || '').toUpperCase()
  if (pathname.startsWith('/firm-clients')) return 1
  if (pathname.startsWith('/document-intelligence')) {
    if (tab === 'VALIDATION') return 4
    if (tab === 'EXTRACTED_REVIEW') return 3
    return 2
  }
  if (pathname.startsWith('/itr-workbench')) {
    return params.get('mode') === 'WORKPAPERS' ? 9 : 7
  }
  if (pathname.startsWith('/tax-reconciliation')) {
    if (tab === 'ITR_WORKBENCH') return 7
    if (tab === 'OPTIMIZER' || tab === 'ITR_SELECTION') return 6
    if (tab === 'REPORTS') return 9
    if (tab === 'CA_SIGN_OFF') return 8
    return 5
  }
  if (pathname.startsWith('/insights-delivery') || pathname.startsWith('/financial-insights')) {
    return 10
  }
  return 1
}

export function computeBackendStageSummary({
  activeClient,
  activeTaxCase,
  activeClientDocs = [],
  backendReconciliation = null,
  backendTaxComparison = null,
  backendInsights = null,
  clientArtifacts = [],
  firmQueueItem = null,
} = {}) {
  if (!activeClient) {
    return {
      stages: TEN_WORKFLOW_STAGES.map((s) => ({ ...s, state: 'PENDING' })),
      completedCount: 0,
      docCount: 0,
      extractedDocCount: 0,
      unresolvedReconCount: 0,
      validationIssueCount: 0,
      outstandingIssuesCount: 0,
      prepStatus: 'NO_CUSTOMER',
      reviewStatus: 'NO_CUSTOMER',
      isApproved: false,
      assignedStaffName: null,
    }
  }

  const docs = Array.isArray(activeClientDocs) ? activeClientDocs : []
  const docCount = docs.length
  const failedDocsCount = docs.filter((d) =>
    ['PARSING_FAILED', 'FAILED'].includes(String(d.processingStatus || d.status || '').toUpperCase())
  ).length
  const manualReviewDocsCount = docs.filter(
    (d) =>
      Boolean(d.requiresManualReview) ||
      ['OCR_REVIEW', 'UNSUPPORTED_OR_OCR_PENDING'].includes(String(d.processingStatus || '').toUpperCase())
  ).length
  const extractedDocCount = docs.filter((d) =>
    ['EXTRACTED', 'VERIFIED', 'OCR_REVIEW', 'PROCESSED', 'CA_CORRECTED', 'PARSED'].includes(
      String(d.processingStatus || d.status || d.extractionStatus || '').toUpperCase()
    ) || Boolean(d.extractedData && Object.keys(d.extractedData).length > 0)
  ).length

  const reconRows = Array.isArray(backendReconciliation?.rows)
    ? backendReconciliation.rows
    : []
  const unresolvedReconCount = reconRows.length > 0
    ? reconRows.filter((r) => !(r.isResolved || r.isAccepted)).length
    : Number(firmQueueItem?.unresolved_recon_count ?? activeClient.discrepancyCount ?? 0)

  const valFindings = Array.isArray(backendTaxComparison?.financialValidation?.findings)
    ? backendTaxComparison.financialValidation.findings
    : Array.isArray(backendReconciliation?.validationSummary?.findings)
    ? backendReconciliation.validationSummary.findings
    : []
  const validationBlockingCount = valFindings.filter(
    (f) => String(f?.status || '').toUpperCase() === 'BLOCKING_ISSUE'
  ).length
  const validationIssueCount = valFindings.filter(
    (f) => String(f?.status || '').toUpperCase() !== 'PASSED'
  ).length

  const hasReconData = reconRows.length > 0 || (extractedDocCount > 0 && firmQueueItem?.total_recon_count > 0)
  const hasTaxComputed = Boolean(
    backendTaxComparison &&
      (backendTaxComparison.isCorporatePreview ||
        backendTaxComparison.recommendedRegime ||
        backendTaxComparison.taxPayable != null ||
        backendTaxComparison.newRegime ||
        (backendTaxComparison.incomeSummary && Object.keys(backendTaxComparison.incomeSummary).length > 0))
  )

  const filingStatus = String(
    firmQueueItem?.filing_status || activeTaxCase?.filingStatus || ''
  ).toUpperCase()
  const signOffStatus = String(
    backendTaxComparison?.caSignOffStatus || activeTaxCase?.caSignOffStatus || ''
  ).toUpperCase()
  const isApproved =
    signOffStatus === 'CA_APPROVED' ||
    ['CA_APPROVED', 'READY_FOR_FILING', 'EXPORTED_FOR_OFFLINE_UTILITY', 'EXTERNALLY_SUBMITTED', 'VERIFIED_ON_TIME', 'VERIFIED_LATE'].includes(filingStatus) ||
    Boolean(activeTaxCase?.approval?.isApproved)

  const artifactTypes = new Set((Array.isArray(clientArtifacts) ? clientArtifacts : []).map((a) => a.artifact_type))
  const hasPreparedItr1Artifacts =
    artifactTypes.has('ITR1_PREPARED_PDF') ||
    artifactTypes.has('ITR1_PREPARATION_JSON') ||
    artifactTypes.has('CONSOLIDATED_WORKPAPER_EXCEL')
  const hasWorkpapers =
    Boolean(firmQueueItem?.has_workpaper) ||
    hasPreparedItr1Artifacts ||
    isApproved ||
    (extractedDocCount > 0 && hasTaxComputed)

  const docCompStatus = String(firmQueueItem?.document_completeness_status || '').toUpperCase()
  const missingChecklistCount = Array.isArray(activeClient?.dynamicChecklist)
    ? activeClient.dynamicChecklist.filter((i) => i.mandatory && i.status !== 'RECEIVED' && i.status !== 'WAIVED').length
    : 0
  const docsCollectedDone = docCompStatus
    ? docCompStatus === 'ALL_REQUIRED_RECEIVED'
    : docCount > 0 && missingChecklistCount === 0
  const docsCollectionAttention =
    docCompStatus === 'REPLACEMENT_OR_REVIEW_REQUIRED' ||
    failedDocsCount > 0 ||
    docs.some((d) => d.isDuplicate)

  const extractionDone = docCount > 0 && extractedDocCount >= docCount && failedDocsCount === 0
  const validationDone = extractionDone && validationIssueCount === 0
  const reconDone = extractionDone && (hasReconData ? unresolvedReconCount === 0 : false)
  const computeDone = extractionDone && hasTaxComputed
  const workbenchReady = computeDone && unresolvedReconCount === 0
  const caReviewDone = isApproved
  const caReviewBlocked =
    filingStatus === 'REJECTED' ||
    filingStatus === 'VALIDATION_FAILED' ||
    failedDocsCount > 0 ||
    validationBlockingCount > 0 ||
    unresolvedReconCount > 0
  const workpapersDone = hasWorkpapers && extractedDocCount > 0 && isApproved
  const insightsDone =
    backendInsights?.status === 'READY' ||
    (computeDone && !backendTaxComparison?.isCorporatePreview) ||
    Boolean(backendTaxComparison?.isCorporatePreview && extractionDone)

  const stage3State = failedDocsCount > 0 && extractedDocCount === 0
    ? 'BLOCKED'
    : (failedDocsCount > 0 || manualReviewDocsCount > 0)
    ? 'ATTENTION'
    : extractionDone
    ? 'DONE'
    : extractedDocCount > 0
    ? 'IN_PROGRESS'
    : 'PENDING'

  const stage4State = validationBlockingCount > 0
    ? 'BLOCKED'
    : validationDone
    ? 'DONE'
    : extractionDone || extractedDocCount > 0
    ? 'ATTENTION'
    : 'PENDING'

  const stage5State = reconDone
    ? 'DONE'
    : unresolvedReconCount > 0
    ? 'ATTENTION'
    : hasReconData
    ? 'IN_PROGRESS'
    : 'PENDING'

  const stage7State = hasPreparedItr1Artifacts && workbenchReady
    ? 'DONE'
    : workbenchReady
    ? 'IN_PROGRESS'
    : computeDone && unresolvedReconCount > 0
    ? 'BLOCKED'
    : computeDone
    ? 'ATTENTION'
    : 'PENDING'

  const stage8State = caReviewDone
    ? 'DONE'
    : caReviewBlocked
    ? 'BLOCKED'
    : (reconDone && computeDone) || filingStatus === 'READY_FOR_CA_REVIEW'
    ? 'IN_PROGRESS'
    : 'PENDING'

  const stage9State = filingStatus === 'REJECTED'
    ? 'BLOCKED'
    : workpapersDone
    ? 'DONE'
    : hasWorkpapers
    ? 'IN_PROGRESS'
    : 'PENDING'

  const statusList = [
    Boolean(activeClient.name && activeClient.pan) ? 'DONE' : 'PENDING',
    docsCollectedDone ? 'DONE' : docsCollectionAttention ? 'ATTENTION' : docCount > 0 ? 'IN_PROGRESS' : 'PENDING',
    stage3State,
    stage4State,
    stage5State,
    computeDone ? 'DONE' : 'PENDING',
    stage7State,
    stage8State,
    stage9State,
    insightsDone ? 'DONE' : 'PENDING',
  ]

  const stages = TEN_WORKFLOW_STAGES.map((st, idx) => ({
    ...st,
    state: statusList[idx],
  }))

  const completedCount = stages.filter((s) => s.state === 'DONE').length
  const outstandingIssuesCount = unresolvedReconCount + validationIssueCount

  return {
    stages,
    completedCount,
    docCount,
    extractedDocCount,
    unresolvedReconCount,
    validationIssueCount,
    outstandingIssuesCount,
    prepStatus: isApproved ? 'CA_APPROVED' : hasTaxComputed ? 'PREPARED_DRAFT' : 'IN_PROGRESS',
    reviewStatus: unresolvedReconCount > 0
      ? `${unresolvedReconCount} Open Recon`
      : validationIssueCount > 0
      ? `${validationIssueCount} Validation Review`
      : isApproved
      ? 'CA Verified'
      : extractionDone
      ? 'Reviewed'
      : 'Awaiting Extraction',
    isApproved,
    assignedStaffName: firmQueueItem?.assigned_staff_name || activeTaxCase?.assignedStaffName || 'CA Partner / Practice Queue',
  }
}
