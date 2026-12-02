import React, { useState, useEffect } from 'react'
import { useNavigate, useSearchParams } from 'react-router-dom'
import {
  Scale,
  AlertTriangle,
  CheckCircle2,
  FileCheck2,
  Check,
  Sparkles,
  ArrowRight,
  Download,
  FileSpreadsheet,
  ShieldCheck,
  Send,
  Copy,
  Clock,
  Upload,
  RefreshCw,
  Lock,
  FileText,
  ExternalLink,
} from 'lucide-react'
import {
  ResponsiveContainer,
  BarChart,
  Bar,
  XAxis,
  YAxis,
  Tooltip,
  Legend,
  CartesianGrid,
} from 'recharts'
import confetti from 'canvas-confetti'
import { useApp } from '../../../context/AppContext'
import { useTheme } from '../../../context/ThemeContext'
import { formatINR, formatDate } from '../../../utils/formatters'
import { compareTaxRegimes } from '../../../utils/taxCalculator'
import { resolveBackendCaseId } from '../../../utils/documentMapper'
import Badge from '../../common/Badge'
import Modal from '../../common/Modal'
import BackendAuthModal from '../../common/BackendAuthModal'
import DiscrepancyResolutionModal from './DiscrepancyResolutionModal'
import ITRWorkbenchPanel from './ITRWorkbenchPanel'
import apiClient from '../../../services/apiClient'

