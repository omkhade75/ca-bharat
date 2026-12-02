// Unified 10-Stage Customer Workflow Helpers (CA Bharat AI Sprint 03)
// Stage completion is derived strictly from persisted backend case/document/reconciliation/calculation/approval state.

export const TEN_WORKFLOW_STAGES = [
  {
    number: 1,
    key: 'customer_info',
    label: 'Customer Information',
    shortLabel: '1. Profile',
    to: '/firm-clients?tab=CLIENTS&stage=1',
  },
  {
    number: 2,
    key: 'doc_collection',
    label: 'Document Collection',
    shortLabel: '2. Docs',
    to: '/document-intelligence?tab=VAULT&stage=2',
  },
  {
    number: 3,
    key: 'doc_extraction',
    label: 'Document Extraction',
    shortLabel: '3. Extract',
    to: '/document-intelligence?tab=EXTRACTED_REVIEW&stage=3',
  },
  {
    number: 4,
    key: 'validation',
    label: 'Validation',
    shortLabel: '4. Validate',
    to: '/document-intelligence?tab=VALIDATION&stage=4',
  },
  {
    number: 5,
    key: 'reconciliation',
    label: 'Reconciliation',
    shortLabel: '5. Reconcile',
    to: '/tax-reconciliation?tab=RECONCILIATION&stage=5',
  },
  {
    number: 6,
    key: 'tax_computation',
    label: 'Tax Computation',
    shortLabel: '6. Compute',
    to: '/tax-reconciliation?tab=OPTIMIZER&stage=6',
  },
  {
    number: 7,
    key: 'itr_preparation',
    label: 'ITR Preparation',
    shortLabel: '7. ITR Studio',
    to: '/itr-workbench?stage=7',
  },
  {
    number: 8,
    key: 'ca_review',
    label: 'CA Review',
    shortLabel: '8. CA Review',
    to: '/tax-reconciliation?tab=CA_SIGN_OFF&stage=8',
  },
  {
    number: 9,
    key: 'filing_workpapers',
    label: 'Filing Workpapers',
    shortLabel: '9. Workpapers',
    to: '/itr-workbench?mode=WORKPAPERS&stage=9',
  },
  {
    number: 10,
    key: 'financial_insights',
    label: 'Financial Insights',
    shortLabel: '10. Insights',
    to: '/insights-delivery?stage=10',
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
  const extractedDocCount = docs.filter((d) =>
    ['EXTRACTED', 'VERIFIED', 'OCR_REVIEW', 'PROCESSED', 'CA_CORRECTED'].includes(
      String(d.status || d.processingStatus || d.extractionStatus || '').toUpperCase()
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
    : []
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

  const hasWorkpapers =
    Boolean(firmQueueItem?.has_workpaper) ||
    isApproved ||
    (extractedDocCount > 0 && hasTaxComputed)

  const docCompStatus = String(firmQueueItem?.document_completeness_status || '').toUpperCase()
  const docsCollectedDone = docCompStatus
    ? docCompStatus === 'ALL_REQUIRED_RECEIVED'
    : docCount > 0
  const docsCollectionAttention = docCompStatus === 'REPLACEMENT_OR_REVIEW_REQUIRED'
  const extractionDone = docCount > 0 && extractedDocCount >= docCount
  const validationDone = extractionDone && validationIssueCount === 0
  const reconDone = extractionDone && (hasReconData ? unresolvedReconCount === 0 : false)
  const computeDone = extractionDone && hasTaxComputed
  const workbenchReady = computeDone && unresolvedReconCount === 0
  const caReviewDone = isApproved
  const workpapersDone = hasWorkpapers && extractedDocCount > 0
  const insightsDone = computeDone && !backendTaxComparison?.isCorporatePreview
    ? true
    : Boolean(backendTaxComparison?.isCorporatePreview && extractionDone)

  const statusList = [
    Boolean(activeClient.name && activeClient.pan) ? 'DONE' : 'PENDING',
    docsCollectedDone ? 'DONE' : docsCollectionAttention ? 'ATTENTION' : docCount > 0 ? 'IN_PROGRESS' : 'PENDING',
    extractionDone ? 'DONE' : extractedDocCount > 0 ? 'IN_PROGRESS' : 'PENDING',
    validationDone ? 'DONE' : extractionDone ? 'ATTENTION' : 'PENDING',
    reconDone ? 'DONE' : unresolvedReconCount > 0 ? 'ATTENTION' : hasReconData ? 'IN_PROGRESS' : 'PENDING',
    computeDone ? 'DONE' : 'PENDING',
    workbenchReady ? 'DONE' : computeDone ? 'IN_PROGRESS' : 'PENDING',
    caReviewDone ? 'DONE' : filingStatus === 'READY_FOR_CA_REVIEW' ? 'IN_PROGRESS' : 'PENDING',
    workpapersDone ? 'DONE' : 'PENDING',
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