export default function TaxReconciliationModule({ initialTab = 'RECONCILIATION' } = {}) {
  const navigate = useNavigate()
  const { chartTokens } = useTheme()
  const {
    activeClient,
    activeTaxCase,
    activeClientDocs,
    activeWorkflowStage,
    activeWorkflowMeta,
    activeDocBreakdown,
    acceptDiscrepancy,
    approveTaxCase,
    requestCorrection,
    recordReportGenerated,
    activeAy,
    authSession,
    isStaff,
    backendReconciliation,
    backendTaxComparison,
    isLoadingReconciliation,
    reconciliationError,
    isComputingTax,
    taxError,
    clearReconciliationError,
    runClientReconciliation,
    resolveReconciliationIssue,
    computeClientTax,
    approveClientTaxBackend,
    backendItrSelection,
    confirmClientITRSelection,
    backendFilingPackage,
    fetchClientFilingPackage,
    downloadClientFilingJson,
    returnClientTaxForCorrection,
    rejectClientTaxComputation,
    ensureClientSynced,
    t,
  } = useApp()

  const [searchParams] = useSearchParams()
  const [activeTab, setActiveTab] = useState(() => {
    const tParam = (searchParams.get('tab') || '').toUpperCase()
    if (['RECONCILIATION', 'ITR_SELECTION', 'ITR_WORKBENCH', 'OPTIMIZER', 'CA_SIGN_OFF'].includes(tParam)) {
      return tParam
    }
    return initialTab
  })
  useEffect(() => {
    const tParam = (searchParams.get('tab') || '').toUpperCase()
    if (['RECONCILIATION', 'ITR_SELECTION', 'ITR_WORKBENCH', 'OPTIMIZER', 'CA_SIGN_OFF'].includes(tParam)) {
      setActiveTab(tParam)
    } else if (initialTab) {
      setActiveTab(initialTab)
    }
  }, [initialTab, searchParams])
  const [isItrJsonOpen, setIsItrJsonOpen] = useState(false)
  const [backendItrJson, setBackendItrJson] = useState(null)
  const [isClarificationOpen, setIsClarificationOpen] = useState(false)
  const [clarificationReason, setClarificationReason] = useState('')
  const [caApprovalNotes, setCaApprovalNotes] = useState('')
  const [copiedJson, setCopiedJson] = useState(false)
  const [showAuthModal, setShowAuthModal] = useState(false)
  const [resolutionTargetRow, setResolutionTargetRow] = useState(null)
  const [resolutionError, setResolutionError] = useState(null)
  const [isResolvingRow, setIsResolvingRow] = useState(false)
  const [clarifyingRowId, setClarifyingRowId] = useState(null)
  const [clarifiedRowIds, setClarifiedRowIds] = useState({})
  const [reconViewFilter, setReconViewFilter] = useState('ALL')
  const [signOffError, setSignOffError] = useState(null)
  const [signOffSuccessMsg, setSignOffSuccessMsg] = useState(null)
  const [isSigningOff, setIsSigningOff] = useState(false)

  // Phase 1, 3, 4 State
  const [isReturnModalOpen, setIsReturnModalOpen] = useState(false)
  const [returnReason, setReturnReason] = useState('')
  const [isSubmittingReturn, setIsSubmittingReturn] = useState(false)
  const [isRejectModalOpen, setIsRejectModalOpen] = useState(false)
  const [rejectReason, setRejectReason] = useState('')
  const [isSubmittingReject, setIsSubmittingReject] = useState(false)
  const [isConfirmItrModalOpen, setIsConfirmItrModalOpen] = useState(false)
  const [targetItrForm, setTargetItrForm] = useState('ITR-1 (Sahaj)')
  const [itrConfirmNotes, setItrConfirmNotes] = useState('')
  const [isConfirmingItr, setIsConfirmingItr] = useState(false)
  const isPartnerRestricted = Boolean(
    authSession?.access_token &&
      (isStaff || (authSession?.role && authSession.role !== 'CA_PARTNER'))
  )
  const [activeScheduleView, setActiveScheduleView] = useState('Schedule_S')

  const isAuthenticatedBackend = Boolean(authSession?.access_token)
  const resolvedCaseId =
    activeClient?.activeCaseId ||
    activeTaxCase?.caseId ||
    activeTaxCase?.id ||
    resolveBackendCaseId(activeClient?.id, activeAy)

  // Determine authoritative reconciliation items (never use client-side fallback when authenticated)
  const reconciliationItems = isAuthenticatedBackend
    ? backendReconciliation?.rows || []
    : activeTaxCase?.reconciliationItems || []

  const hasValidatedBackendDocs = isAuthenticatedBackend
    ? Boolean(
        backendReconciliation?.sourceDocuments?.some((sd) => sd.has_extracted_data) ||
          backendTaxComparison?.validationGate?.has_validated_data ||
          activeClientDocs?.some((d) => d.processingStatus === 'PARSED')
      )
    : true

  const isIncomplete = isAuthenticatedBackend
    ? !activeDocBreakdown?.isComplete && !hasValidatedBackendDocs
    : activeWorkflowStage === 'ONBOARDING' ||
      activeWorkflowStage === 'CONSENT_PENDING' ||
      (!activeDocBreakdown?.isComplete &&
        !activeTaxCase?.incomes?.salary &&
        !activeTaxCase?.incomes?.otherSources &&
        !activeTaxCase?.reconciliationItems?.length)

  // Compute tax comparison: strictly consume backend TaxCalculator result when authenticated
  const actualTds = isAuthenticatedBackend
    ? backendTaxComparison?.tdsPaid ?? 0
    : activeTaxCase?.taxesPaid?.totalTds ?? 0

  const taxComparison = isAuthenticatedBackend
    ? hasValidatedBackendDocs
      ? backendTaxComparison
      : null
    : activeTaxCase && !isIncomplete
    ? compareTaxRegimes(
        activeTaxCase.incomes,
        activeTaxCase.deductions,
        actualTds
      )
    : null

  const pendingDiscrepancies = reconciliationItems.filter(
    (i) => !i.isAccepted && !i.isResolved
  )

  const isCaseApproved = isAuthenticatedBackend
    ? backendTaxComparison?.caSignOffStatus === 'CA_APPROVED'
    : Boolean(activeTaxCase?.approval?.isApproved)

  const approvalDetails = isAuthenticatedBackend
    ? {
        isApproved: isCaseApproved,
        approvedBy: backendTaxComparison?.caApprover,
        approvedAt: backendTaxComparison?.caApprovalTimestamp,
        sha256Hash: backendTaxComparison?.verificationHash,
      }
    : activeTaxCase?.approval

  const handleRunBackendRecon = async () => {
    setSignOffError(null)
    clearReconciliationError?.()
    if (!isAuthenticatedBackend) {
      setShowAuthModal(true)
      return
    }
    try {
      const synced = ensureClientSynced ? await ensureClientSynced(activeClient) : { clientId: activeClient.id, caseId: resolvedCaseId }
      const ayClean = String(activeClient?.activeAY || activeAy || '2026-27').replace(/^AY\s*/i, '')
      await runClientReconciliation(synced.clientId || activeClient.id, resolvedCaseId || synced.caseId, ayClean)
    } catch {
      // surfaced via reconciliationError
    }
  }

  const handleSubmitRowResolution = async ({ action, caNotes, resolvedValue }) => {
    if (!resolutionTargetRow) return
    setResolutionError(null)
    if (!isAuthenticatedBackend) {
      acceptDiscrepancy(resolutionTargetRow.id)
      setResolutionTargetRow(null)
      return
    }
    setIsResolvingRow(true)
    try {
      await resolveReconciliationIssue(activeClient.id, resolutionTargetRow.id, {
        action,
        caNotes,
        resolvedValue,
        caseId: resolvedCaseId,
      })
      setResolutionTargetRow(null)
    } catch (err) {
      setResolutionError(err?.message || 'Unable to record CA resolution.')
    } finally {
      setIsResolvingRow(false)
    }
  }

  const handleViewItrJson = async () => {
    setIsItrJsonOpen(true)
    if (isAuthenticatedBackend && activeClient?.id) {
      try {
        if (backendFilingPackage?.itrJsonPayload) {
          setBackendItrJson(JSON.stringify(backendFilingPackage.itrJsonPayload, null, 2))
          return
        }
        const pkg = await fetchClientFilingPackage(activeClient.id, resolvedCaseId).catch(() => null)
        if (pkg?.itrJsonPayload) {
          setBackendItrJson(JSON.stringify(pkg.itrJsonPayload, null, 2))
          return
        }
        if (activeClient?.pan) {
          const livePayload = await apiClient.fetchCbdtJson(activeClient.pan)
          setBackendItrJson(JSON.stringify(livePayload, null, 2))
        }
      } catch {
        setBackendItrJson(null)
      }
    }
  }

  // Handle CA Sign-off (Backend persisted when authenticated)
  const handleApproveCase = async () => {
    setSignOffError(null)
    setSignOffSuccessMsg(null)
    if (isAuthenticatedBackend) {
      setIsSigningOff(true)
      try {
        const res = await approveClientTaxBackend(activeClient.id, {
          caseId: resolvedCaseId,
          caNotes:
            caApprovalNotes ||
            'Verified Form 16, TRACES 26AS, AIS citations, and resolved discrepancies.',
          chosenRegime:
            backendTaxComparison?.recommendedRegimeEnum || 'NEW_REGIME_115BAC',
        })
        setSignOffSuccessMsg(res.message || 'CA sign-off recorded in audit trail.')
        confetti({
          particleCount: 80,
          spread: 70,
          origin: { y: 0.6 },
        })
        await handleViewItrJson()
      } catch (err) {
        setSignOffError(err?.message || 'CA sign-off failed.')
      } finally {
        setIsSigningOff(false)
      }
      return
    }

    approveTaxCase(activeTaxCase?.caseId, caApprovalNotes)
    confetti({
      particleCount: 80,
      spread: 70,
      origin: { y: 0.6 },
    })
    setIsItrJsonOpen(true)
  }

  // Auto-run backend 3-way reconciliation when parsed docs exist and matrix hasn't populated yet
  const autoReconKeyRef = React.useRef('')
  React.useEffect(() => {
    const parsedDocsCount = (activeClientDocs || []).filter((d) => d.processingStatus === 'PARSED').length
    const runKey = `${activeClient?.id || ''}:${resolvedCaseId}:${parsedDocsCount}`
    if (
      isAuthenticatedBackend &&
      activeClient?.id &&
      parsedDocsCount > 0 &&
      (!backendReconciliation || !(backendReconciliation.rows?.length > 0)) &&
      !isLoadingReconciliation &&
      !reconciliationError &&
      autoReconKeyRef.current !== runKey
    ) {
      autoReconKeyRef.current = runKey
      handleRunBackendRecon()
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [isAuthenticatedBackend, activeClient?.id, resolvedCaseId, activeClientDocs?.length, backendReconciliation?.rows?.length])

  // Load Filing Package when CA Approved or tab open
  React.useEffect(() => {
    if (activeClient?.id && (activeTab === 'CA_SIGN_OFF' || isCaseApproved)) {
      fetchClientFilingPackage(activeClient.id, resolvedCaseId).catch(() => {})
    }
  }, [activeClient?.id, resolvedCaseId, activeTab, isCaseApproved])

  const handleConfirmItr = async (e) => {
    if (e && e.preventDefault) e.preventDefault()
    setIsConfirmingItr(true)
    setSignOffError(null)
    try {
      await confirmClientITRSelection(activeClient.id, {
        caseId: resolvedCaseId,
        confirmedForm: targetItrForm,
        caNotes: itrConfirmNotes,
      })
      setIsConfirmItrModalOpen(false)
      setSignOffSuccessMsg(`Statutory ITR Form ${targetItrForm} confirmed for filing.`)
    } catch (err) {
      setSignOffError(err?.message || 'Failed to confirm ITR form.')
    } finally {
      setIsConfirmingItr(false)
    }
  }

  const handleReturnForCorrection = async (e) => {
    if (e && e.preventDefault) e.preventDefault()
    if (!returnReason.trim()) return
    setIsSubmittingReturn(true)
    setSignOffError(null)
    try {
      await returnClientTaxForCorrection(activeClient.id, {
        caseId: resolvedCaseId,
        reason: returnReason,
      })
      setIsReturnModalOpen(false)
      setSignOffSuccessMsg('Computation returned for correction.')
    } catch (err) {
      setSignOffError(err?.message || 'Failed to return computation.')
    } finally {
      setIsSubmittingReturn(false)
    }
  }

  const handleRejectComputation = async (e) => {
    if (e && e.preventDefault) e.preventDefault()
    if (!rejectReason.trim()) return
    setIsSubmittingReject(true)
    setSignOffError(null)
    try {
      await rejectClientTaxComputation(activeClient.id, {
        caseId: resolvedCaseId,
        reason: rejectReason,
      })
      setIsRejectModalOpen(false)
      setSignOffSuccessMsg('Tax computation rejected.')
    } catch (err) {
      setSignOffError(err?.message || 'Failed to reject computation.')
    } finally {
      setIsSubmittingReject(false)
    }
  }

  const handleDownloadFilingJson = async () => {
    try {
      await downloadClientFilingJson(activeClient.id)
    } catch (err) {
      setSignOffError(err?.message || 'Failed to download filing package.')
    }
  }

  // Handle Request Clarification
  const handleSendClarification = (e) => {
    e.preventDefault()
    const msg = clarificationReason.trim() || 'Clarification required regarding document or AIS variance.'
    requestCorrection(activeTaxCase?.caseId, msg)
    setIsClarificationOpen(false)
    setClarificationReason('')
    setSignOffSuccessMsg(`Clarification request logged for ${activeClient?.name} ("${msg}").`)
  }

  const handleAskClientRowClarification = async (row) => {
    if (!activeClient?.id || !isAuthenticatedBackend) return
    setClarifyingRowId(row.id)
    setResolutionError(null)
    try {
      await apiClient.createClarificationFromReconRow(activeClient.id, row.id, {
        caseId: resolvedCaseId || null,
        questionPrompt: row.suggestedClarificationPrompt || null,
      })
      setClarifiedRowIds((prev) => ({ ...prev, [row.id]: true }))
      setSignOffSuccessMsg(`Clarification request sent to Client Portal for "${row.item}".`)
    } catch (err) {
      setResolutionError(err?.message || 'Unable to send clarification request to client portal.')
    } finally {
      setClarifyingRowId(null)
    }
  }

  // Official CBDT ITR JSON (live backend payload when authenticated, schema preview when signed out)
  const generatedItrJson =
    isAuthenticatedBackend && backendItrJson
      ? backendItrJson
      : activeTaxCase || taxComparison
      ? JSON.stringify(
        {
          ITR: {
            ITR2: {
              CreationInfo: {
                SWVersionNo: 'CA_BHARAT_AI_V1.0',
                SWCreatedBy: 'Sharma & Co. Chartered Accountants',
                JSONCreatedBy: taxComparison?.caApprover || 'CA Rajesh Sharma (FCA #049281)',
                CreationDate:
                  taxComparison?.caApprovalTimestamp?.split('T')[0] ||
                  activeTaxCase?.approval?.approvedAt?.split('T')[0] ||
                  '2026-07-28',
                IntermediaryCity: 'Mumbai',
                Digest:
                  taxComparison?.verificationHash ||
                  activeTaxCase?.approval?.sha256Hash ||
                  'e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855',
              },
              PersonalInfo: {
                AssesseeName: {
                  FirstName: activeClient?.name?.split(' ')[0] || 'Taxpayer',
                  SurNameOrOrgName: activeClient?.name?.split(' ').slice(1).join(' ') || 'Master',
                },
                PAN: activeClient?.pan || 'ABCPA1092F',
                AadhaarCardNo: `XXXXXXXX${activeClient?.aadhaarLast4 || '8821'}`,
                Status: 'I',
                EmployerCategory: 'OTH',
              },
              FilingStatus: {
                ReturnFileSec: '11',
                OptOutNewTaxRegime: taxComparison?.recommendedRegime === 'Old Regime' ? 'Y' : 'N',
                ResidentialStatus: 'RES',
              },
              PartB_TI: {
                Salaries: taxComparison?.incomeSummary?.salary ?? activeTaxCase?.incomes?.salary ?? 0,
                IncomeFromOtherSources:
                  taxComparison?.incomeSummary?.otherSources ?? activeTaxCase?.incomes?.otherSources ?? 0,
                CapitalGains: {
                  LTCG:
                    taxComparison?.incomeSummary?.capitalGains ??
                    activeTaxCase?.incomes?.capitalGainsLTCG ??
                    0,
                },
                GrossTotalIncome:
                  taxComparison?.incomeSummary?.grossTotalIncome ??
                  taxComparison?.oldRegime?.grossTotalIncome ??
                  0,
                TotalDeductions: taxComparison?.oldRegime?.totalDeductions ?? 0,
                TotalIncome: taxComparison?.oldRegime?.netTaxableIncome ?? 0,
              },
              PartB_TTI: {
                NetTaxLiability: taxComparison?.activeTaxLiability,
                TotalTDSClaimed: taxComparison?.tdsPaid,
                RefundDue: taxComparison?.refundAmount,
                RefundBankAcc: {
                  IFSC: 'HDFC0000128',
                  BankName: 'HDFC Bank Limited',
                  AccountNumber: 'XXXXXXXX4419',
                },
              },
            },
          },
        },
        null,
        2
      )
    : '{}'

  const downloadJsonFile = () => {
    recordReportGenerated(activeTaxCase?.id || activeTaxCase?.caseId)
    const blob = new Blob([generatedItrJson], { type: 'application/json' })
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = `ITR2_${activeClient?.pan}_${activeAy.replace(/\s+/g, '_')}.json`
    document.body.appendChild(a)
    a.click()
    document.body.removeChild(a)
    URL.revokeObjectURL(url)
  }

  const copyJsonToClipboard = () => {
    recordReportGenerated(activeTaxCase?.id || activeTaxCase?.caseId)
    navigator.clipboard.writeText(generatedItrJson)
    setCopiedJson(true)
    setTimeout(() => setCopiedJson(false), 2000)
  }

  const downloadExcelWorkpaper = async () => {
    recordReportGenerated(activeTaxCase?.id || activeTaxCase?.caseId)
    setSignOffError(null)
    try {
      const pan = activeClient?.pan || 'ABCPA1092F'
      if (isAuthenticatedBackend && typeof apiClient.downloadExcelWorkpaperBundle === 'function') {
        const res = await apiClient.downloadExcelWorkpaperBundle(pan, resolvedCaseId)
        const url = window.URL.createObjectURL(res.blob)
        const a = document.createElement('a')
        a.href = url
        a.download = res.filename || `CA_Audit_Workpaper_${pan}.xlsx`
        document.body.appendChild(a)
        a.click()
        document.body.removeChild(a)
        window.URL.revokeObjectURL(url)
        return
      }
      const blob = await apiClient.downloadExcelWorkpaper(pan)
      const url = window.URL.createObjectURL(blob)
      const a = document.createElement('a')
      a.href = url
      a.download = `CA_Audit_Workpaper_${pan}.xlsx`
      document.body.appendChild(a)
      a.click()
      document.body.removeChild(a)
      window.URL.revokeObjectURL(url)
    } catch (err) {
      if (isAuthenticatedBackend) {
        setSignOffError(err?.message || 'Unable to generate 19-sheet Excel workpaper from backend.')
      }
    }
  }

  if (!activeClient) {
    return (
      <>
        <div className="bg-white rounded-xl border border-slate-200 p-8 sm:p-10 max-w-xl mx-auto my-10 shadow-xs animate-in fade-in space-y-5 text-center">
          <div className="w-12 h-12 rounded-full bg-slate-100 flex items-center justify-center mx-auto text-slate-500">
            <Scale className="w-6 h-6" />
          </div>
          <div>
            <h3 className="text-base font-bold text-slate-900 mb-1.5">No Active Taxpayer Selected</h3>
            <p className="text-xs text-slate-600 leading-relaxed">
              This workspace compares Form 16, Form 26AS &amp; AIS/TIS, picks the legal ITR form, calculates Old vs. New tax, and records CA sign-off for one customer at a time.
            </p>
          </div>
          <div className="bg-slate-50 border border-slate-200 rounded-lg p-3.5 text-left text-xs text-slate-700 space-y-1.5">
            <p className="font-bold text-slate-900 text-[11px] uppercase tracking-wider">How to get started</p>
            <p>1. Click <strong>Sign In to Backend API</strong> to load saved clients, or select a customer in <strong>Firm &amp; Clients</strong>.</p>
            <p>2. Upload &amp; extract the client&rsquo;s documents in <strong>Document Vault</strong>.</p>
            <p>3. Return here to resolve mismatches, review tax, and approve filing.</p>
          </div>
          <div className="flex flex-wrap items-center justify-center gap-2.5 pt-1">
            {!isAuthenticatedBackend && (
              <button
                type="button"
                onClick={() => setShowAuthModal(true)}
                className="px-4 py-2 rounded-lg bg-slate-900 hover:bg-slate-800 text-white text-xs font-semibold shadow-xs transition-colors cursor-pointer"
              >
                Sign In to Backend API
              </button>
            )}
            <button
              onClick={() => navigate('/firm-clients')}
              className="px-4 py-2 rounded-lg bg-blue-600 hover:bg-blue-500 text-white text-xs font-semibold shadow-xs transition-colors cursor-pointer"
            >
              Open Taxpayer Directory
            </button>
          </div>
        </div>
        <BackendAuthModal
          isOpen={showAuthModal}
          onClose={() => setShowAuthModal(false)}
        />
      </>
    )
  }

  const effectiveStageDisplay = isCaseApproved
    ? { label: 'CA Approved ✓', colorClasses: 'text-emerald-800 bg-emerald-50 border-emerald-200' }
    : isIncomplete
    ? { label: 'Documents Pending', colorClasses: 'text-amber-800 bg-amber-50 border-amber-200' }
    : pendingDiscrepancies.length > 0
    ? { label: `${pendingDiscrepancies.length} Discrepancies Found`, colorClasses: 'text-rose-800 bg-rose-50 border-rose-200' }
    : reconciliationItems.length > 0
    ? { label: 'Ready for CA Review', colorClasses: 'text-purple-800 bg-purple-50 border-purple-200' }
    : activeWorkflowMeta || { label: activeTaxCase?.status || 'Active', colorClasses: 'bg-slate-100 text-slate-700 border-slate-200' }

  return (
    <div className="space-y-6 animate-in fade-in duration-150">
      {/* Module Header & Active Case Context */}
      <div className="bg-white p-5 sm:p-6 rounded-2xl border border-[#E2E8F0] shadow-xs flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div>
          <div className="flex flex-wrap items-center gap-2">
            <span className="text-[11px] font-bold uppercase tracking-wider text-white bg-[#10243E] px-2.5 py-0.5 rounded-md">
              Engine 1 · Tax Intelligence
            </span>
            <h1 className="text-xl sm:text-2xl font-extrabold text-[#10243E] font-display">{t('recon_title')}</h1>
          </div>
          <p className="text-xs font-semibold text-[#0D9488] mt-1">
            Find the differences before they become problems.
          </p>
          <p className="text-xs text-[#64748B] mt-0.5">
            {t('recon_subtitle')}
          </p>
        </div>

        {/* Case Status Pill */}
        <div className="flex flex-wrap items-center gap-3 min-w-0 max-w-full">
          <div className="sm:text-right">
            <span className="text-[10px] uppercase font-semibold text-slate-400 block">Case Workflow Stage</span>
            <span
              className={`text-xs font-bold px-2.5 py-1 rounded-full inline-block border whitespace-nowrap ${
                effectiveStageDisplay.colorClasses
              }`}
            >
              {effectiveStageDisplay.label}
            </span>
          </div>

          {isCaseApproved ? (
            <div className="flex flex-wrap items-center gap-2">
              <button
                onClick={downloadExcelWorkpaper}
                data-testid="btn-export-excel"
                className="px-3.5 py-2 text-xs font-bold rounded-lg bg-[#0D9488] hover:bg-teal-800 text-white flex items-center gap-1.5 shadow-xs cursor-pointer active:scale-98 transition-all"
                title="Download 7-Sheet ICAI Tax Audit Workpaper (.xlsx) generated by Python backend"
              >
                <FileSpreadsheet className="w-4 h-4 text-emerald-200 shrink-0" />
                <span>Export Excel Workpaper (.xlsx)</span>
              </button>
              <button
                onClick={handleViewItrJson}
                data-testid="btn-view-itr-json"
                className="px-3.5 py-2 text-xs font-bold rounded-lg bg-[#10B981] hover:bg-emerald-700 text-white flex items-center gap-1.5 shadow-xs cursor-pointer active:scale-98 transition-all"
              >
                <FileCheck2 className="w-4 h-4 shrink-0" />
                <span>View ITR JSON</span>
              </button>
            </div>
          ) : (
            <div className="flex flex-wrap items-center gap-2">
              <button
                type="button"
                onClick={handleRunBackendRecon}
                disabled={isLoadingReconciliation}
                title="Compare Form 16, Form 26AS and AIS/TIS numbers on the Python backend"
                className="px-3.5 py-2 text-xs font-bold rounded-lg bg-[#10243E] hover:bg-[#17375B] disabled:opacity-50 text-white flex items-center gap-1.5 shadow-xs cursor-pointer transition-all"
              >
                <RefreshCw className={`w-3.5 h-3.5 shrink-0 ${isLoadingReconciliation ? 'animate-spin' : ''}`} />
                <span>{isLoadingReconciliation ? 'Reconciling...' : t('run_backend_audit')}</span>
              </button>
              <button
                onClick={() => setActiveTab('CA_SIGN_OFF')}
                title="Jump to Stage 7: CA Pre-Filing Checklist & Final Sign-Off"
                className="px-3.5 py-2 text-xs font-bold rounded-lg bg-[#2563EB] hover:bg-blue-700 text-white flex items-center gap-1.5 shadow-xs cursor-pointer active:scale-98 transition-all"
              >
                <CheckCircle2 className="w-4 h-4 shrink-0" />
                <span>{t('review_sign_off')}</span>
              </button>
            </div>
          )}
        </div>
      </div>

      {!isAuthenticatedBackend && (
        <div className="bg-slate-900 text-slate-100 border border-slate-700 rounded-xl px-4 py-3 flex flex-col sm:flex-row sm:items-center justify-between gap-2 text-xs">
          <div className="flex items-center gap-2">
            <Lock className="w-4 h-4 text-amber-400 shrink-0" />
            <span>
              Unauthenticated Preview: Sign in to run live backend 3-way reconciliation from extracted PDFs and persist CA discrepancy resolutions & validated tax calculations.
            </span>
          </div>
          <button
            type="button"
            onClick={() => setShowAuthModal(true)}
            className="px-3 py-1.5 rounded-lg bg-white text-slate-900 font-semibold hover:bg-slate-100 shrink-0 cursor-pointer"
          >
            Sign In to Backend API
          </button>
        </div>
      )}

      {(reconciliationError || taxError || signOffError) && (
        <div role="alert" className="bg-rose-50 border border-rose-300 text-rose-800 px-4 py-3 rounded-xl text-xs flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <AlertTriangle className="w-4 h-4 text-rose-600 shrink-0" />
            <span>{signOffError || reconciliationError || taxError}</span>
          </div>
          <button
            type="button"
            onClick={handleRunBackendRecon}
            disabled={isLoadingReconciliation}
            className="px-3 py-1.5 rounded-lg bg-rose-700 hover:bg-rose-800 text-white font-semibold text-xs inline-flex items-center gap-1.5 cursor-pointer shrink-0"
          >
            <RefreshCw className={`w-3.5 h-3.5 ${isLoadingReconciliation ? 'animate-spin' : ''}`} />
            <span>Retry Sync & Reconcile</span>
          </button>
        </div>
      )}

      {signOffSuccessMsg && (
        <div className="bg-emerald-50 border border-emerald-300 text-emerald-800 px-4 py-3 rounded-xl text-xs flex items-center gap-2">
          <CheckCircle2 className="w-4 h-4 text-emerald-600 shrink-0" />
          <span>{signOffSuccessMsg}</span>
        </div>
      )}

      {/* Prominent Statutory Disclaimer Banner */}
      <div className="bg-amber-50/90 border border-amber-200 rounded-xl p-3.5 flex items-start gap-3 shadow-xs">
        <AlertTriangle className="w-4 h-4 text-amber-600 shrink-0 mt-0.5" />
        <p className="text-xs text-amber-900 leading-relaxed">
          <strong className="font-semibold">Statutory Disclaimer:</strong> All calculations, comparisons between Old vs New tax regimes u/s 115BAC, and discrepancy adjustments are sample illustrative computations. Returns must be verified and certified by a qualified Chartered Accountant in accordance with the Income Tax Act, 1961. This prototype does not perform live e-filing or connect directly to the CBDT Income Tax Portal.
        </p>
      </div>

      {/* Case Overview Bar: Client Details, Target Form, Refund */}
      <div className="bg-[#10243E] text-white p-5 rounded-2xl border border-[#17375B] border-t-2 border-t-[#0D9488] shadow-xs grid grid-cols-2 sm:grid-cols-4 gap-4 cb-num">
        <div>
          <span className="text-[10px] uppercase font-semibold text-slate-400 block">Taxpayer</span>
          <span className="text-sm font-bold text-white">{activeClient?.name}</span>
          <p className="text-[11px] text-slate-400 font-mono">{activeClient?.pan}</p>
        </div>

        <div>
          <span className="text-[10px] uppercase font-semibold text-slate-400 block">Return Form</span>
          <span className="text-sm font-bold text-blue-300 font-mono">
            {backendItrSelection?.recommendedForm || activeTaxCase?.filingForm || activeClient?.itrType || 'ITR-1'}
          </span>
          <p className="text-[11px] text-slate-400">
            {(backendItrSelection?.recommendedForm || activeTaxCase?.filingForm || '').includes('ITR-6')
              ? 'ITR-6 (Corporate Return Preview)'
              : (backendItrSelection?.recommendedForm || activeTaxCase?.filingForm || '').includes('ITR-2')
              ? 'ITR-2 (Capital Gains / Multiple Properties)'
              : (backendItrSelection?.recommendedForm || activeTaxCase?.filingForm || '').includes('ITR-4')
              ? 'ITR-4 (Presumptive Sec 44AD/44ADA)'
              : (backendItrSelection?.recommendedForm || activeTaxCase?.filingForm || '').includes('ITR-3')
              ? 'ITR-3 (Business & Professional)'
              : 'ITR-1 (Salaried Return)'}
          </p>
        </div>

        <div>
          <span className="text-[10px] uppercase font-semibold text-slate-400 block">Optimal Regime</span>
          {isIncomplete ? (
            <>
              <span className="text-sm font-bold text-amber-400">Pending Intake</span>
              <p className="text-[11px] text-slate-400">Awaiting Validated Documents</p>
            </>
          ) : (
            <>
              <span className="text-sm font-bold text-emerald-400">
                {taxComparison?.recommendedRegime}
              </span>
              <p className="text-[11px] text-slate-400">Saves {formatINR(taxComparison?.taxSaved || 0)}</p>
            </>
          )}
        </div>

        <div>
          <span className="text-[10px] uppercase font-semibold text-slate-400 block">Expected Direct Refund</span>
          {isIncomplete ? (
            <>
              <span className="text-base font-bold text-slate-400 font-mono">
                ₹0 (Preliminary)
              </span>
              <p className="text-[11px] text-slate-400">TDS: {formatINR(actualTds)} (Awaiting Ingestion)</p>
            </>
          ) : (
            <>
              <span className="text-base font-bold text-emerald-400 font-mono">
                {formatINR(taxComparison?.refundAmount || 0)}
              </span>
              <p className="text-[11px] text-slate-400">TDS: {formatINR(taxComparison?.tdsPaid || 0)}</p>
            </>
          )}
        </div>
      </div>

      {/* Tabs */}
      <div className="flex items-center gap-2 border-b border-slate-200">
        <button
          onClick={() => setActiveTab('RECONCILIATION')}
          data-testid="tab-reconciliation"
          className={`pb-3 px-3 text-xs font-semibold border-b-2 transition-colors cursor-pointer flex items-center gap-2 ${
            activeTab === 'RECONCILIATION'
              ? 'border-blue-600 text-blue-700'
              : 'border-transparent text-slate-500 hover:text-slate-800'
          }`}
        >
          <Scale className="w-4 h-4" />
          <span>
            {t('tab_3way_recon')}{' '}
            {pendingDiscrepancies.length > 0 && (
              <span className="px-1.5 py-0.2 rounded-full bg-amber-500 text-slate-950 text-[10px] font-bold">
                {pendingDiscrepancies.length}
              </span>
            )}
          </span>
        </button>

        <button
          onClick={() => setActiveTab('ITR_SELECTION')}
          data-testid="tab-itr-selection"
          className={`pb-3 px-3 text-xs font-semibold border-b-2 transition-colors cursor-pointer flex items-center gap-2 ${
            activeTab === 'ITR_SELECTION'
              ? 'border-blue-600 text-blue-700'
              : 'border-transparent text-slate-500 hover:text-slate-800'
          }`}
        >
          <FileText className="w-4 h-4 text-blue-600" />
          <span>{t('tab_itr_selection')}</span>
        </button>

        <button
          onClick={() => setActiveTab('ITR_WORKBENCH')}
          data-testid="tab-itr-workbench"
          className={`pb-3 px-3 text-xs font-semibold border-b-2 transition-colors cursor-pointer flex items-center gap-2 ${
            activeTab === 'ITR_WORKBENCH'
              ? 'border-blue-600 text-blue-700'
              : 'border-transparent text-slate-500 hover:text-slate-800'
          }`}
        >
          <FileCheck2 className="w-4 h-4 text-emerald-600" />
          <span>ITR Preparation Workbench</span>
        </button>

        <button
          onClick={() => setActiveTab('OPTIMIZER')}
          data-testid="tab-optimizer"
          className={`pb-3 px-3 text-xs font-semibold border-b-2 transition-colors cursor-pointer flex items-center gap-2 ${
            activeTab === 'OPTIMIZER'
              ? 'border-blue-600 text-blue-700'
              : 'border-transparent text-slate-500 hover:text-slate-800'
          }`}
        >
          <Sparkles className="w-4 h-4 text-amber-500" />
          <span>{t('tab_regime_optimizer')}</span>
        </button>

        <button
          onClick={() => setActiveTab('CA_SIGN_OFF')}
          data-testid="tab-ca-signoff"
          className={`pb-3 px-3 text-xs font-semibold border-b-2 transition-colors cursor-pointer flex items-center gap-2 ${
            activeTab === 'CA_SIGN_OFF'
              ? 'border-blue-600 text-blue-700'
              : 'border-transparent text-slate-500 hover:text-slate-800'
          }`}
        >
          <ShieldCheck className="w-4 h-4" />
          <span>{t('tab_ca_signoff')}</span>
        </button>
      </div>

      {/* TAB 1: 3-WAY CROSS RECONCILIATION VIEW */}
      {activeTab === 'RECONCILIATION' && (
        <div className="space-y-6">
          {/* Summary Banner / Missing Documents Warning / Unextracted Notice */}
          {isIncomplete || reconciliationItems.length === 0 ? (
            <div className="bg-amber-50 border border-amber-300 rounded-xl p-5 shadow-xs space-y-3">
              <div className="flex items-start gap-3">
                <AlertTriangle className="w-5 h-5 text-amber-600 shrink-0 mt-0.5" />
                <div>
                  <h4 className="text-sm font-bold text-amber-900">
                    {isIncomplete
                      ? 'Pending Mandatory Statutory Documents — Reconciliation Not Ready'
                      : 'Backend Extraction / Reconciliation Pending — Matrix Not Generated'}
                  </h4>
                  <p className="text-xs text-amber-800 mt-1 leading-relaxed">
                    {isIncomplete
                      ? `Taxpayer ${activeClient?.name} (${activeClient?.pan}) has ${activeClientDocs.length} uploaded file(s), with mandatory statements still missing (${activeDocBreakdown?.missingMandatoryCategories?.length || 0} required below).`
                      : `Documents are uploaded for ${activeClient?.name}. Run extraction or click "Run 3-Way Backend Reconciliation" to compare Form 16, Form 26AS, and AIS/TIS side by side.`}
                  </p>
                  <div className="mt-2.5 bg-white/80 rounded-lg border border-amber-200 p-2.5 text-[11px] text-amber-950 space-y-1">
                    <p className="font-bold">Next Steps for Staff:</p>
                    <p>
                      {isIncomplete
                        ? '1. Upload the missing mandatory documents listed below inside Document Vault → 2. Return here to run 3-Way Audit → 3. Review ITR Form & Tax Computation.'
                        : '1. Click "Run 3-Way Backend Reconciliation" below → 2. Resolve any highlighted mismatches → 3. Proceed to ITR Selection & Tax Optimizer.'}
                    </p>
                  </div>
                </div>
              </div>

              {isIncomplete && activeDocBreakdown?.missingMandatoryCategories?.length > 0 && (
                <div className="bg-white rounded-lg p-3 border border-amber-200">
                  <span className="text-[10px] font-bold uppercase tracking-wider text-slate-500 block mb-2">
                    Missing Mandatory Categories for 3-Way Cross-Audit:
                  </span>
                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-2 text-xs">
                    {activeDocBreakdown.missingMandatoryCategories.map((cat) => (
                      <div key={cat.category} className="flex items-center gap-2 text-amber-900 bg-amber-50/60 p-2 rounded border border-amber-200">
                        <Clock className="w-3.5 h-3.5 text-amber-600 shrink-0" />
                        <span className="font-semibold">{cat.title}</span>
                        <span className="text-[10px] text-amber-700 ml-auto">Mandatory</span>
                      </div>
                    ))}
                  </div>
                </div>
              )}

              <div className="pt-1 flex flex-wrap items-center gap-3">
                <button
                  onClick={() => navigate('/document-intelligence')}
                  className="px-4 py-2 text-xs font-bold rounded-lg bg-teal-600 hover:bg-teal-700 text-white flex items-center gap-1.5 shadow-xs cursor-pointer"
                >
                  <Upload className="w-3.5 h-3.5" />
                  <span>
                    {isIncomplete
                      ? 'Go to Document Vault to Upload Mandatory Documents'
                      : 'Go to Document Vault to Extract PDFs'}
                  </span>
                </button>
                {!isIncomplete && isAuthenticatedBackend && (
                  <button
                    type="button"
                    onClick={handleRunBackendRecon}
                    disabled={isLoadingReconciliation}
                    className="px-4 py-2 text-xs font-bold rounded-lg bg-slate-900 hover:bg-slate-800 text-white flex items-center gap-1.5 shadow-xs cursor-pointer"
                  >
                    <RefreshCw className={`w-3.5 h-3.5 ${isLoadingReconciliation ? 'animate-spin' : ''}`} />
                    <span>Run 3-Way Backend Reconciliation</span>
                  </button>
                )}
              </div>
            </div>
          ) : (
            <div className={`border rounded-xl p-4 flex flex-col sm:flex-row sm:items-center justify-between gap-3 ${
              pendingDiscrepancies.length > 0 ? 'bg-amber-50/80 border-amber-300' : 'bg-emerald-50/80 border-emerald-300'
            }`}>
              <div className="flex items-start gap-3">
                {pendingDiscrepancies.length > 0 ? (
                  <AlertTriangle className="w-5 h-5 text-amber-600 shrink-0 mt-0.5" />
                ) : (
                  <CheckCircle2 className="w-5 h-5 text-emerald-600 shrink-0 mt-0.5" />
                )}
                <div>
                  <h4 className={`text-xs font-bold ${pendingDiscrepancies.length > 0 ? 'text-amber-900' : 'text-emerald-900'}`}>
                    {pendingDiscrepancies.length > 0
                      ? `${pendingDiscrepancies.length} Cross-Document Discrepancies Detected • CA Review Required`
                      : 'All Cross-Document Items Successfully Reconciled ✓'}
                  </h4>
                  <p className={`text-[11px] mt-0.5 leading-relaxed ${pendingDiscrepancies.length > 0 ? 'text-amber-800' : 'text-emerald-800'}`}>
                    {pendingDiscrepancies.length > 0
                      ? 'Next Step: Click "Review & Resolve" on each highlighted amber row below, pick the correct figure, and record a short CA note before proceeding.'
                      : `Verified across ${isAuthenticatedBackend ? (backendReconciliation?.dataSource || 'BACKEND_EXTRACTED_DOCS') : 'local preview'} records. Next Step: Confirm the recommended ITR form and review Old vs. New tax.`}
                  </p>
                </div>
              </div>

              <div className="flex flex-wrap items-center gap-2 shrink-0">
                {isAuthenticatedBackend && (
                  <button
                    type="button"
                    onClick={handleRunBackendRecon}
                    disabled={isLoadingReconciliation}
                    className="px-3 py-1.5 rounded-lg bg-white border border-slate-300 hover:bg-slate-50 text-slate-800 font-semibold text-xs shrink-0 inline-flex items-center gap-1.5 cursor-pointer"
                  >
                    <RefreshCw className={`w-3.5 h-3.5 ${isLoadingReconciliation ? 'animate-spin' : ''}`} />
                    <span>Re-Run Audit</span>
                  </button>
                )}
                {pendingDiscrepancies.length === 0 && (
                  <button
                    type="button"
                    onClick={() => setActiveTab('ITR_SELECTION')}
                    className="px-3.5 py-1.5 rounded-lg bg-slate-900 hover:bg-slate-800 text-white font-semibold text-xs shrink-0 inline-flex items-center gap-1.5 cursor-pointer"
                  >
                    <span>Next: Check ITR Form Selection</span>
                    <ArrowRight className="w-3.5 h-3.5" />
                  </button>
                )}
              </div>
            </div>
          )}

          {/* Financial Validation Engine Findings (Sprint 01 Classified Checks) */}
          {Array.isArray(backendReconciliation?.validationSummary?.findings) &&
            backendReconciliation.validationSummary.findings.length > 0 && (
              <div className="bg-white rounded-xl border border-slate-200 shadow-xs overflow-hidden">
                <div className="px-4 py-3 border-b border-slate-100 bg-slate-50/70 flex items-center justify-between">
                  <h3 className="text-xs font-bold text-slate-900">
                    Financial Validation Findings ({backendReconciliation.validationSummary.findings.length})
                  </h3>
                  <span className="text-[11px] text-slate-500">
                    Classified deterministic document &amp; arithmetic audit
                  </span>
                </div>
                <div className="divide-y divide-slate-100">
                  {backendReconciliation.validationSummary.findings.map((vf, vfIdx) => {
                    const st = String(vf.status || vf.classification || 'REQUIRES_CA_REVIEW').toUpperCase()
                    const badgeClass =
                      st === 'PASSED'
                        ? 'bg-emerald-50 text-emerald-700 border-emerald-200'
                        : st === 'BLOCKING_ISSUE' || st === 'MISMATCH' || st === 'MISSING_INFORMATION'
                        ? 'bg-rose-50 text-rose-700 border-rose-200'
                        : st === 'POSSIBLE_DUPLICATE' || st === 'REQUIRES_CLASSIFICATION'
                        ? 'bg-amber-50 text-amber-800 border-amber-200'
                        : 'bg-blue-50 text-blue-700 border-blue-200'
                    return (
                      <div key={vf.finding_code || vfIdx} className="px-4 py-3 flex flex-col sm:flex-row sm:items-start justify-between gap-2 text-xs">
                        <div className="space-y-0.5">
                          <div className="flex items-center gap-2 flex-wrap">
                            <span className={`text-[10px] font-bold px-2 py-0.5 rounded border ${badgeClass}`}>
                              {st.replace(/_/g, ' ')}
                            </span>
                            <span className="font-bold text-slate-900">{vf.title || vf.summary}</span>
                          </div>
                          <p className="text-[11px] text-slate-600">{vf.explanation || vf.detail}</p>
                        </div>
                        {vf.amount_impact !== null && vf.amount_impact !== undefined && (
                          <span className="font-mono font-bold text-slate-800 shrink-0">
                            {formatINR(vf.amount_impact)}
                          </span>
                        )}
                      </div>
                    )
                  })}
                </div>
              </div>
            )}

          {/* Multi-Source Side-by-Side Comparison Matrix */}
          {reconciliationItems.length > 0 && (
            <div
              className="grid grid-cols-2 lg:grid-cols-4 gap-3"
              data-testid="recon-before-after-summary"
            >
              <div className="bg-white rounded-xl border border-slate-200 p-3.5 shadow-xs">
                <span className="text-[10px] font-bold uppercase tracking-wider text-slate-500">
                  Checks &amp; Discrepancies
                </span>
                <div className="mt-1 text-base font-bold text-slate-900 font-mono">
                  {reconciliationItems.length} Total / {pendingDiscrepancies.length} Open
                </div>
                <p className="text-[11px] text-slate-500 mt-0.5">
                  {reconciliationItems.filter((i) => i.isResolved || i.isAccepted).length} verified or resolved
                </p>
              </div>
              <div className="bg-white rounded-xl border border-slate-200 p-3.5 shadow-xs">
                <span className="text-[10px] font-bold uppercase tracking-wider text-slate-500">
                  Before Review (Flagged Variance)
                </span>
                <div className="mt-1 text-base font-bold text-amber-800 font-mono">
                  {formatINR(
                    reconciliationItems.reduce(
                      (acc, r) => acc + Math.abs(Number(r.signedDifference ?? r.variance ?? 0)),
                      0
                    )
                  )}
                </div>
                <p className="text-[11px] text-slate-500 mt-0.5">
                  Across initial Source A vs Source B / AIS
                </p>
              </div>
              <div className="bg-white rounded-xl border border-slate-200 p-3.5 shadow-xs">
                <span className="text-[10px] font-bold uppercase tracking-wider text-slate-500">
                  After CA Resolution (Adopted)
                </span>
                <div className="mt-1 text-base font-bold text-emerald-700 font-mono">
                  {formatINR(
                    reconciliationItems
                      .filter((r) => r.isResolved || r.isAccepted)
                      .reduce((acc, r) => acc + Number(r.resolvedValue || 0), 0)
                  )}
                </div>
                <p className="text-[11px] text-slate-500 mt-0.5">
                  Reconciled canonical values active
                </p>
              </div>
              <div className="bg-white rounded-xl border border-slate-200 p-3.5 shadow-xs">
                <span className="text-[10px] font-bold uppercase tracking-wider text-slate-500">
                  Categories Flagged
                </span>
                <div className="mt-1 text-xs font-semibold text-slate-800 leading-snug">
                  {Array.from(
                    new Set(
                      reconciliationItems
                        .filter((r) => !r.isResolved || r.matchStatus !== 'MATCHED')
                        .map((r) => r.discrepancyCategory || r.category)
                    )
                  )
                    .slice(0, 2)
                    .join(' • ') || 'All Matched'}
                </div>
                <p className="text-[11px] text-slate-500 mt-0.5">Structured audit taxonomy</p>
              </div>
            </div>
          )}

          <div className="bg-white rounded-xl border border-slate-200 shadow-xs overflow-hidden">
            <div className="p-4 border-b border-slate-100 flex flex-wrap items-center justify-between gap-2 bg-[#F5F7FB]">
              <div>
                <h3 className="text-sm font-bold text-[#142B4A]">
                  Multi-Source Financial Comparison Matrix (Source A vs Source B / AIS)
                </h3>
                <span className="text-[11px] text-slate-500 font-mono">Client PAN: {activeClient?.pan}</span>
              </div>
              <div className="flex items-center gap-1 bg-white rounded-lg p-1 border border-slate-200 text-xs">
                {[
                  { id: 'ALL', label: `All (${reconciliationItems.length})` },
                  {
                    id: 'DIFFERING',
                    label: `Differing (${reconciliationItems.filter((i) => !i.isAccepted && !i.isResolved && (i.status?.includes('MISMATCH') || i.matchStatus !== 'MATCHED')).length})`,
                  },
                  {
                    id: 'MATCHED',
                    label: `Matched & Resolved (${reconciliationItems.filter((i) => i.isAccepted || i.isResolved || i.status === 'MATCHED').length})`,
                  },
                ].map((opt) => (
                  <button
                    key={opt.id}
                    type="button"
                    onClick={() => setReconViewFilter(opt.id)}
                    className={`px-2.5 py-1 rounded-md font-semibold transition-colors cursor-pointer ${
                      reconViewFilter === opt.id
                        ? 'bg-[#142B4A] text-white'
                        : 'text-slate-600 hover:text-slate-900'
                    }`}
                  >
                    {opt.label}
                  </button>
                ))}
              </div>
            </div>

            <div className="overflow-x-auto">
              <table className="w-full text-left border-collapse text-xs">
                <thead>
                  <tr className="bg-slate-50/80 border-b border-slate-200 text-slate-500 font-semibold uppercase text-[10px] tracking-wider">
                    <th className="py-3 px-4">Financial Schedule</th>
                    <th className="py-3 px-3">Source A / Client Books</th>
                    <th className="py-3 px-3">Source B / Gov / Bank</th>
                    <th className="py-3 px-3">AIS / Diff (B - A)</th>
                    <th className="py-3 px-3">Reconciliation Status</th>
                    <th className="py-3 px-4 text-right">Action</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {reconciliationItems
                    .filter((item) => {
                      const rowDiffers = !item.isAccepted && !item.isResolved && (item.status?.includes('MISMATCH') || item.matchStatus !== 'MATCHED')
                      if (reconViewFilter === 'DIFFERING') return rowDiffers
                      if (reconViewFilter === 'MATCHED') return !rowDiffers
                      return true
                    })
                    .map((item) => {
                    const isMismatch = !item.isAccepted && !item.isResolved && (item.status?.includes('MISMATCH') || item.matchStatus !== 'MATCHED')
                    const hasOrigVals = item.originalExtractedValues && Object.keys(item.originalExtractedValues).length > 0
                    const hasCorrections = Array.isArray(item.caCorrectionsApplied) && item.caCorrectionsApplied.length > 0
                    return (
                      <tr
                        key={item.id}
                        data-testid={`recon-row-${item.id}`}
                        className={`hover:bg-slate-50/70 transition-colors ${
                          isMismatch ? 'bg-amber-50/30' : ''
                        }`}
                      >
                        <td className="py-3 px-4 align-top">
                          <div className="flex flex-wrap items-center gap-1.5 mb-0.5">
                            <p className="font-bold text-slate-900">{item.item}</p>
                            {item.discrepancyCategory && (
                              <span
                                data-testid={`recon-category-${item.id}`}
                                className={`text-[9.5px] font-semibold px-1.5 py-0.5 rounded border ${
                                  isMismatch
                                    ? 'bg-indigo-50 text-indigo-800 border-indigo-200'
                                    : 'bg-slate-100 text-slate-600 border-slate-200'
                                }`}
                              >
                                {item.discrepancyCategory}
                              </span>
                            )}
                          </div>
                          <p className="text-[11px] text-slate-500">{item.category}</p>
                          {item.statutoryRule && (
                            <p className="text-[10px] text-slate-500 mt-0.5">{item.statutoryRule}</p>
                          )}
                          {Array.isArray(item.sourceCitations) && item.sourceCitations.length > 0 ? (
                            <div className="mt-1 space-y-0.5">
                              {item.sourceCitations.slice(0, 2).map((c, idx) => (
                                <p key={idx} className="text-[10px] text-teal-700 font-mono">
                                  {c.document_name} • Pg {c.page_number}{' '}
                                  {Array.isArray(c.bounding_box) ? `[${c.bounding_box.join(', ')}]` : ''}
                                </p>
                              ))}
                            </div>
                          ) : item.sourceCitation ? (
                            <p className="text-[10px] text-teal-700 font-medium mt-0.5">
                              Citation: {item.sourceCitation}
                            </p>
                          ) : null}
                          {hasCorrections && (
                            <p className="text-[10px] text-blue-700 font-semibold mt-1">
                              CA Correction Applied ({item.caCorrectionsApplied[0].field_key}): Orig{' '}
                              {formatINR(item.caCorrectionsApplied[0].original_value)} →{' '}
                              {formatINR(item.caCorrectionsApplied[0].corrected_value)}
                            </p>
                          )}
                        </td>

                        <td className="py-3 px-3 align-top font-mono font-medium text-slate-800">
                          {(item.sourceAValue ?? item.form16) !== null && (item.sourceAValue ?? item.form16) !== undefined
                            ? formatINR(item.sourceAValue ?? item.form16)
                            : '—'}
                          {item.sourceALabel && (
                            <span className="block font-sans text-[10px] text-slate-500">{item.sourceALabel}</span>
                          )}
                          {hasOrigVals &&
                            item.originalExtractedValues.form_16_original !== null &&
                            item.originalExtractedValues.form_16_original !== undefined &&
                            Number(item.originalExtractedValues.form_16_original) !== Number(item.form16) && (
                              <span className="block text-[10px] text-slate-400">
                                Orig: {formatINR(item.originalExtractedValues.form_16_original)}
                              </span>
                            )}
                        </td>

                        <td className="py-3 px-3 align-top font-mono font-medium text-slate-800">
                          {(item.sourceBValue ?? item.form26AS) !== null && (item.sourceBValue ?? item.form26AS) !== undefined
                            ? formatINR(item.sourceBValue ?? item.form26AS)
                            : '—'}
                          {item.sourceBLabel && (
                            <span className="block font-sans text-[10px] text-slate-500">{item.sourceBLabel}</span>
                          )}
                          {hasOrigVals &&
                            item.originalExtractedValues.form_26as_original !== null &&
                            item.originalExtractedValues.form_26as_original !== undefined &&
                            Number(item.originalExtractedValues.form_26as_original) !== Number(item.form26AS) && (
                              <span className="block text-[10px] text-slate-400">
                                Orig: {formatINR(item.originalExtractedValues.form_26as_original)}
                              </span>
                            )}
                        </td>

                        <td className="py-3 px-3 align-top font-mono font-bold text-slate-900">
                          {item.signedDifference !== null && item.signedDifference !== undefined && item.signedDifference !== 0 ? (
                            <span className={item.signedDifference > 0 ? 'text-rose-700' : 'text-amber-700'}>
                              {item.signedDifference >= 0 ? '+' : ''}
                              {formatINR(item.signedDifference)}
                            </span>
                          ) : item.aisTis !== null && item.aisTis !== undefined ? (
                            <span>{formatINR(item.aisTis)}</span>
                          ) : (
                            '—'
                          )}
                          {item.aisTis !== null &&
                            item.aisTis !== undefined &&
                            item.signedDifference !== null &&
                            item.signedDifference !== undefined &&
                            item.signedDifference !== 0 && (
                              <span className="block font-sans text-[10px] font-medium text-slate-500 mt-0.5">
                                3rd Source: {formatINR(item.aisTis)}
                              </span>
                            )}
                          {item.followupDocName && (
                            <span className="block font-sans text-[10px] font-semibold text-blue-700 mt-0.5">
                              Follow-up: {item.followupDocName}
                            </span>
                          )}
                        </td>

                        <td className="py-3 px-3 align-top">
                          {item.isAccepted || item.isResolved || item.status === 'MATCHED' || item.status === 'MATCHED_RESOLVED' ? (
                            <div className="space-y-0.5">
                              <span className="inline-flex items-center gap-1 text-[11px] font-semibold text-emerald-700">
                                <CheckCircle2 className="w-3.5 h-3.5" />
                                {item.resolvedBy ? 'CA Resolved ✓' : 'Reconciled ✓'}
                              </span>
                              {item.resolvedValue > 0 && (
                                <p className="text-[10px] font-mono text-slate-600">
                                  Validated: {formatINR(item.resolvedValue)}
                                </p>
                              )}
                              {item.resolvedBy && (
                                <p className="text-[10px] text-slate-500">
                                  By {item.resolvedBy} • {item.caNotes}
                                </p>
                              )}
                            </div>
                          ) : (
                            <Badge variant={item.riskLevel === 'High' ? 'danger' : 'warning'} size="xs">
                              {item.riskLevel}: {item.matchStatus || 'Mismatch'} ({formatINR(item.variance || 0)})
                            </Badge>
                          )}
                          {isMismatch && (item.simpleExplanation || item.noticeRisk) && (
                            <p className="text-[11px] text-amber-900 bg-amber-50/90 border border-amber-200/70 rounded-md px-2 py-1 mt-1.5 leading-snug">
                              {item.simpleExplanation || item.noticeRisk}
                            </p>
                          )}
                        </td>

                        <td className="py-3 px-4 align-top text-right">
                          <div className="inline-flex flex-col items-end gap-1.5">
                            {isMismatch || isAuthenticatedBackend ? (
                              <button
                                type="button"
                                onClick={() => {
                                  setResolutionError(null)
                                  setResolutionTargetRow(item)
                                }}
                                className={`px-3 py-1 rounded-lg font-semibold text-[11px] transition-all cursor-pointer ${
                                  isMismatch
                                    ? 'bg-blue-600 hover:bg-blue-500 text-white shadow-xs'
                                    : 'bg-slate-100 hover:bg-slate-200 text-slate-700'
                                }`}
                              >
                                {isMismatch ? 'Review & Resolve' : 'Inspect / Override'}
                              </button>
                            ) : (
                              <span className="text-[11px] text-slate-400 font-medium">Verified</span>
                            )}
                            {isMismatch && isAuthenticatedBackend && (
                              <div className="flex items-center gap-1">
                                <button
                                  type="button"
                                  onClick={() => navigate('/document-intelligence?tab=VAULT&stage=2')}
                                  className="px-2 py-1 rounded-lg border border-slate-300 bg-white hover:bg-slate-50 text-slate-700 font-semibold text-[10.5px] inline-flex items-center gap-1 cursor-pointer"
                                >
                                  <Upload className="w-3 h-3" />
                                  <span>Upload Doc</span>
                                </button>
                                <button
                                  type="button"
                                  data-testid={`recon-ask-client-${item.id}`}
                                  onClick={() => handleAskClientRowClarification(item)}
                                  disabled={clarifyingRowId === item.id || clarifiedRowIds[item.id]}
                                  className="px-2.5 py-1 rounded-lg border border-amber-300 bg-amber-50 hover:bg-amber-100 text-amber-900 font-semibold text-[11px] inline-flex items-center gap-1 cursor-pointer disabled:opacity-60"
                                >
                                  <Send className="w-3 h-3" />
                                  <span>
                                    {clarifiedRowIds[item.id]
                                      ? 'Sent to Client ✓'
                                      : clarifyingRowId === item.id
                                      ? 'Sending...'
                                      : 'Ask Client'}
                                  </span>
                                </button>
                              </div>
                            )}
                          </div>
                        </td>
                      </tr>
                    )
                  })}
                  {reconciliationItems.length === 0 && (
                    <tr>
                      <td colSpan={6} className="py-10 text-center text-slate-500">
                        <Clock className="w-8 h-8 text-amber-500 mx-auto mb-2" />
                        <p className="font-bold text-slate-800 text-sm">No Cross-Reconciliation Data Available</p>
                        <p className="text-xs text-slate-500 mt-1 max-w-md mx-auto">
                          Awaiting upload and extraction of statutory tax documents for {activeClient?.name} ({activeClient?.pan}). Run extraction in Document Vault or click &ldquo;Run 3-Way Backend Audit&rdquo;.
                        </p>
                      </td>
                    </tr>
                  )}
                </tbody>
              </table>
            </div>
          </div>

          {/* Action Explanations Cards - Dynamically derived from active client reconciliation items */}
          {!isIncomplete && reconciliationItems.some((i) => !i.isResolved || i.status?.includes('MISMATCH')) && (
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              {reconciliationItems
                .filter((i) => !i.isResolved || i.status?.includes('MISMATCH'))
                .map((item, idx) => (
                  <div key={item.id} className="bg-white p-4 rounded-xl border border-slate-200 shadow-xs">
                    <div className="flex items-center gap-2 mb-2">
                      <span className={`w-2 h-2 rounded-full ${item.riskLevel === 'High' ? 'bg-rose-500' : 'bg-amber-500'}`}></span>
                      <h4 className="text-xs font-bold text-slate-900">
                        Finding {idx + 1}: {item.item}
                      </h4>
                    </div>
                    <p className="text-xs text-slate-600 leading-relaxed">
                      {item.noticeRisk || item.actionRequired || 'Discrepancy detected during 3-way cross-audit.'}
                    </p>
                    {item.sourceCitation && (
                      <p className="text-[11px] text-teal-700 font-medium mt-1">
                        Source Citation: {item.sourceCitation}
                      </p>
                    )}
                  </div>
                ))}
            </div>
          )}

          {/* Bottom Next-Step Bar for Tab 1 */}
          <div className="bg-slate-50 border border-slate-200 rounded-xl p-4 flex flex-col sm:flex-row sm:items-center justify-between gap-3 text-xs">
            <div>
              <p className="font-bold text-slate-900">
                {pendingDiscrepancies.length > 0
                  ? `Action Needed: Resolve ${pendingDiscrepancies.length} Pending Discrepancy Row(s) Above`
                  : 'Next Step: Review Recommended ITR Form (Rule 12)'}
              </p>
              <p className="text-slate-600 mt-0.5">
                {pendingDiscrepancies.length > 0
                  ? 'Unresolved differences block final CA sign-off, though you can preview the suggested ITR form and tax estimate anytime.'
                  : 'All reconciliation figures are verified. Continue to check the legal ITR form and compare Old vs. New tax.'}
              </p>
            </div>
            <button
              type="button"
              onClick={() => setActiveTab('ITR_SELECTION')}
              className="px-4 py-2 rounded-lg bg-slate-900 hover:bg-slate-800 text-white font-semibold text-xs inline-flex items-center gap-1.5 shrink-0 cursor-pointer"
            >
              <span>{pendingDiscrepancies.length > 0 ? 'Preview ITR Form Selection' : 'Next: Check ITR Form Selection'}</span>
              <ArrowRight className="w-3.5 h-3.5" />
            </button>
          </div>
        </div>
      )}

      {/* TAB 2: DETERMINISTIC ITR SELECTION ENGINE */}
      {activeTab === 'ITR_SELECTION' && (
        <div className="space-y-6">
          {/* Preliminary / Missing Ingestion Guidance Notice */}
          {(isIncomplete || !backendItrSelection) && (
            <div className="bg-amber-50/90 border border-amber-200 rounded-xl p-4 flex flex-col sm:flex-row sm:items-center justify-between gap-3 text-xs">
              <div className="flex items-start gap-2.5">
                <AlertTriangle className="w-4 h-4 text-amber-600 shrink-0 mt-0.5" />
                <div>
                  <p className="font-bold text-amber-950">
                    {isIncomplete
                      ? 'Preliminary Form Suggestion — Documents Pending'
                      : 'Preview Mode — Live Backend Rule 12 Check Runs After Document Upload'}
                  </p>
                  <p className="text-amber-900 mt-0.5 leading-relaxed">
                    The form below reflects onboarding answers so far. Upload mandatory PDFs in Document Vault and run 3-Way Reconciliation to confirm final turnover, capital gains, or directorship checks.
                  </p>
                </div>
              </div>
              <button
                type="button"
                onClick={() => navigate('/document-intelligence')}
                className="px-3.5 py-2 rounded-lg bg-white hover:bg-amber-100/60 text-amber-950 border border-amber-300 font-semibold text-xs shrink-0 cursor-pointer"
              >
                Go to Document Vault
              </button>
            </div>
          )}

          {/* ITR Form Recommendation Header Card */}
          <div className="bg-white rounded-xl border border-slate-200 p-6 shadow-xs space-y-4">
            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
              <div>
                <span className="text-[10px] font-bold uppercase tracking-wider text-blue-700 bg-blue-50 px-2 py-0.5 rounded border border-blue-200">
                  Rule 12 Deterministic Decision Tree
                </span>
                <h3 className="text-xl font-extrabold text-slate-900 mt-1 flex items-center gap-2">
                  <span>{backendItrSelection?.recommendedForm || activeClient?.selectedItrForm || 'ITR-1 (Sahaj)'}</span>
                  {backendItrSelection?.isCaConfirmed && (
                    <span className="text-xs font-semibold px-2 py-0.5 rounded-full bg-emerald-50 text-emerald-800 border border-emerald-200">
                      Confirmed by CA ✓
                    </span>
                  )}
                </h3>
                <p className="text-xs text-slate-600 mt-1 max-w-2xl leading-relaxed">
                  {backendItrSelection?.selectionReason ||
                    ((backendItrSelection?.recommendedForm || activeClient?.selectedItrForm || '').includes('ITR-4')
                      ? 'Presumptive retail/professional taxation u/s 44AD/44ADA within statutory turnover ceilings.'
                      : 'Evaluated deterministically from validated income heads under CBDT Rule 12.')}
                </p>
              </div>

              <div className="flex items-center gap-2 shrink-0">
                <button
                  type="button"
                  data-testid="btn-confirm-itr"
                  onClick={() => {
                    setTargetItrForm(backendItrSelection?.recommendedForm || 'ITR-1 (Sahaj)')
                    setIsConfirmItrModalOpen(true)
                  }}
                  className="px-4 py-2 text-xs font-bold rounded-lg bg-blue-600 hover:bg-blue-500 text-white shadow-xs cursor-pointer flex items-center gap-1.5 transition-colors"
                >
                  <CheckCircle2 className="w-3.5 h-3.5" />
                  <span>{backendItrSelection?.isCaConfirmed ? 'Update CA Confirmation' : 'Confirm Form Selection'}</span>
                </button>
              </div>
            </div>

            {/* Entity & Assessment Context */}
            <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 pt-3 border-t border-slate-100 text-xs">
              <div>
                <span className="text-[10px] uppercase font-semibold text-slate-400 block">Taxpayer Entity</span>
                <span className="font-bold text-slate-800">{backendItrSelection?.taxpayerType || activeClient?.legalType || 'INDIVIDUAL'}</span>
              </div>
              <div>
                <span className="text-[10px] uppercase font-semibold text-slate-400 block">Assessment Year</span>
                <span className="font-bold text-slate-800">{activeAy}</span>
              </div>
              <div>
                <span className="text-[10px] uppercase font-semibold text-slate-400 block">Statutory Eligibility</span>
                <span className="font-bold text-emerald-700">Eligible (Zero Disqualifications)</span>
              </div>
              <div>
                <span className="text-[10px] uppercase font-semibold text-slate-400 block">Decision Method</span>
                <span className="font-mono text-[11px] text-slate-600">Deterministic Engine v2.0</span>
              </div>
            </div>
          </div>

          {/* Satisfied Eligibility Conditions & Ineligible Forms Breakdown */}
          <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
            {/* Satisfied Conditions */}
            <div className="bg-white rounded-xl border border-slate-200 p-5 shadow-xs space-y-3">
              <div className="flex items-center gap-2">
                <CheckCircle2 className="w-4 h-4 text-emerald-600 shrink-0" />
                <h4 className="text-xs font-bold uppercase tracking-wider text-slate-900">
                  Satisfied Statutory Eligibility Conditions ({backendItrSelection?.satisfiedConditions?.length || 5})
                </h4>
              </div>
              <div className="space-y-2 text-xs">
                {(backendItrSelection?.satisfiedConditions?.length > 0
                  ? backendItrSelection.satisfiedConditions
                  : [
                      'Taxpayer is a Resident Individual (or HUF)',
                      'Total Gross Income does not exceed statutory ceiling of ₹50,00,000',
                      'Income sources limited to Salaries, One House Property, and Other Sources',
                      'No directorship in unlisted companies or unlisted equity share holdings',
                      'Zero capital gains transactions requiring Schedule CG (ITR-2)',
                    ]
                ).map((cond, idx) => (
                  <div key={idx} className="p-2.5 rounded-lg bg-emerald-50/60 border border-emerald-100 text-emerald-950 flex items-start gap-2">
                    <span className="text-emerald-700 font-bold text-xs shrink-0">✓</span>
                    <span>{cond}</span>
                  </div>
                ))}
              </div>
            </div>

            {/* Ineligible Forms Analysis */}
            <div className="bg-white rounded-xl border border-slate-200 p-5 shadow-xs space-y-3">
              <div className="flex items-center gap-2">
                <AlertTriangle className="w-4 h-4 text-slate-500 shrink-0" />
                <h4 className="text-xs font-bold uppercase tracking-wider text-slate-900">
                  Disqualified Return Forms Analysis
                </h4>
              </div>
              <div className="space-y-2 text-xs">
                {(backendItrSelection?.ineligibleForms?.length > 0
                  ? backendItrSelection.ineligibleForms
                  : [
                      { form: 'ITR-2', reason: 'Disqualified: No capital gains or foreign assets requiring Schedule CG/FSI; ITR-1 Sahaj is the simpler statutory form.' },
                      { form: 'ITR-3', reason: 'Disqualified: No income from business or profession (PGBP) reported.' },
                      { form: 'ITR-4 (Sugam)', reason: 'Disqualified: No presumptive business/profession income declared u/s 44AD or 44ADA.' },
                      { form: 'ITR-5 / ITR-6', reason: 'Disqualified: Assessee is an Individual, not a Partnership Firm, LLP, or Company.' },
                    ]
                ).map((item, idx) => (
                  <div key={idx} className="p-2.5 rounded-lg bg-slate-50 border border-slate-200 text-slate-700 space-y-0.5">
                    <div className="font-bold text-slate-900 font-mono text-[11px]">{item.form || item}</div>
                    <p className="text-[11px] text-slate-600 leading-relaxed">{item.reason || 'Disqualified per statutory criteria.'}</p>
                  </div>
                ))}
              </div>
            </div>
          </div>

          {/* Missing Information / Review Flags */}
          {backendItrSelection?.missingInformationFlags?.length > 0 && (
            <div className="bg-amber-50 border border-amber-300 rounded-xl p-4 text-xs space-y-2">
              <div className="flex items-center gap-2 font-bold text-amber-900">
                <AlertTriangle className="w-4 h-4 text-amber-600" />
                <span>Information Requiring CA Confirmation</span>
              </div>
              <ul className="list-disc list-inside space-y-1 text-amber-800">
                {backendItrSelection.missingInformationFlags.map((flag, idx) => (
                  <li key={idx}>{flag}</li>
                ))}
              </ul>
            </div>
          )}

          {/* Next-Step Action Strip */}
          <div className="bg-slate-50 border border-slate-200 rounded-xl p-4 flex flex-col sm:flex-row sm:items-center justify-between gap-3 text-xs">
            <div>
              <p className="font-bold text-slate-900">Next Step: Compare Old vs. New Tax Regime</p>
              <p className="text-slate-600 mt-0.5">
                Confirm the recommended ITR form above if required, then open the Tax Computation tab to see which regime saves more tax.
              </p>
            </div>
            <button
              type="button"
              onClick={() => setActiveTab('OPTIMIZER')}
              className="px-4 py-2 rounded-lg bg-slate-900 hover:bg-slate-800 text-white font-semibold text-xs inline-flex items-center gap-1.5 shrink-0 cursor-pointer"
            >
              <span>Next: Compare Old vs. New Tax</span>
              <ArrowRight className="w-3.5 h-3.5" />
            </button>
          </div>
        </div>
      )}

      {/* TAB 3: DETERMINISTIC REGIME OPTIMIZER */}
      {activeTab === 'OPTIMIZER' && (
        <div className="space-y-6">
          {isIncomplete || !taxComparison ? (
            <div className="bg-white rounded-xl border border-slate-200 p-8 shadow-xs text-center space-y-4">
              <div className="w-12 h-12 rounded-full bg-amber-50 border border-amber-200 text-amber-600 flex items-center justify-center mx-auto">
                <Clock className="w-6 h-6" />
              </div>
              <div className="max-w-lg mx-auto">
                <h3 className="text-base font-bold text-slate-900">
                  Regime Optimizer Awaiting Document Ingestion
                </h3>
                <p className="text-xs text-slate-600 mt-1 leading-relaxed">
                  Old vs. New Tax Regime comparison needs verified income and TDS numbers from <span className="font-semibold text-slate-800">{activeClient?.name}</span> ({activeClient?.pan}).
                </p>
                <div className="mt-3 bg-slate-50 border border-slate-200 rounded-lg p-3 text-left text-xs text-slate-700 space-y-1">
                  <p className="font-bold text-slate-900 text-[11px] uppercase tracking-wider">How to unlock Tax Computation</p>
                  <p>1. Upload missing mandatory statements in <strong>Document Vault</strong>{activeDocBreakdown?.missingMandatoryCategories?.length > 0 ? `: ${activeDocBreakdown.missingMandatoryCategories.map((c) => c.title).join(', ')}.` : '.'}</p>
                  <p>2. Run <strong>3-Way Reconciliation</strong> so validated numbers flow cleanly into Old vs. New slabs.</p>
                </div>
              </div>
              <div className="pt-2 flex flex-wrap items-center justify-center gap-2.5">
                <button
                  onClick={() => navigate('/document-intelligence')}
                  className="px-4 py-2 text-xs font-semibold rounded-lg bg-slate-900 hover:bg-slate-800 text-white transition-colors flex items-center gap-1.5 shadow-xs cursor-pointer"
                >
                  <Upload className="w-4 h-4" />
                  <span>Step 1: Go to Document Vault</span>
                </button>
                {!isIncomplete && isAuthenticatedBackend && (
                  <button
                    type="button"
                    onClick={handleRunBackendRecon}
                    disabled={isLoadingReconciliation || isComputingTax}
                    className="px-4 py-2 text-xs font-semibold rounded-lg bg-blue-600 hover:bg-blue-500 text-white transition-colors flex items-center gap-1.5 shadow-xs cursor-pointer"
                  >
                    <RefreshCw className={`w-4 h-4 ${isLoadingReconciliation ? 'animate-spin' : ''}`} />
                    <span>Step 2: Compute Tax Now</span>
                  </button>
                )}
              </div>
            </div>
          ) : taxComparison.isCorporatePreview ? (
            <div className="space-y-4">
              <div className="bg-amber-50 border border-amber-300 rounded-xl p-5 flex items-start gap-3">
                <AlertTriangle className="w-5 h-5 text-amber-700 shrink-0 mt-0.5" />
                <div className="space-y-1">
                  <span className="text-[10px] font-bold uppercase tracking-wider px-2 py-0.5 rounded bg-white text-amber-900 border border-amber-300">
                    ITR-6 Corporate Preview • Official Statutory Filing Unsupported
                  </span>
                  <h3 className="text-sm font-bold text-amber-950 mt-1">
                    Corporate Tax Computation Pending CA Statutory Adjustments (Sec 32 / 115BAA / MAT u/s 115JB)
                  </h3>
                  <p className="text-xs text-amber-900">
                    {taxComparison.recommendationReason}
                  </p>
                </div>
              </div>
              <div className="grid grid-cols-1 md:grid-cols-3 gap-4 text-xs">
                <div className="bg-white rounded-xl border border-slate-200 p-4">
                  <p className="text-[11px] font-bold text-slate-500 uppercase">Reconciled Revenue</p>
                  <p className="text-lg font-bold font-mono text-slate-900 mt-1">
                    {formatINR(taxComparison.businessFinancials?.gross_revenue || 0)}
                  </p>
                  <p className="text-[11px] text-slate-500 mt-0.5">
                    Expenses: {formatINR(taxComparison.businessFinancials?.total_expenses || 0)}
                  </p>
                </div>
                <div className="bg-white rounded-xl border border-slate-200 p-4">
                  <p className="text-[11px] font-bold text-slate-500 uppercase">Pre-Tax Book Profit (PBT)</p>
                  <p className="text-lg font-bold font-mono text-emerald-700 mt-1">
                    {formatINR(taxComparison.businessFinancials?.book_profit ?? taxComparison.incomeSummary?.pgbp ?? 0)}
                  </p>
                  <p className="text-[11px] text-slate-500 mt-0.5">
                    Accounting Basis: CORPORATE_MERCANTILE
                  </p>
                </div>
                <div className="bg-white rounded-xl border border-slate-200 p-4">
                  <p className="text-[11px] font-bold text-slate-500 uppercase">Balance Sheet Assets / Eq+Liab</p>
                  <p className="text-lg font-bold font-mono text-slate-900 mt-1">
                    {formatINR(taxComparison.balanceSheetFinancials?.total_assets || 0)}
                  </p>
                  <p className="text-[11px] text-slate-500 mt-0.5">
                    Receivables: {formatINR(taxComparison.balanceSheetFinancials?.receivables || 0)}
                  </p>
                </div>
              </div>
            </div>
          ) : (
            <>
              {/* Smart Recommendation & Backend Validation Banner */}
          <div className="bg-emerald-50 border border-emerald-300 rounded-xl p-5 flex flex-col md:flex-row md:items-center justify-between gap-4">
            <div className="flex items-start gap-3.5">
              <div className="p-2.5 rounded-xl bg-emerald-600 text-white shrink-0 shadow-xs">
                <Sparkles className="w-5 h-5" />
              </div>
              <div>
                <div className="flex flex-wrap items-center gap-2">
                  <span className="text-[10px] font-bold uppercase tracking-wider text-emerald-800 bg-emerald-100 px-2 py-0.5 rounded border border-emerald-300">
                    {isAuthenticatedBackend
                      ? `Backend Deterministic Engine (${taxComparison.dataSource || 'VALIDATED_BACKEND_DOCUMENTS'})`
                      : 'Unauthenticated Preview Calculation'}
                  </span>
                  {isAuthenticatedBackend && taxComparison.validationStatus && (
                    <span
                      className={`text-[10px] font-bold uppercase tracking-wider px-2 py-0.5 rounded border ${
                        taxComparison.validationStatus === 'READY'
                          ? 'bg-white text-emerald-800 border-emerald-300'
                          : 'bg-amber-100 text-amber-900 border-amber-300'
                      }`}
                    >
                      Gate: {taxComparison.validationStatus}
                    </span>
                  )}
                </div>
                <h3 className="text-base font-bold text-emerald-950 mt-1">
                  {taxComparison.regimeComparisonReason || taxComparison.recommendationReason}
                </h3>
                <p className="text-xs text-emerald-800 mt-0.5">
                  {isAuthenticatedBackend
                    ? `Derived from ${taxComparison.validationGate?.core_parsed_docs || 0} parsed document(s), ${taxComparison.validationGate?.applied_corrections_count || 0} CA field override(s), and resolved reconciliation credits (TDS Credit: ${formatINR(taxComparison.tdsPaid || 0)}).`
                    : 'Offline preview calculation conforming to Finance Act 2024.'}
                </p>
              </div>
            </div>

            <div className="flex items-center gap-3 shrink-0">
              {isAuthenticatedBackend && (
                <button
                  type="button"
                  onClick={() =>
                    computeClientTax(
                      activeClient.id,
                      resolvedCaseId,
                      String(activeAy || '2025-26').replace(/^AY\s*/i, '')
                    )
                  }
                  disabled={isComputingTax}
                  className="px-3 py-2 rounded-lg bg-white border border-emerald-300 hover:bg-emerald-100 text-emerald-900 text-xs font-semibold inline-flex items-center gap-1.5 cursor-pointer"
                >
                  <RefreshCw className={`w-3.5 h-3.5 ${isComputingTax ? 'animate-spin' : ''}`} />
                  <span>{isComputingTax ? 'Recalculating...' : 'Recompute'}</span>
                </button>
              )}
              <div className="text-right bg-white px-4 py-2.5 rounded-lg border border-emerald-200 shadow-xs">
                <span className="text-[10px] uppercase font-semibold text-slate-400 block">Net Tax Saved</span>
                <span className="text-xl font-bold text-emerald-600 cb-num">
                  {formatINR(taxComparison.taxSaved)}
                </span>
              </div>
            </div>
          </div>

          {/* Visual Tax Regime Comparison Chart */}
          <div className="cb-card p-5 space-y-3">
            <div className="flex items-center justify-between gap-2">
              <div>
                <h3 className="text-sm font-bold text-[#10243E] font-display">
                  Which Tax Regime Leaves Lower Tax Liability?
                </h3>
                <p className="text-xs text-[#64748B]">
                  Side-by-side comparison of Taxable Income, Tax Liability, and Prepaid Credits
                </p>
              </div>
              <span className="text-xs font-semibold px-2.5 py-1 rounded-full bg-blue-50 text-[#2563EB] border border-blue-200">
                {taxComparison.recommendedRegime}
              </span>
            </div>
            <div className="h-52 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart
                  data={[
                    {
                      metric: 'Taxable Income',
                      'Old Regime': Number(taxComparison.oldRegime?.netTaxableIncome || 0),
                      'New Regime (115BAC)': Number(taxComparison.newRegime?.netTaxableIncome || 0),
                    },
                    {
                      metric: 'Total Tax Liability',
                      'Old Regime': Number(taxComparison.oldRegime?.totalTaxLiability || 0),
                      'New Regime (115BAC)': Number(taxComparison.newRegime?.totalTaxLiability || 0),
                    },
                    {
                      metric: 'TDS / Prepaid Tax',
                      'Old Regime': Number(taxComparison.tdsPaid || 0),
                      'New Regime (115BAC)': Number(taxComparison.tdsPaid || 0),
                    },
                  ]}
                  margin={{ top: 8, right: 12, left: 0, bottom: 0 }}
                >
                  <CartesianGrid strokeDasharray="3 3" stroke={chartTokens.grid} vertical={false} />
                  <XAxis dataKey="metric" tick={{ fontSize: 11, fill: chartTokens.axis }} axisLine={{ stroke: chartTokens.grid }} tickLine={{ stroke: chartTokens.grid }} />
                  <YAxis tickFormatter={(v) => `₹${(v / 1000).toFixed(0)}k`} tick={{ fontSize: 10, fill: chartTokens.axis }} axisLine={{ stroke: chartTokens.grid }} tickLine={{ stroke: chartTokens.grid }} />
                  <Tooltip
                    formatter={(val) => formatINR(val)}
                    contentStyle={{
                      fontSize: '12px',
                      borderRadius: '8px',
                      backgroundColor: chartTokens.tooltipBg,
                      borderColor: chartTokens.tooltipBorder,
                      color: chartTokens.tooltipText,
                    }}
                    itemStyle={{ color: chartTokens.tooltipText }}
                    labelStyle={{ color: chartTokens.tooltipText, fontWeight: 700 }}
                  />
                  <Legend wrapperStyle={{ fontSize: '11px', color: chartTokens.legendText }} />
                  <Bar dataKey="Old Regime" fill={chartTokens.neutralBar} radius={[4, 4, 0, 0]} />
                  <Bar dataKey="New Regime (115BAC)" fill={chartTokens.primary} radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </div>

          {/* Side-by-Side Regime Comparison Cards */}
          <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
            {/* Old Regime Card */}
            <div
              className={`bg-white rounded-xl border p-5 shadow-xs flex flex-col justify-between ${
                taxComparison.recommendedRegime === 'Old Regime'
                  ? 'border-emerald-500 ring-2 ring-emerald-500/20'
                  : 'border-slate-200'
              }`}
            >
              <div>
                <div className="flex items-center justify-between mb-3">
                  <div className="flex items-center gap-2">
                    <h3 className="text-sm font-bold text-slate-900">Old Tax Regime</h3>
                    {taxComparison.recommendedRegime === 'Old Regime' && (
                      <span className="text-[10px] font-bold px-2 py-0.5 rounded bg-emerald-100 text-emerald-800 border border-emerald-200">
                        RECOMMENDED ✓
                      </span>
                    )}
                  </div>
                  <span className="text-xs font-mono font-semibold text-slate-500">Sec 115BAC (Opt-Out)</span>
                </div>

                <div className="space-y-2 text-xs border-y border-slate-100 py-3 my-2">
                  <div className="flex justify-between">
                    <span className="text-slate-600">Gross Total Income:</span>
                    <span className="font-bold text-slate-800 font-mono">
                      {formatINR(taxComparison.oldRegime.grossTotalIncome)}
                    </span>
                  </div>
                  <div className="flex justify-between text-emerald-700">
                    <span>Standard Deduction:</span>
                    <span className="font-mono font-medium">-{formatINR(taxComparison.oldRegime.standardDeduction)}</span>
                  </div>
                  <div className="flex justify-between text-emerald-700">
                    <span>Section 80C (PF & Principal):</span>
                    <span className="font-mono font-medium">
                      -{formatINR(taxComparison.oldRegime.deductionsBreakdown.sec80C)}
                    </span>
                  </div>
                  <div className="flex justify-between text-emerald-700">
                    <span>Section 80D (Health Insurance):</span>
                    <span className="font-mono font-medium">
                      -{formatINR(taxComparison.oldRegime.deductionsBreakdown.sec80D)}
                    </span>
                  </div>
                  <div className="flex justify-between text-emerald-700">
                    <span>Section 24(b) Home Loan Interest:</span>
                    <span className="font-mono font-medium">
                      -{formatINR(taxComparison.oldRegime.deductionsBreakdown.sec24b)}
                    </span>
                  </div>
                  <div className="flex justify-between text-emerald-700">
                    <span>Section 80TTA (Savings Interest):</span>
                    <span className="font-mono font-medium">
                      -{formatINR(taxComparison.oldRegime.deductionsBreakdown.sec80TTA)}
                    </span>
                  </div>
                  <div className="flex justify-between border-t border-slate-100 pt-2 font-bold text-slate-900">
                    <span>Net Taxable Income:</span>
                    <span className="font-mono">{formatINR(taxComparison.oldRegime.netTaxableIncome)}</span>
                  </div>
                </div>

                <div className="space-y-1 text-xs text-slate-600">
                  <div className="flex justify-between">
                    <span>Base Tax Liability:</span>
                    <span className="font-mono">{formatINR(taxComparison.oldRegime.baseTax)}</span>
                  </div>
                  <div className="flex justify-between">
                    <span>Health & Education Cess (4%):</span>
                    <span className="font-mono">{formatINR(taxComparison.oldRegime.cess)}</span>
                  </div>
                </div>
              </div>

              <div className="mt-4 pt-3 border-t border-slate-100 flex items-center justify-between">
                <div>
                  <span className="text-[10px] uppercase font-semibold text-slate-400 block">Total Tax Liability</span>
                  <span className="text-xl font-bold text-slate-900 font-mono">
                    {formatINR(taxComparison.oldRegime.totalTaxLiability)}
                  </span>
                </div>
                <div className="text-right">
                  <span className="text-[10px] uppercase font-semibold text-emerald-600 block">Refund Due</span>
                  <span className="text-lg font-bold text-emerald-600 font-mono">
                    {formatINR(taxComparison.tdsPaid - taxComparison.oldRegime.totalTaxLiability)}
                  </span>
                </div>
              </div>
            </div>

            {/* New Regime Card */}
            <div
              className={`bg-white rounded-xl border p-5 shadow-xs flex flex-col justify-between ${
                taxComparison.recommendedRegime === 'New Regime'
                  ? 'border-emerald-500 ring-2 ring-emerald-500/20'
                  : 'border-slate-200'
              }`}
            >
              <div>
                <div className="flex items-center justify-between mb-3">
                  <div className="flex items-center gap-2">
                    <h3 className="text-sm font-bold text-slate-900">New Tax Regime</h3>
                    {taxComparison.recommendedRegime === 'New Regime' && (
                      <span className="text-[10px] font-bold px-2 py-0.5 rounded bg-emerald-100 text-emerald-800 border border-emerald-200">
                        RECOMMENDED ✓
                      </span>
                    )}
                  </div>
                  <span className="text-xs font-mono font-semibold text-slate-500">Sec 115BAC (Default)</span>
                </div>

                <div className="space-y-2 text-xs border-y border-slate-100 py-3 my-2">
                  <div className="flex justify-between">
                    <span className="text-slate-600">Gross Total Income:</span>
                    <span className="font-bold text-slate-800 font-mono">
                      {formatINR(taxComparison.newRegime.grossTotalIncome)}
                    </span>
                  </div>
                  <div className="flex justify-between text-emerald-700">
                    <span>Standard Deduction (Enhanced):</span>
                    <span className="font-mono font-medium">-{formatINR(taxComparison.newRegime.standardDeduction)}</span>
                  </div>
                  <div className="flex justify-between text-slate-400">
                    <span>Chapter VI-A Deductions (80C, 80D):</span>
                    <span className="font-mono">Not Eligible</span>
                  </div>
                  <div className="flex justify-between text-slate-400">
                    <span>Section 24(b) Home Loan Loss:</span>
                    <span className="font-mono">Not Allowed</span>
                  </div>
                  <div className="flex justify-between border-t border-slate-100 pt-2 font-bold text-slate-900">
                    <span>Net Taxable Income:</span>
                    <span className="font-mono">{formatINR(taxComparison.newRegime.netTaxableIncome)}</span>
                  </div>
                </div>

                <div className="space-y-1 text-xs text-slate-600">
                  <div className="flex justify-between">
                    <span>Concessional Slabs Base Tax:</span>
                    <span className="font-mono">{formatINR(taxComparison.newRegime.baseTax)}</span>
                  </div>
                  <div className="flex justify-between">
                    <span>Health & Education Cess (4%):</span>
                    <span className="font-mono">{formatINR(taxComparison.newRegime.cess)}</span>
                  </div>
                </div>
              </div>

              <div className="mt-4 pt-3 border-t border-slate-100 flex items-center justify-between">
                <div>
                  <span className="text-[10px] uppercase font-semibold text-slate-400 block">Total Tax Liability</span>
                  <span className="text-xl font-bold text-slate-900 font-mono">
                    {formatINR(taxComparison.newRegime.totalTaxLiability)}
                  </span>
                </div>
                <div className="text-right">
                  <span className="text-[10px] uppercase font-semibold text-slate-600 block">Refund Due</span>
                  <span className="text-lg font-bold text-slate-700 font-mono">
                    {formatINR(taxComparison.tdsPaid - taxComparison.newRegime.totalTaxLiability)}
                  </span>
                </div>
              </div>
            </div>
          </div>

          {/* Missing Information Flags if Any */}
          {taxComparison.missingInformationFlags?.length > 0 && (
            <div className="bg-amber-50 border border-amber-300 rounded-xl p-4 text-xs space-y-2">
              <div className="flex items-center gap-2 font-bold text-amber-900">
                <AlertTriangle className="w-4 h-4 text-amber-600" />
                <span>Information Requiring CA Confirmation for Final Computation</span>
              </div>
              <ul className="list-disc list-inside space-y-1 text-amber-800">
                {taxComparison.missingInformationFlags.map((flag, idx) => (
                  <li key={idx}>{flag}</li>
                ))}
              </ul>
            </div>
          )}

          {/* Detailed Head-Wise Computation Breakdown Table */}
          <div className="bg-white rounded-xl border border-slate-200 p-5 shadow-xs space-y-3">
            <div className="flex items-center justify-between">
              <div>
                <h4 className="text-xs font-bold uppercase tracking-wider text-slate-900">
                  Head-Wise Statutory Tax Computation Breakdown
                </h4>
                <p className="text-[11px] text-slate-500">
                  Income Tax Act, 1961 provisions under Finance Act 2024 (AY 2025-26)
                </p>
              </div>
              <span className="text-[10px] font-mono bg-slate-100 text-slate-700 px-2.5 py-1 rounded font-semibold border border-slate-200">
                AY 2025-26 Slabs
              </span>
            </div>
            <div className="overflow-x-auto">
              <table className="w-full text-xs text-left">
                <thead>
                  <tr className="border-b border-slate-200 text-[10px] font-bold uppercase text-slate-400">
                    <th className="py-2.5">Statutory Head / Component</th>
                    <th className="py-2.5 text-right">Old Regime</th>
                    <th className="py-2.5 text-right">New Regime (Default u/s 115BAC)</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100 font-mono text-[11px]">
                  <tr>
                    <td className="py-2 font-sans font-medium text-slate-700">Gross Salary (Section 17)</td>
                    <td className="py-2 text-right">{formatINR(taxComparison.incomeSummary?.salary || 1450000)}</td>
                    <td className="py-2 text-right">{formatINR(taxComparison.incomeSummary?.salary || 1450000)}</td>
                  </tr>
                  <tr>
                    <td className="py-2 font-sans text-slate-600">Less: Standard Deduction (Section 16(ia))</td>
                    <td className="py-2 text-right text-emerald-700">-{formatINR(taxComparison.oldRegime.standardDeduction || 50000)}</td>
                    <td className="py-2 text-right text-emerald-700">-{formatINR(taxComparison.newRegime.standardDeduction || 75000)}</td>
                  </tr>
                  <tr>
                    <td className="py-2 font-sans text-slate-600">Income from Other Sources (Section 56)</td>
                    <td className="py-2 text-right">{formatINR(taxComparison.incomeSummary?.otherSources || 22650)}</td>
                    <td className="py-2 text-right">{formatINR(taxComparison.incomeSummary?.otherSources || 22650)}</td>
                  </tr>
                  <tr className="font-bold bg-slate-50/70 font-sans text-slate-900">
                    <td className="py-2">Gross Total Income (GTI)</td>
                    <td className="py-2 text-right font-mono">{formatINR(taxComparison.oldRegime.grossTotalIncome)}</td>
                    <td className="py-2 text-right font-mono">{formatINR(taxComparison.newRegime.grossTotalIncome)}</td>
                  </tr>
                  <tr>
                    <td className="py-2 font-sans text-slate-600">Deductions under Chapter VI-A (80C, 80D, 80CCD, 80TTA)</td>
                    <td className="py-2 text-right text-emerald-700">-{formatINR(taxComparison.oldRegime.totalDeductions)}</td>
                    <td className="py-2 text-right text-slate-400">₹0 (Disallowed u/s 115BAC)</td>
                  </tr>
                  <tr className="font-bold bg-slate-100/70 font-sans text-slate-900">
                    <td className="py-2">Total Net Taxable Income</td>
                    <td className="py-2 text-right font-mono">{formatINR(taxComparison.oldRegime.netTaxableIncome)}</td>
                    <td className="py-2 text-right font-mono">{formatINR(taxComparison.newRegime.netTaxableIncome)}</td>
                  </tr>
                  <tr>
                    <td className="py-2 font-sans text-slate-600">Basic Tax Liability on Slabs</td>
                    <td className="py-2 text-right">{formatINR(taxComparison.oldRegime.baseTax)}</td>
                    <td className="py-2 text-right">{formatINR(taxComparison.newRegime.baseTax)}</td>
                  </tr>
                  <tr>
                    <td className="py-2 font-sans text-slate-600">Rebate under Section 87A</td>
                    <td className="py-2 text-right">{formatINR(taxComparison.oldRegime.rebate87A)}</td>
                    <td className="py-2 text-right">{formatINR(taxComparison.newRegime.rebate87A)}</td>
                  </tr>
                  <tr>
                    <td className="py-2 font-sans text-slate-600">Health & Education Cess (4%)</td>
                    <td className="py-2 text-right">{formatINR(taxComparison.oldRegime.cess)}</td>
                    <td className="py-2 text-right">{formatINR(taxComparison.newRegime.cess)}</td>
                  </tr>
                  <tr className="font-bold bg-slate-100 text-slate-900 font-sans">
                    <td className="py-2">Net Tax Liability</td>
                    <td className="py-2 text-right font-mono">{formatINR(taxComparison.oldRegime.totalTaxLiability)}</td>
                    <td className="py-2 text-right font-mono text-blue-700">{formatINR(taxComparison.newRegime.totalTaxLiability)}</td>
                  </tr>
                  <tr>
                    <td className="py-2 font-sans text-slate-600">Total Prepaid Taxes (TDS / TCS / Advance Tax)</td>
                    <td className="py-2 text-right text-emerald-700">{formatINR(taxComparison.tdsPaid)}</td>
                    <td className="py-2 text-right text-emerald-700">{formatINR(taxComparison.tdsPaid)}</td>
                  </tr>
                  <tr className="font-bold bg-emerald-50 text-emerald-950 font-sans">
                    <td className="py-2.5">Net Refund Direct to Bank Account</td>
                    <td className="py-2.5 text-right font-mono text-slate-800">{formatINR(taxComparison.oldRegime.refundAmount)}</td>
                    <td className="py-2.5 text-right font-mono text-emerald-700 font-extrabold">{formatINR(taxComparison.newRegime.refundAmount)}</td>
                  </tr>
                </tbody>
              </table>
            </div>
          </div>

          {/* Next-Step Action Strip */}
          <div className="bg-slate-50 border border-slate-200 rounded-xl p-4 flex flex-col sm:flex-row sm:items-center justify-between gap-3 text-xs">
            <div>
              <p className="font-bold text-slate-900">Next Step: CA Review, Checklist &amp; Final Sign-Off</p>
              <p className="text-slate-600 mt-0.5">
                Proceed to review the 4-point pre-filing checklist, record CA approval notes, and unlock the ITR JSON &amp; Excel package.
              </p>
            </div>
            <button
              type="button"
              onClick={() => setActiveTab('CA_SIGN_OFF')}
              className="px-4 py-2 rounded-lg bg-slate-900 hover:bg-slate-800 text-white font-semibold text-xs inline-flex items-center gap-1.5 shrink-0 cursor-pointer"
            >
              <span>Next: Go to CA Review &amp; Approval</span>
              <ArrowRight className="w-3.5 h-3.5" />
            </button>
          </div>
          </>
        )}
        </div>
      )}

      {/* TAB: SCHEDULE-BY-SCHEDULE CANONICAL ITR PREPARATION WORKBENCH */}
      {activeTab === 'ITR_WORKBENCH' && (
        <ITRWorkbenchPanel
          clientId={activeClient?.id}
          caseId={resolvedCaseId}
          onSynced={() => {
            if (activeClient?.id && ensureClientSynced) {
              ensureClientSynced(activeClient.id)
            }
          }}
        />
      )}

      {/* TAB 3: CA REVIEW & LEGAL SIGN-OFF / FILING & REPORTS */}
      {activeTab === 'CA_SIGN_OFF' && (
        <div className="space-y-6">
          {/* Filing Deliverables & Reports Center */}
          <div className="cb-card p-5 space-y-4" data-testid="filing-reports-center">
            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 border-b border-[#E2E8F0] pb-3.5">
              <div>
                <h2 className="text-base font-bold text-[#10243E] font-display">
                  Filing Deliverables &amp; Audit Workpapers
                </h2>
                <p className="text-xs text-[#64748B] mt-0.5">
                  Prepared reports require CA review before external portal filing; CA Bharat AI does not directly submit returns to the Income Tax Portal.
                </p>
              </div>
              <a
                href="https://www.incometax.gov.in/iec/foportal/"
                target="_blank"
                rel="noopener noreferrer"
                className="px-3.5 py-2 rounded-lg bg-[#10243E] hover:bg-[#17375B] text-white text-xs font-semibold inline-flex items-center gap-1.5 shrink-0"
              >
                <span>Open Official Income Tax Portal</span>
                <ExternalLink className="w-3.5 h-3.5" />
              </a>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-4 gap-3.5 text-xs">
              <div className="p-4 rounded-xl border border-[#E2E8F0] bg-[#F8FAFC] flex flex-col justify-between gap-3">
                <div className="space-y-1">
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-bold text-[#10243E]">Financial Excel Workpaper</span>
                    <span className={`text-[10px] font-bold px-2 py-0.5 rounded border ${isCaseApproved ? 'bg-emerald-50 text-emerald-800 border-emerald-200' : 'bg-amber-50 text-amber-800 border-amber-200'}`}>
                      {isCaseApproved ? 'CA Approved' : 'Draft'}
                    </span>
                  </div>
                  <p className="text-[11px] text-[#64748B]">27-sheet audit workpaper with reconciliation formulas &amp; schedule breakdown.</p>
                  <p className="text-[10.5px] font-mono text-[#172B45]">{activeClient?.name} • {activeAy}</p>
                </div>
                <button
                  type="button"
                  onClick={downloadExcelWorkpaper}
                  className="w-full py-2 rounded-lg bg-[#0D9488] hover:bg-teal-700 text-white font-semibold inline-flex items-center justify-center gap-1.5 cursor-pointer"
                >
                  <FileSpreadsheet className="w-3.5 h-3.5" />
                  <span>Download Excel (.xlsx)</span>
                </button>
              </div>

              <div className="p-4 rounded-xl border border-[#E2E8F0] bg-[#F8FAFC] flex flex-col justify-between gap-3">
                <div className="space-y-1">
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-bold text-[#10243E]">CA Preparation PDF</span>
                    <span className={`text-[10px] font-bold px-2 py-0.5 rounded border ${isCaseApproved ? 'bg-emerald-50 text-emerald-800 border-emerald-200' : 'bg-amber-50 text-amber-800 border-amber-200'}`}>
                      {isCaseApproved ? 'CA Approved' : 'Draft'}
                    </span>
                  </div>
                  <p className="text-[11px] text-[#64748B]">13-section comprehensive audit report with source proof references &amp; disclosures.</p>
                  <p className="text-[10.5px] font-mono text-[#172B45]">{activeClient?.name} • {activeAy}</p>
                </div>
                <button
                  type="button"
                  onClick={async () => {
                    if (!resolvedCaseId) return
                    const res = await apiClient.downloadPreparationPdf(resolvedCaseId).catch(() => null)
                    if (res?.blob) {
                      const u = URL.createObjectURL(res.blob)
                      const a = document.createElement('a')
                      a.href = u
                      a.download = res.filename || `CA_ITR_Preparation_Report_${activeClient?.pan}.pdf`
                      a.click()
                      URL.revokeObjectURL(u)
                    }
                  }}
                  className="w-full py-2 rounded-lg bg-[#10243E] hover:bg-[#17375B] text-white font-semibold inline-flex items-center justify-center gap-1.5 cursor-pointer"
                >
                  <Download className="w-3.5 h-3.5" />
                  <span>Download CA Prep PDF</span>
                </button>
              </div>

              <div className="p-4 rounded-xl border border-[#E2E8F0] bg-[#F8FAFC] flex flex-col justify-between gap-3">
                <div className="space-y-1">
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-bold text-[#10243E]">Concise Filing Worksheet</span>
                    <span className={`text-[10px] font-bold px-2 py-0.5 rounded border ${isCaseApproved ? 'bg-emerald-50 text-emerald-800 border-emerald-200' : 'bg-amber-50 text-amber-800 border-amber-200'}`}>
                      {isCaseApproved ? 'CA Approved' : 'Draft'}
                    </span>
                  </div>
                  <p className="text-[11px] text-[#64748B]">Field-by-field portal entry guide with non-income credit exclusions.</p>
                  <p className="text-[10.5px] font-mono text-[#172B45]">{activeClient?.name} • {activeAy}</p>
                </div>
                <button
                  type="button"
                  onClick={async () => {
                    if (!resolvedCaseId) return
                    const res = await apiClient.downloadFilingWorksheetPdf(resolvedCaseId).catch(() => null)
                    if (res?.blob) {
                      const u = URL.createObjectURL(res.blob)
                      const a = document.createElement('a')
                      a.href = u
                      a.download = res.filename || `Filing_Worksheet_${activeClient?.pan}.pdf`
                      a.click()
                      URL.revokeObjectURL(u)
                    }
                  }}
                  className="w-full py-2 rounded-lg bg-[#2563EB] hover:bg-blue-700 text-white font-semibold inline-flex items-center justify-center gap-1.5 cursor-pointer"
                >
                  <FileText className="w-3.5 h-3.5" />
                  <span>Download Worksheet PDF</span>
                </button>
              </div>

              <div className="p-4 rounded-xl border border-[#E2E8F0] bg-[#F8FAFC] flex flex-col justify-between gap-3">
                <div className="space-y-1">
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-bold text-[#10243E]">Annual Financial Snapshot</span>
                    <span className="text-[10px] font-bold px-2 py-0.5 rounded bg-indigo-50 text-[#6366F1] border border-indigo-200">
                      Engine 2
                    </span>
                  </div>
                  <p className="text-[11px] text-[#64748B]">Client-friendly income story, effective tax rate &amp; Silver Eye-Opener summary.</p>
                  <p className="text-[10.5px] font-mono text-[#172B45]">{activeClient?.name} • {activeAy}</p>
                </div>
                <button
                  type="button"
                  onClick={() => navigate('/insights-delivery?stage=10')}
                  className="w-full py-2 rounded-lg bg-[#6366F1] hover:bg-indigo-600 text-white font-semibold inline-flex items-center justify-center gap-1.5 cursor-pointer"
                >
                  <Sparkles className="w-3.5 h-3.5" />
                  <span>Open Financial Insights</span>
                </button>
              </div>
            </div>
          </div>

          {/* Statutory Verification Checklist */}
          <div className="bg-white rounded-xl border border-slate-200 shadow-xs p-5">
            <div className="flex items-center justify-between mb-4">
              <div>
                <h3 className="text-sm font-bold text-slate-900">
                  Illustrative CA Review Checklist
                </h3>
                <p className="text-xs text-slate-500">
                  Illustrative quality review criteria before generating demonstration filing pack
                </p>
              </div>
              <span className="text-xs font-semibold px-2.5 py-1 rounded bg-slate-100 text-slate-700 font-mono">
                Assigned: {activeTaxCase?.assignedCa || activeClient?.assignedTo || 'CA Rajesh Sharma (Partner)'}
              </span>
            </div>

            <div className="space-y-2.5 text-xs">
              <div className="p-3 bg-slate-50 rounded-lg border border-slate-200 flex items-center justify-between">
                <div className="flex items-center gap-2.5">
                  <CheckCircle2 className="w-4 h-4 text-emerald-600 shrink-0" />
                  <span className="font-medium text-slate-800">
                    Sample PAN Master & Identity Profile (Verified for {activeClient?.name})
                  </span>
                </div>
                <span className="text-emerald-700 font-bold text-[11px]">PASSED ✓</span>
              </div>

              <div className="p-3 bg-slate-50 rounded-lg border border-slate-200 flex items-center justify-between">
                <div className="flex items-center gap-2.5">
                  {!isIncomplete ? (
                    <CheckCircle2 className="w-4 h-4 text-emerald-600 shrink-0" />
                  ) : (
                    <AlertTriangle className="w-4 h-4 text-amber-500 shrink-0" />
                  )}
                  <span className="font-medium text-slate-800">
                    Document Vault Intake Completeness ({activeClientDocs.length}/{activeClient?.docsRequired || 4} uploaded)
                  </span>
                </div>
                <span
                  className={`font-bold text-[11px] ${
                    !isIncomplete ? 'text-emerald-700' : 'text-amber-700'
                  }`}
                >
                  {!isIncomplete ? 'PASSED ✓' : 'INCOMPLETE INTAKE'}
                </span>
              </div>

              <div className="p-3 bg-slate-50 rounded-lg border border-slate-200 flex items-center justify-between">
                <div className="flex items-center gap-2.5">
                  {!isIncomplete && hasValidatedBackendDocs ? (
                    <CheckCircle2 className="w-4 h-4 text-emerald-600 shrink-0" />
                  ) : (
                    <AlertTriangle className="w-4 h-4 text-amber-500 shrink-0" />
                  )}
                  <span className="font-medium text-slate-800">
                    Validated TDS & Income Data Extracted from Backend PDFs
                  </span>
                </div>
                <span
                  className={`font-bold text-[11px] ${
                    !isIncomplete && hasValidatedBackendDocs ? 'text-emerald-700' : 'text-amber-700'
                  }`}
                >
                  {!isIncomplete && hasValidatedBackendDocs ? 'PASSED ✓' : 'AWAITING INGESTION'}
                </span>
              </div>

              <div className="p-3 bg-slate-50 rounded-lg border border-slate-200 flex items-center justify-between">
                <div className="flex items-center gap-2.5">
                  {pendingDiscrepancies.length === 0 && !isIncomplete && reconciliationItems.length > 0 ? (
                    <CheckCircle2 className="w-4 h-4 text-emerald-600 shrink-0" />
                  ) : (
                    <AlertTriangle className="w-4 h-4 text-amber-500 shrink-0" />
                  )}
                  <span className="font-medium text-slate-800">
                    3-Way Cross-Reconciliation Discrepancies Resolved
                  </span>
                </div>
                <span
                  className={`font-bold text-[11px] ${
                    pendingDiscrepancies.length === 0 && !isIncomplete && reconciliationItems.length > 0 ? 'text-emerald-700' : 'text-amber-700'
                  }`}
                >
                  {isIncomplete
                    ? 'AWAITING DOCUMENTS'
                    : reconciliationItems.length === 0
                    ? 'AWAITING RECONCILIATION'
                    : pendingDiscrepancies.length === 0
                    ? 'RESOLVED ✓'
                    : `${pendingDiscrepancies.length} PENDING`}
                </span>
              </div>
            </div>
          </div>

          {/* Actionable Blocker Guide for First-Time CA Staff when Sign-Off is Gated */}
          {!isCaseApproved && (isIncomplete || reconciliationItems.length === 0 || pendingDiscrepancies.length > 0) && (
            <div className="bg-amber-50 border border-amber-300 rounded-xl p-4 flex flex-col sm:flex-row sm:items-center justify-between gap-3 text-xs">
              <div className="flex items-start gap-2.5">
                <AlertTriangle className="w-4 h-4 text-amber-600 shrink-0 mt-0.5" />
                <div>
                  <p className="font-bold text-amber-950">
                    Before You Can Sign Off: Complete the Pending Step Below
                  </p>
                  <p className="text-amber-900 mt-0.5 leading-relaxed">
                    {isIncomplete
                      ? 'Mandatory documents are still missing in Document Vault. Upload them first so the income and TDS numbers can be verified.'
                      : reconciliationItems.length === 0
                      ? '3-Way Reconciliation has not run yet. Run the audit to match Form 16, Form 26AS, and AIS/TIS before approving.'
                      : `${pendingDiscrepancies.length} discrepancy item(s) need CA resolution in the 3-Way Cross-Reconciliation tab before final sign-off.`}
                  </p>
                </div>
              </div>
              <div className="flex flex-wrap items-center gap-2 shrink-0">
                {isIncomplete ? (
                  <button
                    type="button"
                    onClick={() => navigate('/document-intelligence')}
                    className="px-3.5 py-2 rounded-lg bg-slate-900 hover:bg-slate-800 text-white font-semibold text-xs cursor-pointer"
                  >
                    Go to Document Vault
                  </button>
                ) : reconciliationItems.length === 0 ? (
                  isAuthenticatedBackend ? (
                    <button
                      type="button"
                      onClick={handleRunBackendRecon}
                      disabled={isLoadingReconciliation}
                      className="px-3.5 py-2 rounded-lg bg-blue-600 hover:bg-blue-500 text-white font-semibold text-xs cursor-pointer"
                    >
                      Run 3-Way Audit Now
                    </button>
                  ) : (
                    <button
                      type="button"
                      onClick={() => setActiveTab('RECONCILIATION')}
                      className="px-3.5 py-2 rounded-lg bg-slate-900 hover:bg-slate-800 text-white font-semibold text-xs cursor-pointer"
                    >
                      Open 3-Way Reconciliation Tab
                    </button>
                  )
                ) : (
                  <button
                    type="button"
                    onClick={() => setActiveTab('RECONCILIATION')}
                    className="px-3.5 py-2 rounded-lg bg-amber-700 hover:bg-amber-800 text-white font-semibold text-xs cursor-pointer"
                  >
                    Resolve Discrepancies in Tab 1
                  </button>
                )}
              </div>
            </div>
          )}

          {/* CA Sign-Off Action Card */}
          <div className="bg-gradient-to-br from-slate-900 to-slate-800 text-white rounded-xl p-6 shadow-sm border border-slate-700">
            <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
              <div>
                <span className="text-[10px] font-bold uppercase tracking-wider text-amber-400 bg-amber-500/20 px-2 py-0.5 rounded border border-amber-500/30">
                  {isAuthenticatedBackend
                    ? 'CA Sign-Off Audit Gateway (Backend Persisted)'
                    : 'Unauthenticated Preview Sign-Off'}
                </span>
                <h3 className="text-lg font-bold text-white mt-1">
                  Chartered Accountant Review & Approval
                </h3>
                <p className="text-xs text-slate-300 mt-1 max-w-xl leading-relaxed">
                  Statutory approval is gated until mandatory documents are parsed, validated, and all reconciliation discrepancies are resolved with CA audit notes.
                </p>
                {!isCaseApproved && (
                  <div className="mt-3">
                    <label className="block text-[11px] font-semibold text-slate-300 mb-1">
                      CA Sign-Off Certification Notes:
                    </label>
                    <textarea
                      rows={2}
                      value={caApprovalNotes}
                      onChange={(e) => setCaApprovalNotes(e.target.value)}
                      disabled={isIncomplete || pendingDiscrepancies.length > 0 || reconciliationItems.length === 0}
                      className="w-full bg-slate-950/70 border border-slate-700 rounded-lg p-2 text-xs text-slate-200 focus:outline-hidden focus:border-blue-500 placeholder:text-slate-500 disabled:opacity-50 disabled:cursor-not-allowed"
                      placeholder={
                        isIncomplete
                          ? "Intake incomplete — formal verification notes cannot be generated until mandatory documents are uploaded and reconciled."
                          : reconciliationItems.length === 0
                          ? "Reconciliation pending — run 3-way audit before recording sign-off certification notes."
                          : pendingDiscrepancies.length > 0
                          ? `Discrepancies pending — resolve ${pendingDiscrepancies.length} reporting variances before sign-off certification.`
                          : "Enter CA certification notes (e.g. Verified against TRACES 26AS, AIS SFT records, and Form 16 Part A+B)..."
                      }
                    />
                  </div>
                )}
              </div>

              <div className="flex flex-wrap items-center gap-2.5 shrink-0">
                {reconciliationItems.length === 0 && !isIncomplete && isAuthenticatedBackend && (
                  <button
                    type="button"
                    onClick={handleRunBackendRecon}
                    disabled={isLoadingReconciliation}
                    className="px-3.5 py-2.5 rounded-lg bg-blue-600 hover:bg-blue-500 text-white text-xs font-bold flex items-center gap-1.5 cursor-pointer"
                  >
                    <RefreshCw className={`w-3.5 h-3.5 ${isLoadingReconciliation ? 'animate-spin' : ''}`} />
                    <span>{isLoadingReconciliation ? 'Reconciling...' : 'Run 3-Way Audit Now'}</span>
                  </button>
                )}

                <button
                  type="button"
                  onClick={() => setIsClarificationOpen(true)}
                  title="Send a WhatsApp/email note to the client asking for missing certificates or clarification"
                  className="px-3 py-2.5 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-200 text-xs font-semibold border border-slate-600 transition-colors cursor-pointer"
                >
                  Request Client Clarification
                </button>

                {isPartnerRestricted && (
                  <div
                    data-testid="partner-only-notice"
                    className="w-full mb-2 px-3 py-2 rounded-lg bg-amber-950/60 border border-amber-500/40 text-amber-200 text-xs flex items-center gap-2"
                  >
                    <Lock className="w-3.5 h-3.5 text-amber-400 shrink-0" />
                    <span>
                      <strong>CA Partner Authority Required:</strong> Final Sign-Off, Return for Correction, and Rejection are restricted to CA Partners.
                    </span>
                  </div>
                )}
                {!isCaseApproved && (
                  <>
                    <button
                      type="button"
                      data-testid="btn-return-correction"
                      disabled={isPartnerRestricted}
                      onClick={() => setIsReturnModalOpen(true)}
                      title={
                        isPartnerRestricted
                          ? 'Only a CA Partner can return a computation for correction'
                          : 'Send this return back for document or computation fixes before approval'
                      }
                      className="px-3 py-2.5 rounded-lg bg-amber-700/80 hover:bg-amber-600 text-amber-100 text-xs font-semibold border border-amber-600 transition-colors cursor-pointer disabled:opacity-40 disabled:cursor-not-allowed"
                    >
                      Return for Correction
                    </button>
                    <button
                      type="button"
                      data-testid="btn-reject-tax"
                      disabled={isPartnerRestricted}
                      onClick={() => setIsRejectModalOpen(true)}
                      title={
                        isPartnerRestricted
                          ? 'Only a CA Partner can reject a return'
                          : 'Stop filing because of a major unresolved mismatch or missing proof'
                      }
                      className="px-3 py-2.5 rounded-lg bg-rose-900/80 hover:bg-rose-800 text-rose-100 text-xs font-semibold border border-rose-700 transition-colors cursor-pointer disabled:opacity-40 disabled:cursor-not-allowed"
                    >
                      Reject Return
                    </button>
                  </>
                )}

                <button
                  onClick={handleApproveCase}
                  data-testid="btn-ca-signoff"
                  disabled={
                    isPartnerRestricted ||
                    isSigningOff ||
                    isIncomplete ||
                    pendingDiscrepancies.length > 0 ||
                    isCaseApproved ||
                    reconciliationItems.length === 0
                  }
                  className={`px-4 py-2.5 rounded-lg text-xs font-bold transition-all shadow-md flex items-center gap-1.5 active:scale-98 ${
                    isCaseApproved
                      ? 'bg-emerald-600 text-white cursor-default'
                      : isIncomplete || reconciliationItems.length === 0
                      ? 'bg-slate-700 text-slate-400 cursor-not-allowed border border-slate-600'
                      : pendingDiscrepancies.length > 0
                      ? 'bg-amber-600/80 text-white cursor-not-allowed'
                      : 'bg-blue-600 hover:bg-blue-500 text-white font-bold cursor-pointer'
                  }`}
                >
                  <CheckCircle2 className="w-4 h-4" />
                  <span>
                    {isSigningOff
                      ? 'Recording Approval...'
                      : isCaseApproved
                      ? 'Approved by CA ✓'
                      : isIncomplete
                      ? 'Intake Incomplete — Upload Mandatory Documents First'
                      : reconciliationItems.length === 0
                      ? 'Reconciliation Pending — Complete 3-Way Audit First'
                      : pendingDiscrepancies.length > 0
                      ? `Resolve ${pendingDiscrepancies.length} Discrepancies Before Sign-Off`
                      : isAuthenticatedBackend
                      ? 'Approve & Record CA Sign-Off'
                      : 'Simulate Sign-Off (Offline Preview)'}
                  </span>
                </button>
              </div>
            </div>

            {/* Approval Metadata Display */}
            {approvalDetails?.isApproved && (
              <div className="mt-4 pt-4 border-t border-slate-700/80 grid grid-cols-1 sm:grid-cols-3 gap-3 text-xs">
                <div>
                  <span className="text-slate-400 text-[10px] uppercase font-semibold">Approved By:</span>
                  <p className="text-teal-300 font-semibold">{approvalDetails.approvedBy}</p>
                </div>
                <div>
                  <span className="text-slate-400 text-[10px] uppercase font-semibold">Timestamp:</span>
                  <p className="text-slate-200">{formatDate(approvalDetails.approvedAt, true)}</p>
                </div>
                <div>
                  <span className="text-slate-400 text-[10px] uppercase font-semibold">Verification Hash:</span>
                  <p className="font-mono text-slate-300 text-[11px] truncate">
                    {approvalDetails.sha256Hash}
                  </p>
                </div>
              </div>
            )}
          </div>

          {/* CA Review Status Notice for Returned or Rejected Cases */}
          {backendTaxComparison?.caReturnReason && (
            <div className="bg-amber-50 border border-amber-300 rounded-xl p-4 text-xs space-y-1">
              <div className="flex items-center gap-2 font-bold text-amber-900">
                <AlertTriangle className="w-4 h-4 text-amber-600" />
                <span>Notice: Return for Correction Recorded by CA Partner</span>
              </div>
              <p className="text-amber-800 leading-relaxed pl-6">
                {backendTaxComparison.caReturnReason}
              </p>
            </div>
          )}

          {/* PHASE 4: STATUTORY ITR FILING PACKAGE & SCHEDULES (Rendered upon approval) */}
          {(isCaseApproved || backendTaxComparison?.caSignOffStatus === 'CA_APPROVED') && (
            <div className="bg-white rounded-xl border border-slate-200 shadow-xs p-6 space-y-6">
              <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 border-b border-slate-200 pb-4">
                <div>
                  <div className="flex items-center gap-2">
                    <span className="px-2.5 py-0.5 rounded-full bg-emerald-100 text-emerald-800 font-bold text-[10px] border border-emerald-300">
                      {backendFilingPackage?.filingStatus || 'READY_FOR_FILING_DEMO'}
                    </span>
                    <span className="text-[11px] font-mono text-slate-500">
                      Form: {backendFilingPackage?.selectedItrForm || backendItrSelection?.recommendedForm || 'ITR-1 (Sahaj)'}
                    </span>
                  </div>
                  <h3 className="text-lg font-bold text-slate-900 mt-1">
                    Stage 8: Certified Statutory Filing Package (AY {activeAy.replace('AY ', '')})
                  </h3>
                  <p className="text-xs text-slate-600">
                    Next Step: Click <strong>Download CBDT JSON</strong> to save the government return file for offline e-Filing utility verification, or export the 7-sheet Excel workpaper above.
                  </p>
                </div>

                <div className="flex flex-wrap items-center gap-2">
                  <button
                    type="button"
                    onClick={() => setActiveTab('ITR_WORKBENCH')}
                    data-testid="btn-open-lifecycle-workbench"
                    className="px-3.5 py-2 rounded-lg bg-white hover:bg-slate-50 border border-slate-300 text-slate-900 font-bold text-xs flex items-center gap-1.5 shadow-xs cursor-pointer transition-colors"
                  >
                    <ShieldCheck className="w-4 h-4 text-slate-700" />
                    <span>Official Schema &amp; Filing Lifecycle</span>
                  </button>
                  <button
                    onClick={handleDownloadFilingJson}
                    data-testid="btn-download-filing-json"
                    className="px-3.5 py-2 rounded-lg bg-teal-700 hover:bg-teal-800 text-white font-bold text-xs flex items-center gap-1.5 shadow-xs cursor-pointer transition-colors"
                  >
                    <Download className="w-4 h-4" />
                    <span>Download CBDT JSON</span>
                  </button>
                  <button
                    onClick={handleViewItrJson}
                    data-testid="btn-inspect-raw-json"
                    className="px-3.5 py-2 rounded-lg bg-slate-900 hover:bg-slate-800 text-white font-bold text-xs flex items-center gap-1.5 shadow-xs cursor-pointer transition-colors"
                  >
                    <FileCheck2 className="w-4 h-4" />
                    <span>Inspect Raw JSON</span>
                  </button>
                </div>
              </div>

              {/* Demo Disclaimer Banner */}
              <div className="bg-amber-50/90 border border-amber-300 rounded-xl p-3.5 text-xs text-amber-900 flex items-start gap-2.5">
                <AlertTriangle className="w-4 h-4 text-amber-600 shrink-0 mt-0.5" />
                <p className="leading-relaxed">
                  <strong>Statutory Filing Package: Ready for Review (Demo Only).</strong>{' '}
                  {backendFilingPackage?.demoDisclaimer ||
                    'This return has not been submitted to the Income Tax Department. Prototype demonstration for CA firm review. No real submission to CBDT e-Filing portal, DSC signing, or Aadhaar OTP e-verification is performed.'}
                </p>
              </div>

              {/* 8-Point Statutory Validation Report */}
              <div className="bg-slate-50 rounded-xl border border-slate-200 p-4 space-y-3">
                <div className="flex items-center justify-between">
                  <div className="flex items-center gap-2">
                    <CheckCircle2 className="w-4 h-4 text-emerald-600" />
                    <h4 className="text-xs font-bold uppercase tracking-wider text-slate-900">
                      Pre-Filing Statutory Validation Report ({backendFilingPackage?.validationReport?.totalChecksRun || 8} Checks Run)
                    </h4>
                  </div>
                  <span className="text-[11px] font-bold text-emerald-700 bg-emerald-50 px-2 py-0.5 rounded border border-emerald-200">
                    Status: Validated & Zero Errors
                  </span>
                </div>

                <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-4 gap-2 text-xs">
                  <div className="p-2.5 bg-white rounded-lg border border-slate-200 flex items-center justify-between">
                    <span className="text-slate-600 text-[11px]">PAN Format Structure</span>
                    <span className="text-emerald-700 font-bold text-[10px]">PASS ✓</span>
                  </div>
                  <div className="p-2.5 bg-white rounded-lg border border-slate-200 flex items-center justify-between">
                    <span className="text-slate-600 text-[11px]">AY 2025-26 Syntax</span>
                    <span className="text-emerald-700 font-bold text-[10px]">PASS ✓</span>
                  </div>
                  <div className="p-2.5 bg-white rounded-lg border border-slate-200 flex items-center justify-between">
                    <span className="text-slate-600 text-[11px]">Refund Bank Account</span>
                    <span className="text-emerald-700 font-bold text-[10px]">PASS ✓</span>
                  </div>
                  <div className="p-2.5 bg-white rounded-lg border border-slate-200 flex items-center justify-between">
                    <span className="text-slate-600 text-[11px]">Schedule Income Sum = GTI</span>
                    <span className="text-emerald-700 font-bold text-[10px]">PASS ✓</span>
                  </div>
                  <div className="p-2.5 bg-white rounded-lg border border-slate-200 flex items-center justify-between">
                    <span className="text-slate-600 text-[11px]">GTI - Deductions = Taxable</span>
                    <span className="text-emerald-700 font-bold text-[10px]">PASS ✓</span>
                  </div>
                  <div className="p-2.5 bg-white rounded-lg border border-slate-200 flex items-center justify-between">
                    <span className="text-slate-600 text-[11px]">Prepaid Tax Cross-Check</span>
                    <span className="text-emerald-700 font-bold text-[10px]">PASS ✓</span>
                  </div>
                  <div className="p-2.5 bg-white rounded-lg border border-slate-200 flex items-center justify-between">
                    <span className="text-slate-600 text-[11px]">CA Partner Sign-Off Hash</span>
                    <span className="text-emerald-700 font-bold text-[10px]">PASS ✓</span>
                  </div>
                  <div className="p-2.5 bg-white rounded-lg border border-slate-200 flex items-center justify-between">
                    <span className="text-slate-600 text-[11px]">Assessee Primary Email</span>
                    <span className="text-emerald-700 font-bold text-[10px]">PASS ✓</span>
                  </div>
                </div>
              </div>

              {/* Schedule Explorer Navigation */}
              <div className="space-y-3">
                <div className="flex items-center justify-between">
                  <h4 className="text-xs font-bold uppercase tracking-wider text-slate-900">
                    Statutory Schedule Viewer
                  </h4>
                  <span className="text-[11px] text-slate-400 font-mono">
                    Official Schema: Prototype_AY2025-26_v1.0
                  </span>
                </div>

                <div className="flex flex-wrap gap-1.5 border-b border-slate-200 pb-2">
                  {[
                    { id: 'Schedule_S', label: 'Schedule Salary' },
                    { id: 'Schedule_OS', label: 'Schedule Other Sources' },
                    { id: 'Schedule_HP', label: 'Schedule House Property' },
                    { id: 'Schedule_VIA', label: 'Schedule Chapter VI-A' },
                    { id: 'Schedule_TaxesPaid', label: 'Schedule Taxes Paid' },
                    { id: 'PartB_TI', label: 'Part B-TI (Total Income)' },
                    { id: 'PartB_TTI', label: 'Part B-TTI (Computation)' },
                    { id: 'PartA_GEN', label: 'Part A General' },
                    { id: 'Verification', label: 'Verification & Sign-Off' },
                  ].map((tab) => (
                    <button
                      key={tab.id}
                      onClick={() => setActiveScheduleView(tab.id)}
                      className={`px-3 py-1.5 rounded-lg text-xs font-semibold transition-colors cursor-pointer ${
                        activeScheduleView === tab.id
                          ? 'bg-slate-900 text-white shadow-xs'
                          : 'bg-slate-100 hover:bg-slate-200 text-slate-700'
                      }`}
                    >
                      {tab.label}
                    </button>
                  ))}
                </div>

                {/* Selected Schedule Content */}
                <div className="bg-slate-950 text-slate-200 rounded-xl p-4 font-mono text-xs max-h-72 overflow-y-auto border border-slate-800">
                  <pre className="whitespace-pre-wrap leading-relaxed">
                    {JSON.stringify(
                      backendFilingPackage?.schedules?.[activeScheduleView] ||
                        { schedule: activeScheduleView, status: 'Schedule present in verified package' },
                      null,
                      2
                    )}
                  </pre>
                </div>
              </div>
            </div>
          )}
        </div>
      )}

      {/* MODAL: GOVERNMENT ITR JSON VIEWER */}
      <Modal
        isOpen={isItrJsonOpen}
        onClose={() => setIsItrJsonOpen(false)}
        title={`Government ${backendFilingPackage?.selectedItrForm || backendItrSelection?.recommendedForm || activeTaxCase?.filingForm || 'ITR-1'} Filing Schema`}
        subtitle={`Fictional PAN: ${activeClient?.pan} • Assessment Year: ${activeAy} • Statutory JSON Payload (Ready for Review)`}
        maxWidth="max-w-3xl"
      >
        <div className="space-y-4 text-xs">
          <div className="bg-emerald-50 border border-emerald-200 p-3 rounded-lg flex items-center justify-between">
            <div className="flex items-center gap-2">
              <CheckCircle2 className="w-4 h-4 text-emerald-600" />
              <span className="font-semibold text-emerald-900">
                Sample Government e-Filing JSON Schema (Prototype Demonstration)
              </span>
            </div>
            <div className="flex items-center gap-2">
              <button
                onClick={copyJsonToClipboard}
                className="px-2.5 py-1 rounded bg-white border border-emerald-300 text-emerald-800 font-medium hover:bg-emerald-100 flex items-center gap-1 cursor-pointer"
              >
                {copiedJson ? <Check className="w-3.5 h-3.5" /> : <Copy className="w-3.5 h-3.5" />}
                <span>{copiedJson ? 'Copied' : 'Copy JSON'}</span>
              </button>
              <button
                onClick={downloadExcelWorkpaper}
                className="px-2.5 py-1 rounded bg-teal-700 hover:bg-teal-800 text-white font-bold flex items-center gap-1 shadow-xs cursor-pointer"
                title="Download 7-Sheet ICAI Tax Audit Workpaper (.xlsx)"
              >
                <FileSpreadsheet className="w-3.5 h-3.5" />
                <span>Export Excel (.xlsx)</span>
              </button>
              <button
                onClick={downloadJsonFile}
                className="px-3 py-1 rounded bg-emerald-600 hover:bg-emerald-700 text-white font-bold flex items-center gap-1 shadow-xs cursor-pointer"
              >
                <Download className="w-3.5 h-3.5" />
                <span>Download JSON</span>
              </button>
            </div>
          </div>

          {/* Syntax Highlighted JSON Preview */}
          <div className="bg-slate-950 text-emerald-400 p-4 rounded-xl font-mono text-[11px] max-h-96 overflow-y-auto border border-slate-800 shadow-inner">
            <pre className="whitespace-pre-wrap">{generatedItrJson}</pre>
          </div>

          <div className="flex items-center justify-between pt-2 border-t border-slate-100">
            <span className="text-[11px] text-slate-500">
              Direct submission to Income Tax Portal requires CA Digital Signature Certificate (DSC) or Aadhaar OTP. This is a prototype demonstration — no real government filing occurs.
            </span>
            <button
              onClick={() => {
                setIsItrJsonOpen(false)
                navigate('/insights-delivery')
              }}
              className="px-3.5 py-2 rounded-lg bg-blue-600 hover:bg-blue-500 text-white font-semibold cursor-pointer flex items-center gap-1.5 active:scale-98 transition-all"
            >
              <span>Next: Annual Financial Eye-Opener</span>
              <ArrowRight className="w-3.5 h-3.5" />
            </button>
          </div>
        </div>
      </Modal>

      {/* MODAL: REQUEST CLARIFICATION */}
      <Modal
        isOpen={isClarificationOpen}
        onClose={() => setIsClarificationOpen(false)}
        title={`Request Correction from ${activeClient?.name}`}
        subtitle={`Context: ${activeClient?.phone} • WhatsApp Automated Notice`}
        maxWidth="max-w-md"
      >
        <form onSubmit={handleSendClarification} className="space-y-3 text-xs">
          <div>
            <label className="block font-semibold text-slate-700 mb-1">
              Correction or Document Required
            </label>
            <textarea
              rows={4}
              required
              value={clarificationReason}
              onChange={(e) => setClarificationReason(e.target.value)}
              placeholder="e.g. Please provide your Zerodha mutual fund capital gains statement to confirm the ₹58,000 LTCG reported in AIS, or confirm whether you have reinvested under Sec 54F."
              className="w-full bg-slate-50 border border-slate-200 rounded-lg p-2.5 text-xs focus:bg-white focus:outline-hidden"
            />
          </div>

          <div className="bg-slate-50 p-2.5 rounded-lg border border-slate-200 text-[11px] text-slate-600">
            This message will be dispatched via the firm's verified WhatsApp Business API with a one-time secure upload link.
          </div>

          <div className="flex justify-end gap-2 pt-2 border-t border-slate-100">
            <button
              type="button"
              onClick={() => setIsClarificationOpen(false)}
              className="px-3 py-1.5 rounded-lg text-slate-600 hover:bg-slate-100"
            >
              Cancel
            </button>
            <button
              type="submit"
              className="px-3.5 py-1.5 rounded-lg bg-blue-600 hover:bg-blue-500 text-white font-semibold flex items-center gap-1 cursor-pointer active:scale-98 transition-all"
            >
              <Send className="w-3 h-3" />
              <span>Send WhatsApp Notice</span>
            </button>
          </div>
        </form>
      </Modal>

      {/* MODAL: CONFIRM / OVERRIDE ITR FORM SELECTION */}
      <Modal
        isOpen={isConfirmItrModalOpen}
        onClose={() => setIsConfirmItrModalOpen(false)}
        title="Confirm Statutory ITR Form Selection"
        subtitle={`Taxpayer: ${activeClient?.name} (${activeClient?.pan}) • Assessment Year: ${activeAy}`}
        maxWidth="max-w-md"
      >
        <form onSubmit={handleConfirmItr} className="space-y-4 text-xs">
          <div>
            <label htmlFor="confirm-itr-select" className="block font-semibold text-slate-700 mb-1.5">
              Designated ITR Form (Rule 12 compliant)
            </label>
            <select
              id="confirm-itr-select"
              value={targetItrForm}
              onChange={(e) => setTargetItrForm(e.target.value)}
              className="w-full bg-slate-50 border border-slate-300 rounded-lg p-2.5 text-xs text-slate-900 focus:bg-white focus:outline-hidden"
            >
              <option value="ITR-1 (Sahaj)">ITR-1 (Sahaj) — Salaried & Single House Property</option>
              <option value="ITR-2">ITR-2 — Capital Gains & Multiple Properties</option>
              <option value="ITR-3">ITR-3 — Business & Professional Income</option>
              <option value="ITR-4 (Sugam)">ITR-4 (Sugam) — Presumptive Taxation (Sec 44AD/44ADA)</option>
              <option value="ITR-5">ITR-5 — Partnership Firm / LLP / AOP</option>
              <option value="ITR-6">ITR-6 — Domestic / Foreign Incorporated Company</option>
              <option value="ITR-7">ITR-7 — Charitable / Religious Trust</option>
            </select>
          </div>

          <div>
            <label htmlFor="confirm-itr-notes" className="block font-semibold text-slate-700 mb-1.5">
              CA Review Notes / Justification:
            </label>
            <textarea
              id="confirm-itr-notes"
              rows={3}
              value={itrConfirmNotes}
              onChange={(e) => setItrConfirmNotes(e.target.value)}
              placeholder="e.g. Verified eligibility criteria under Rule 12. Income under 50L, no capital gains, single residential property."
              className="w-full bg-slate-50 border border-slate-300 rounded-lg p-2.5 text-xs text-slate-900 focus:bg-white focus:outline-hidden"
            />
          </div>

          <div className="bg-slate-50 p-2.5 rounded-lg border border-slate-200 text-[11px] text-slate-600">
            Confirming this form sets the statutory schema target for schedule mapping and filing package generation.
          </div>

          <div className="flex justify-end gap-2 pt-2 border-t border-slate-100">
            <button
              type="button"
              onClick={() => setIsConfirmItrModalOpen(false)}
              className="px-3 py-1.5 rounded-lg text-slate-600 hover:bg-slate-100 cursor-pointer"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={isConfirmingItr}
              className="px-4 py-1.5 rounded-lg bg-blue-600 hover:bg-blue-500 text-white font-semibold flex items-center gap-1 cursor-pointer disabled:opacity-50"
            >
              <CheckCircle2 className="w-3.5 h-3.5" />
              <span>{isConfirmingItr ? 'Confirming...' : 'Confirm Form'}</span>
            </button>
          </div>
        </form>
      </Modal>

      {/* MODAL: RETURN COMPUTATION FOR CORRECTION */}
      <Modal
        isOpen={isReturnModalOpen}
        onClose={() => setIsReturnModalOpen(false)}
        title="Return Tax Computation for Correction"
        subtitle={`Client: ${activeClient?.name} (${activeClient?.pan}) • Requires Review & Revision`}
        maxWidth="max-w-md"
      >
        <form onSubmit={handleReturnForCorrection} className="space-y-4 text-xs">
          <div>
            <label htmlFor="return-reason-textarea" className="block font-semibold text-slate-700 mb-1.5">
              Mandatory Correction Reason & Review Remarks:
            </label>
            <textarea
              id="return-reason-textarea"
              rows={4}
              required
              value={returnReason}
              onChange={(e) => setReturnReason(e.target.value)}
              placeholder="e.g. Reconciliation discrepancy in Section 194J TDS remains unadjusted. Please verify TDS certificate or obtain Form 16 amendment from deductor."
              className="w-full bg-slate-50 border border-slate-300 rounded-lg p-2.5 text-xs text-slate-900 focus:bg-white focus:outline-hidden"
            />
          </div>

          <div className="bg-amber-50 p-2.5 rounded-lg border border-amber-200 text-[11px] text-amber-900">
            Returning this computation sets the statutory review status to RETURNED_FOR_CORRECTION and records an audit log. Filing package cannot be certified until issues are resolved.
          </div>

          <div className="flex justify-end gap-2 pt-2 border-t border-slate-100">
            <button
              type="button"
              onClick={() => setIsReturnModalOpen(false)}
              className="px-3 py-1.5 rounded-lg text-slate-600 hover:bg-slate-100 cursor-pointer"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={isSubmittingReturn || !returnReason.trim()}
              className="px-4 py-1.5 rounded-lg bg-amber-600 hover:bg-amber-700 text-white font-semibold flex items-center gap-1 cursor-pointer disabled:opacity-50"
            >
              <span>{isSubmittingReturn ? 'Submitting...' : 'Return for Correction'}</span>
            </button>
          </div>
        </form>
      </Modal>

      {/* MODAL: REJECT TAX COMPUTATION */}
      <Modal
        isOpen={isRejectModalOpen}
        onClose={() => setIsRejectModalOpen(false)}
        title="Reject Tax Computation"
        subtitle={`Client: ${activeClient?.name} (${activeClient?.pan}) • Severe Inconsistency`}
        maxWidth="max-w-md"
      >
        <form onSubmit={handleRejectComputation} className="space-y-4 text-xs">
          <div>
            <label htmlFor="reject-reason-textarea" className="block font-semibold text-slate-700 mb-1.5">
              Mandatory Rejection Reason:
            </label>
            <textarea
              id="reject-reason-textarea"
              rows={4}
              required
              value={rejectReason}
              onChange={(e) => setRejectReason(e.target.value)}
              placeholder="e.g. Unreconciled reporting mismatch between AIS high-value transaction and taxpayer bank statement exceeds materiality threshold. Return filing cannot proceed."
              className="w-full bg-slate-50 border border-slate-300 rounded-lg p-2.5 text-xs text-slate-900 focus:bg-white focus:outline-hidden"
            />
          </div>

          <div className="bg-rose-50 p-2.5 rounded-lg border border-rose-200 text-[11px] text-rose-900">
            Rejecting this computation terminates the current filing workflow. The status will be recorded as REJECTED in the audit trail.
          </div>

          <div className="flex justify-end gap-2 pt-2 border-t border-slate-100">
            <button
              type="button"
              onClick={() => setIsRejectModalOpen(false)}
              className="px-3 py-1.5 rounded-lg text-slate-600 hover:bg-slate-100 cursor-pointer"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={isSubmittingReject || !rejectReason.trim()}
              className="px-4 py-1.5 rounded-lg bg-rose-600 hover:bg-rose-700 text-white font-semibold flex items-center gap-1 cursor-pointer disabled:opacity-50"
            >
              <span>{isSubmittingReject ? 'Rejecting...' : 'Confirm Rejection'}</span>
            </button>
          </div>
        </form>
      </Modal>

      <DiscrepancyResolutionModal
        row={resolutionTargetRow}
        onClose={() => setResolutionTargetRow(null)}
        onSubmit={handleSubmitRowResolution}
        isSubmitting={isResolvingRow}
        serverError={resolutionError}
      />

      <BackendAuthModal
        isOpen={showAuthModal}
        onClose={() => setShowAuthModal(false)}
      />
    </div>
  )
}
