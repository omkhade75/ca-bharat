import React, { useState, useEffect } from 'react'
import { useNavigate } from 'react-router-dom'
import apiClient from '../../../services/apiClient'
import {
  Sparkles,
  Calendar,
  Download,
  AlertCircle,
  Clock,
  ShieldCheck,
  Send,
  Copy,
  Check,
  PhoneCall,
  CheckCircle2,
  Info,
  Upload
} from 'lucide-react'
import {
  ResponsiveContainer,
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  Legend,
  PieChart,
  Pie,
  Cell
} from 'recharts'
import { useApp } from '../../../context/AppContext'
import { useTheme } from '../../../context/ThemeContext'
import { formatINR, formatDate, maskPAN } from '../../../utils/formatters'
import Modal from '../../common/Modal'
import { triggerBlobDownload } from '../../../utils/downloadHelper'
import {
  deriveClientFinancialSnapshot,
  generateYoYData,
  generateAllocationData,
  generateClientWealthInsights,
  generateAdvanceTaxSchedule,
  generateClientCommsDrafts,
} from '../../../utils/insightsHelper'

export default function InsightsDeliveryModule() {
  const navigate = useNavigate()
  const { isDark, chartTokens } = useTheme()
  const {
    activeClient,
    activeTaxCase,
    activeClientDocs,
    backendTaxComparison,
    backendReconciliation,
    recordReportGenerated,
    auditLogs,
    firmDetails,
    activeAy,
    authSession,
  } = useApp()

  const [activeTab, setActiveTab] = useState('EYE_OPENER') // 'EYE_OPENER', 'GOLD_ADVISORY', 'COMMS', 'AUDIT'
  const [isReportModalOpen, setIsReportModalOpen] = useState(false)
  const [isConsultationModalOpen, setIsConsultationModalOpen] = useState(false)
  const [copiedCommsId, setCopiedCommsId] = useState(null)
  const [selectedCommsTemplate, setSelectedCommsTemplate] = useState('MISSING_DOCS')
  const [backendInsights, setBackendInsights] = useState(null)
  const [loadingInsights, setLoadingInsights] = useState(false)
  const [downloadingInsightsPdf, setDownloadingInsightsPdf] = useState(false)
  const [insightsDownloadError, setInsightsDownloadError] = useState(null)

  const activeCaseIdForApi = activeTaxCase?.caseId || activeTaxCase?.id || null

  useEffect(() => {
    let mounted = true
    async function loadAgentInsights() {
      if (!authSession?.access_token || !activeClient?.id) {
        if (mounted) setBackendInsights(null)
        return
      }
      setLoadingInsights(true)
      try {
        const res = await apiClient.getClientFinancialInsights(activeClient.id, activeCaseIdForApi)
        if (mounted) setBackendInsights(res)
      } catch {
        if (mounted) setBackendInsights(null)
      } finally {
        if (mounted) setLoadingInsights(false)
      }
    }
    loadAgentInsights()
    return () => {
      mounted = false
    }
  }, [authSession?.access_token, activeClient?.id, activeCaseIdForApi, activeClientDocs?.length, backendTaxComparison, backendReconciliation])

  // Derive client-specific financial snapshot & intelligence strictly from live canonical backend outputs
  const snapshot = deriveClientFinancialSnapshot(
    activeClient,
    activeTaxCase,
    activeClientDocs,
    backendTaxComparison,
    backendReconciliation
  )
  const yoyData = generateYoYData(activeClient, snapshot)
  const allocationData = generateAllocationData(activeClient, snapshot)
  const clientInsights = generateClientWealthInsights(activeClient, activeTaxCase, snapshot)
  const advanceTaxSchedule = generateAdvanceTaxSchedule(activeClient, snapshot)
  const commsDrafts = generateClientCommsDrafts(activeClient, activeTaxCase, snapshot, firmDetails, activeAy)

  const handleCopyComms = (text, key) => {
    navigator.clipboard.writeText(text)
    setCopiedCommsId(key)
    setTimeout(() => setCopiedCommsId(null), 2000)
  }

  const handleDownloadRealInsightsPdf = async () => {
    if (!activeClient?.id) return
    setInsightsDownloadError(null)
    if (!authSession?.access_token) {
      setInsightsDownloadError('Sign in to generate and download the local Annual Financial Insights PDF.')
      return
    }
    setDownloadingInsightsPdf(true)
    try {
      const res = await apiClient.downloadInsightsPdf(activeClient.id, activeCaseIdForApi)
      triggerBlobDownload(res.blob, res.filename || `Annual_Financial_Insights_${activeClient.id}.pdf`)
      recordReportGenerated?.(activeTaxCase?.id || activeTaxCase?.caseId)
      setIsReportModalOpen(false)
    } catch (err) {
      setInsightsDownloadError(err?.message || 'Unable to download Annual Financial Insights PDF.')
    } finally {
      setDownloadingInsightsPdf(false)
    }
  }

  const handleDownloadRealInsightsJson = async () => {
    if (!activeClient?.id || !authSession?.access_token) return
    setInsightsDownloadError(null)
    try {
      const res = await apiClient.downloadInsightsJson(activeClient.id, activeCaseIdForApi)
      triggerBlobDownload(res.blob, res.filename || `Annual_Financial_Insights_${activeClient.id}.json`)
    } catch (err) {
      setInsightsDownloadError(err?.message || 'Unable to download Annual Financial Insights JSON.')
    }
  }

  const ltcgUtilizedVal = backendInsights?.capital_gains_harvesting?.ltcg_112a_realized ?? (snapshot?.ltcgUtilized || 0)
  const ltcgHeadroom = Math.max(0, 125000 - ltcgUtilizedVal)
  const ltcgPercentage = Math.min(100, (ltcgUtilizedVal / 125000) * 100)
  const agentExec = backendInsights?.executive_summary || null
  const agentReady = backendInsights?.status === 'READY'
  const deductionHeadroomList = backendInsights?.deduction_headroom || []
  const agentInsightCards = backendInsights?.key_insights || []
  const agentTalkingPoints = backendInsights?.ca_talking_points || []
  const cashEff = backendInsights?.cash_efficiency || null
  const advAdvisory = backendInsights?.advance_tax_advisory || null
  const gstBiz = backendInsights?.gst_and_business_insights || null
  const slabDiag = backendInsights?.tax_slab_diagnostic || null

  if (!activeClient) {
    return (
      <div className="bg-white rounded-xl border border-slate-200 p-12 text-center max-w-lg mx-auto my-12 shadow-xs animate-in fade-in">
        <div className="w-12 h-12 rounded-full bg-slate-100 flex items-center justify-center mx-auto mb-3 text-slate-400">
          <Sparkles className="w-6 h-6" />
        </div>
        <h3 className="text-base font-bold text-slate-900 mb-1">No Active Taxpayer Selected</h3>
        <p className="text-xs text-slate-500 mb-5 leading-relaxed">
          The firm taxpayer directory is currently empty or no taxpayer is selected. Onboard a client in Firm & Client Operations or seed statutory profiles to view Personal Finance Eye-Openers, Advance Tax schedules, and communication drafts.
        </p>
        <button
          onClick={() => navigate('/firm-clients')}
          className="px-4 py-2 rounded-lg bg-blue-600 hover:bg-blue-500 text-white text-xs font-semibold shadow-xs transition-colors cursor-pointer"
        >
          Open Taxpayer Directory
        </button>
      </div>
    )
  }

  return (
    <div className="space-y-6 animate-in fade-in duration-150">
      {/* Module Header */}
      <div className="bg-white p-5 sm:p-6 rounded-2xl border border-[#E2E8F0] shadow-xs flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <div className="flex flex-wrap items-center gap-2">
            <span className="text-[11px] font-bold uppercase tracking-wider text-white bg-[#6366F1] px-2.5 py-0.5 rounded-md">
              Engine 2 · Client Advisory
            </span>
            <span className="text-xs font-semibold px-2 py-0.5 rounded bg-[#F5F7FB] text-[#10243E] border border-[#E2E8F0] font-mono">
              {activeClient?.name} ({maskPAN(activeClient?.pan)})
            </span>
            <h1 className="text-xl sm:text-2xl font-extrabold text-[#10243E] font-display">Financial Intelligence</h1>
          </div>
          <p className="text-xs font-semibold text-[#0D9488] mt-1">
            Go beyond tax filing. Understand the financial story.
          </p>
          <p className="text-xs text-[#64748B] mt-0.5">
            Tax preparation is the start of a longer CA-client relationship: annual summary today, clear roadmap for ongoing guidance.
          </p>
        </div>

        <div className="flex items-center gap-2 flex-wrap">
          {!snapshot.isIncomplete && (
            <span
              data-testid="insights-approval-badge"
              className={`px-3 py-1.5 text-xs font-bold rounded-lg border ${
                snapshot.isCaApproved
                  ? 'bg-emerald-50 text-emerald-800 border-emerald-200'
                  : 'bg-amber-50 text-amber-800 border-amber-200'
              }`}
            >
              {snapshot.isCaApproved ? 'CA-Approved Insights ✓' : 'Draft Insights (Pre-Approval)'}
            </span>
          )}
          <button
            type="button"
            data-testid="insights-open-report-btn"
            onClick={() => {
              if (snapshot.isIncomplete) {
                setInsightsDownloadError(`Documents for ${activeClient?.name} are incomplete. Missing: ${snapshot.missingDocs?.join(', ') || 'Required documents'}.`)
                return
              }
              setIsReportModalOpen(true)
            }}
            disabled={snapshot.isIncomplete}
            className={`px-3.5 py-2 text-xs font-bold rounded-lg flex items-center gap-1.5 shadow-xs transition-all ${
              snapshot.isIncomplete
                ? 'bg-slate-200 text-slate-400 cursor-not-allowed'
                : 'bg-blue-600 hover:bg-blue-500 text-white cursor-pointer active:scale-98'
            }`}
            title={snapshot.isIncomplete ? `Intake incomplete for ${activeClient?.name}` : 'Preview & Download Annual Financial Insights'}
          >
            <Download className="w-4 h-4" />
            <span>Annual Insights Report</span>
          </button>
        </div>
      </div>

      {/* Subtle Prototype Advisory Note */}
      {insightsDownloadError && (
        <div role="alert" className="text-rose-700 bg-rose-50 border border-rose-200 rounded-xl px-4 py-2.5 text-xs">
          {insightsDownloadError}
        </div>
      )}
      <div className="cb-card px-4 py-2.5 flex items-center gap-2.5 text-[11px] text-[var(--cb-text-secondary)]">
        <AlertCircle className="w-3.5 h-3.5 text-[var(--cb-text-muted)] shrink-0" />
        <p className="leading-relaxed">
          Figures shown here are based on the client&apos;s verified records for CA review and client discussion.
        </p>
      </div>

      {/* Tabs */}
      <div className="flex items-center gap-2 border-b border-slate-200 overflow-x-auto no-scrollbar">
        <button
          onClick={() => setActiveTab('EYE_OPENER')}
          className={`pb-3 px-3 text-xs font-semibold border-b-2 transition-colors cursor-pointer flex items-center gap-2 whitespace-nowrap shrink-0 ${
            activeTab === 'EYE_OPENER'
              ? 'border-blue-600 text-blue-700'
              : 'border-transparent text-slate-500 hover:text-slate-800'
          }`}
        >
          <Sparkles className="w-4 h-4 text-amber-500 shrink-0" />
          <span>Annual Financial Eye-Opener (Silver Tier)</span>
        </button>

        <button
          onClick={() => setActiveTab('GOLD_ADVISORY')}
          className={`pb-3 px-3 text-xs font-semibold border-b-2 transition-colors cursor-pointer flex items-center gap-2 whitespace-nowrap shrink-0 ${
            activeTab === 'GOLD_ADVISORY'
              ? 'border-blue-600 text-blue-700'
              : 'border-transparent text-slate-500 hover:text-slate-800'
          }`}
        >
          <Calendar className="w-4 h-4 shrink-0" />
          <span>Gold Monthly Advisory (Advance Tax & Harvesting)</span>
        </button>

        <button
          onClick={() => setActiveTab('COMMS')}
          className={`pb-3 px-3 text-xs font-semibold border-b-2 transition-colors cursor-pointer flex items-center gap-2 whitespace-nowrap shrink-0 ${
            activeTab === 'COMMS'
              ? 'border-blue-600 text-blue-700'
              : 'border-transparent text-slate-500 hover:text-slate-800'
          }`}
        >
          <Send className="w-4 h-4 shrink-0" />
          <span>Client Communication Drafts</span>
        </button>

        <button
          onClick={() => setActiveTab('AUDIT')}
          className={`pb-3 px-3 text-xs font-semibold border-b-2 transition-colors cursor-pointer flex items-center gap-2 whitespace-nowrap shrink-0 ${
            activeTab === 'AUDIT'
              ? 'border-blue-600 text-blue-700'
              : 'border-transparent text-slate-500 hover:text-slate-800'
          }`}
        >
          <ShieldCheck className="w-4 h-4 shrink-0" />
          <span>Regulatory Audit Trail</span>
        </button>
      </div>

      {/* TAB 1: ANNUAL FINANCIAL EYE-OPENER (ENGINE 2 - SILVER TIER) */}
      {activeTab === 'EYE_OPENER' && (
        <div className="space-y-6">
          {/* Incomplete / Onboarding State Banner when client has insufficient data */}
          {snapshot.isIncomplete ? (
            <div className="bg-white rounded-xl border border-slate-200 p-8 shadow-xs text-center space-y-4">
              <div className="w-12 h-12 rounded-full bg-amber-50 border border-amber-200 text-amber-600 flex items-center justify-center mx-auto">
                <Clock className="w-6 h-6" />
              </div>
              <div className="max-w-md mx-auto">
                <h3 className="text-base font-bold text-slate-900">
                  Financial Eye-Opener Pending Document Intake
                </h3>
                <p className="text-xs text-slate-600 mt-1 leading-relaxed">
                  Tax records for <span className="font-semibold text-slate-800">{activeClient?.name}</span> ({activeClient?.pan}) are currently in onboarding or awaiting intake verification. Upload Form 16, Form 26AS, or AIS statements to generate the visual financial snapshot and wealth insights.
                </p>
              </div>

              {snapshot.missingDocs && snapshot.missingDocs.length > 0 && (
                <div className="bg-amber-50/80 border border-amber-200 rounded-lg p-3 text-left max-w-md mx-auto text-xs">
                  <p className="font-bold text-amber-900 mb-1.5 flex items-center gap-1.5">
                    <AlertCircle className="w-3.5 h-3.5 text-amber-700 shrink-0" />
                    Missing Required Intake Documents ({snapshot.missingDocs.length}):
                  </p>
                  <ul className="list-disc pl-5 space-y-1 text-amber-800">
                    {snapshot.missingDocs.map((doc, idx) => (
                      <li key={idx} className="font-medium">{doc}</li>
                    ))}
                  </ul>
                </div>
              )}

              <div className="pt-2 flex items-center justify-center gap-3">
                <button
                  onClick={() => navigate('/document-intelligence')}
                  className="px-4 py-2 text-xs font-semibold rounded-lg bg-teal-600 hover:bg-teal-700 text-white transition-colors flex items-center gap-1.5 shadow-xs cursor-pointer"
                >
                  <Upload className="w-4 h-4" />
                  <span>Go to Document Vault</span>
                </button>
                <button
                  onClick={() => setActiveTab('COMMS')}
                  className="px-3.5 py-2 text-xs font-medium rounded-lg bg-slate-100 hover:bg-slate-200 text-slate-700 transition-colors cursor-pointer"
                >
                  <span>Draft Intake WhatsApp</span>
                </button>
              </div>
            </div>
          ) : (
            <>
              {/* Executive Scorecard strictly tailored to Customer Profile (Book Profit separated from Taxable Income) */}
              <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-4 gap-3 sm:gap-4">
                <div className="bg-white p-4.5 rounded-xl border border-slate-200 shadow-xs">
                  <span className="text-[11px] font-semibold text-slate-500 uppercase tracking-wider block">
                    {snapshot.grossRevenue > 0
                      ? 'Gross Business Turnover'
                      : snapshot.customerSegment === 'FREELANCER_STUDENT'
                      ? 'Gross Professional Receipts & Income'
                      : 'Gross Total Income'}
                  </span>
                  <div className="text-2xl font-bold text-[#142B4A] mt-1 font-mono tabular-nums">
                    {formatINR(snapshot.grossIncome)}
                  </div>
                  <p className="text-[11px] text-slate-600 mt-1">
                    {snapshot.bookProfit !== null ? (
                      <>
                        Book Profit (PBT): <strong className="text-slate-900">{formatINR(snapshot.bookProfit)}</strong>
                        {!snapshot.isCorporatePreview && (
                          <> • Taxable GTI: <strong className="text-slate-900">{formatINR(snapshot.grossTotalIncome)}</strong></>
                        )}
                      </>
                    ) : snapshot.customerSegment === 'FREELANCER_STUDENT' ? (
                      <>
                        Receipts: <strong>{formatINR(snapshot.profReceipts)}</strong> • Bank Interest: <strong>{formatINR(snapshot.savingsInterest)}</strong>
                      </>
                    ) : (
                      <>GTI across active heads ({snapshot.selectedItrForm})</>
                    )}
                  </p>
                </div>

                <div className="bg-white p-4.5 rounded-xl border border-slate-200 shadow-xs">
                  <span className="text-[11px] font-semibold text-slate-500 uppercase tracking-wider block">
                    {snapshot.isCorporatePreview ? 'Corporate Tax (Preview)' : 'Tax Liability & Prepaid Credits'}
                  </span>
                  <div className="text-2xl font-bold text-[#142B4A] mt-1 font-mono tabular-nums">
                    {snapshot.isCorporatePreview
                      ? 'Pending CA'
                      : snapshot.taxLiability !== null
                      ? formatINR(snapshot.taxLiability)
                      : 'Pending'}
                  </div>
                  <p className="text-[11px] text-slate-600 mt-1">
                    Prepaid Credits: {formatINR(snapshot.taxPaid)}
                    {snapshot.effectiveTaxRate ? ` • Eff. Rate: ${snapshot.effectiveTaxRate}%` : ''}
                  </p>
                </div>

                <div className="bg-white p-4.5 rounded-xl border border-slate-200 shadow-xs">
                  <span className="text-[11px] font-semibold text-slate-500 uppercase tracking-wider block">
                    Reconciliation &amp; Exclusions
                  </span>
                  <div className={`text-2xl font-bold mt-1 font-mono tabular-nums ${snapshot.openDiscrepanciesCount > 0 ? 'text-[#F59E0B]' : 'text-[#10B981]'}`}>
                    {snapshot.openDiscrepanciesCount} Open / {snapshot.discrepanciesResolvedCount} Resolved
                  </div>
                  <p className="text-[11px] text-slate-600 mt-1">
                    Variance Reviewed: {formatINR(snapshot.missingIncomeIdentified)}
                  </p>
                </div>

                <div className="bg-white p-4.5 rounded-xl border border-slate-200 shadow-xs">
                  <span className="text-[11px] font-semibold text-slate-500 uppercase tracking-wider block">
                    Governance &amp; Status
                  </span>
                  <div className={`text-xl font-bold mt-1 ${snapshot.isCaApproved ? 'text-[#10B981]' : 'text-[#142B4A]'}`}>
                    {snapshot.isCaApproved ? 'CA-Approved ✓' : 'Draft Review'}
                  </div>
                  <p className="text-[11px] text-slate-600 mt-1">
                    {snapshot.selectedItrForm} • {snapshot.recommendedRegime}
                  </p>
                </div>
              </div>

              {/* Calculation Basis Card (Explicit Book Profit vs Taxable Profit & Non-Revenue Distinction) */}
              <div className="bg-[#F5F7FB] rounded-xl p-4 border border-slate-200 text-xs">
                <div className="flex items-center justify-between mb-2">
                  <div className="flex items-center gap-2">
                    <Info className="w-4 h-4 text-[#2563EB]" />
                    <span className="font-bold text-[#142B4A]">Book Profit vs Taxable Profit &amp; Accounting Scope</span>
                  </div>
                  <span className="text-[10px] uppercase font-semibold px-2 py-0.5 rounded bg-white border border-slate-200 text-slate-700">
                    Profile: {snapshot.customerSegment.replace(/_/g, ' ')}
                  </span>
                </div>
                <div className="grid grid-cols-1 md:grid-cols-3 gap-3 text-slate-600 text-[11px] pt-1">
                  <div className="bg-white p-2.5 rounded-lg border border-slate-200">
                    <span className="font-semibold text-slate-800 block mb-0.5">
                      {snapshot.bookProfit !== null ? 'Book Profit (P&L) vs Taxable Profit' : 'Receipts & Income Head Basis'}
                    </span>
                    <span>
                      {snapshot.bookProfit !== null
                        ? `Revenue (${formatINR(snapshot.grossRevenue)}) − Expenses (${formatINR(snapshot.totalExpenses)}) = Book Profit (${formatINR(snapshot.bookProfit)}); ${snapshot.isCorporatePreview ? 'Taxable profit pending Sec 32/MAT CA compute.' : `Taxable PGBP Adopted: ${formatINR(snapshot.taxableProfit)}.`}`
                        : snapshot.customerSegment === 'FREELANCER_STUDENT'
                        ? `Gross Professional Receipts: ${formatINR(snapshot.profReceipts)} (Book Profit N/A — actual ledger/44ADA evaluation applies separately from family transfers).`
                        : `Salary / Other Heads Taxable Base: ${formatINR(snapshot.grossTotalIncome)} per Form 16 & AIS.`}
                    </span>
                  </div>
                  <div className="bg-white p-2.5 rounded-lg border border-slate-200">
                    <span className="font-semibold text-slate-800 block mb-0.5">Tax Position Breakdown</span>
                    <span>
                      {snapshot.isCorporatePreview
                        ? 'Corporate tax calculation awaits statutory CA depreciation & Sec 115BAA/MAT inputs.'
                        : snapshot.refundAmount > 0
                        ? `Prepaid Tax (${formatINR(snapshot.taxPaid)}) exceeds Liability (${formatINR(snapshot.taxLiability ?? 0)}) -> Refund ${formatINR(snapshot.refundAmount)}`
                        : `Net Payable after Credits: ${formatINR(snapshot.taxDueAmount)}`}
                    </span>
                  </div>
                  <div className="bg-white p-2.5 rounded-lg border border-slate-200">
                    <span className="font-semibold text-slate-800 block mb-0.5">Evidence &amp; Non-Income Separation</span>
                    <span>
                      {snapshot.totalFindingsCount} validation finding(s), {snapshot.openDiscrepanciesCount} open reconciliation row(s). Loan receipts &amp; family transfers excluded from income.
                    </span>
                  </div>
                </div>
              </div>

              {/* Deduction Headroom & Tax-Saving Opportunity Tracker (DB-Backed Python Insights Agent) */}
              {(agentReady || !snapshot.isIncomplete) && (
                <div className="bg-white rounded-2xl border border-slate-200 shadow-xs p-5 space-y-4" data-testid="insights-agent-panel">
                  <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
                    <div>
                      <div className="flex items-center gap-2 flex-wrap">
                        <span className="text-[10px] font-bold uppercase tracking-wider px-2 py-0.5 rounded bg-emerald-50 text-emerald-800 border border-emerald-200">
                          {agentReady ? 'Live Local DB Python Insights Agent' : 'Deterministic Insights Engine'}
                        </span>
                        {agentExec && (
                          <span className="text-[10px] font-bold uppercase tracking-wider px-2 py-0.5 rounded bg-blue-50 text-blue-800 border border-blue-200">
                            Compliance Health: {agentExec.compliance_health_score}/100 • Notice Risk: {agentExec.notice_risk_level}
                          </span>
                        )}
                      </div>
                      <h3 className="text-sm font-bold text-[#10243E] mt-1.5 font-display">
                        Tax-Saving Headroom, Cash Efficiency &amp; Advisory Opportunities
                      </h3>
                      <p className="text-xs text-slate-500">
                        Computed directly from {activeClient?.name}&apos;s local database documents, reconciliation flags, and tax computations.
                      </p>
                    </div>
                    {loadingInsights && (
                      <span className="text-[11px] font-semibold text-blue-600">Refreshing DB Insights...</span>
                    )}
                  </div>

                  {deductionHeadroomList.length > 0 && (
                    <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-3">
                      {deductionHeadroomList.map((dh) => {
                        const usedPct = dh.limit > 0 ? Math.min(100, Math.round((dh.utilized / dh.limit) * 100)) : 0
                        return (
                          <div key={dh.section} className="p-3.5 rounded-xl border border-slate-200 bg-slate-50/70 space-y-2">
                            <div className="flex items-center justify-between gap-2">
                              <span className="text-xs font-bold text-slate-900">{dh.section}</span>
                              <span className="text-[10px] font-semibold px-1.5 py-0.5 rounded bg-white border border-slate-200 text-slate-600">
                                {dh.regime_applicability}
                              </span>
                            </div>
                            <p className="text-[11px] text-slate-600 leading-snug">{dh.title}</p>
                            <div className="w-full h-2 bg-slate-200 rounded-full overflow-hidden">
                              <div className="h-2 bg-emerald-600 rounded-full transition-all" style={{ width: `${usedPct}%` }} />
                            </div>
                            <div className="flex items-center justify-between text-[11px]">
                              <span className="text-slate-600">
                                Used: <strong className="font-mono text-slate-900">{formatINR(dh.utilized)}</strong> / {formatINR(dh.limit)}
                              </span>
                              {dh.potential_tax_saved > 0 ? (
                                <span className="font-bold text-emerald-700 font-mono">
                                  Save {formatINR(dh.potential_tax_saved)}
                                </span>
                              ) : (
                                <span className="font-semibold text-slate-500">Maxed ✓</span>
                              )}
                            </div>
                          </div>
                        )
                      })}
                    </div>
                  )}

                  {agentInsightCards.length > 0 && (
                    <div className="grid grid-cols-1 md:grid-cols-2 gap-3 pt-1">
                      {agentInsightCards.map((card) => (
                        <div key={card.id} className="p-3.5 rounded-xl border border-slate-200 bg-white space-y-1.5">
                          <div className="flex items-center justify-between gap-2">
                            <span className="text-[10px] font-bold uppercase tracking-wider text-blue-700 bg-blue-50 px-2 py-0.5 rounded border border-blue-200">
                              {card.category}
                            </span>
                            {card.impact_inr > 0 && (
                              <span className="text-xs font-bold font-mono text-emerald-700">
                                Impact: {formatINR(card.impact_inr)}
                              </span>
                            )}
                          </div>
                          <h4 className="text-xs font-bold text-slate-900">{card.title}</h4>
                          <p className="text-[11px] text-slate-600 leading-relaxed">{card.summary}</p>
                          <p className="text-[11px] font-semibold text-teal-700 pt-1">
                            CA Action: {card.action_for_ca}
                          </p>
                        </div>
                      ))}
                    </div>
                  )}

                  {(cashEff?.potential_extra_annual_yield > 0 || agentTalkingPoints.length > 0) && (
                    <div className="grid grid-cols-1 lg:grid-cols-2 gap-3 pt-1">
                      {cashEff?.potential_extra_annual_yield > 0 && (
                        <div className="p-3.5 rounded-xl border border-amber-200 bg-amber-50/50 text-xs space-y-1">
                          <span className="font-bold text-amber-900 block">Idle Cash &amp; Bank Yield Diagnostic</span>
                          <p className="text-[11px] text-amber-900/90 leading-relaxed">{cashEff.recommendation}</p>
                        </div>
                      )}
                      {agentTalkingPoints.length > 0 && (
                        <div className="p-3.5 rounded-xl border border-slate-200 bg-slate-50 text-xs space-y-1.5">
                          <span className="font-bold text-slate-900 block">Client Discussion Script (CA Talking Points)</span>
                          <ul className="list-disc pl-4 space-y-1 text-[11px] text-slate-700">
                            {agentTalkingPoints.map((pt, idx) => (
                              <li key={idx}>{pt}</li>
                            ))}
                          </ul>
                        </div>
                      )}
                    </div>
                  )}

                  {/* Shopkeeper / Business GST, ITC & Digital UPI (6% vs 8% Sec 44AD) Diagnostic */}
                  {gstBiz?.has_gst_or_business_data && (
                    <div className="rounded-xl border border-indigo-200 bg-indigo-50/40 p-4 space-y-3" data-testid="insights-gst-biz-panel">
                      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
                        <div>
                          <span className="text-[10px] font-bold uppercase tracking-wider text-indigo-800 bg-indigo-100 px-2 py-0.5 rounded border border-indigo-200">
                            Shopkeeper &amp; MSME GST / Sec 44AD Intelligence
                          </span>
                          <h4 className="text-xs font-bold text-slate-900 mt-1">
                            Classified GST Bills, Input Tax Credit Shield &amp; Digital Split ({gstBiz.classified_bills_count} Document(s))
                          </h4>
                        </div>
                        {gstBiz.sec_40a3_cash_alerts_count > 0 && (
                          <span className="text-[11px] font-bold px-2.5 py-1 rounded-lg bg-rose-50 text-rose-700 border border-rose-200">
                            Sec 40A(3) Cash Alert: {gstBiz.sec_40a3_cash_alerts_count} Bill(s) ({formatINR(gstBiz.sec_40a3_cash_flagged_amount)})
                          </span>
                        )}
                      </div>
                      <div className="grid grid-cols-2 sm:grid-cols-4 gap-2.5 text-xs">
                        <div className="p-2.5 rounded-lg bg-white border border-slate-200">
                          <span className="text-[10px] text-slate-500 block">Outward Sales (Taxable)</span>
                          <span className="font-bold font-mono text-slate-900">{formatINR(gstBiz.outward_sales_taxable)}</span>
                        </div>
                        <div className="p-2.5 rounded-lg bg-white border border-slate-200">
                          <span className="text-[10px] text-slate-500 block">Purchases &amp; Expenses</span>
                          <span className="font-bold font-mono text-slate-900">{formatINR(gstBiz.inward_purchases_taxable + gstBiz.expense_bills_taxable)}</span>
                        </div>
                        <div className="p-2.5 rounded-lg bg-white border border-emerald-200">
                          <span className="text-[10px] text-emerald-700 block">Eligible ITC Shield</span>
                          <span className="font-bold font-mono text-emerald-700">{formatINR(gstBiz.eligible_itc_total)}</span>
                        </div>
                        <div className="p-2.5 rounded-lg bg-white border border-slate-200">
                          <span className="text-[10px] text-slate-500 block">UPI / Digital Receipt Share</span>
                          <span className="font-bold font-mono text-blue-700">{gstBiz.digital_upi_pct}%</span>
                        </div>
                      </div>
                    </div>
                  )}

                  {/* Income Composition Mix & Marginal vs Effective Tax Diagnostic */}
                  {slabDiag && (
                    <div className="rounded-xl border border-slate-200 bg-slate-50/70 p-4 space-y-2.5">
                      <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
                        <span className="font-bold text-slate-900">Income Composition &amp; Tax Rate Efficiency</span>
                        <span className="text-[11px] font-semibold text-slate-600">
                          Marginal Slab: <strong className="text-slate-900">{slabDiag.marginal_slab_rate_pct}%</strong> • Effective Rate: <strong className="text-emerald-700">{slabDiag.effective_tax_rate_pct}%</strong>
                        </span>
                      </div>
                      <div className="grid grid-cols-2 sm:grid-cols-4 gap-2 text-[11px]">
                        {(slabDiag.income_mix || []).map((row) => (
                          <div key={row.head} className="bg-white rounded-lg border border-slate-200 px-3 py-2">
                            <div className="flex items-center justify-between gap-1 text-slate-500">
                              <span className="truncate">{row.head}</span>
                              <span className="font-mono font-bold text-slate-800">{row.share_pct}%</span>
                            </div>
                            <span className="font-mono font-bold text-slate-900 block mt-0.5">{formatINR(row.amount)}</span>
                          </div>
                        ))}
                      </div>
                    </div>
                  )}

                  {/* Advance Tax Schedule Quick Cards */}
                  {advAdvisory?.schedule?.length > 0 && (
                    <div className="rounded-xl border border-slate-200 bg-white p-4 space-y-2.5">
                      <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
                        <span className="font-bold text-slate-900">Quarterly Advance Tax Calendar (Sec 208 / 234B / 234C)</span>
                        <span className={`text-[10px] font-bold px-2 py-0.5 rounded border ${advAdvisory.is_applicable ? 'bg-amber-50 text-amber-800 border-amber-200' : 'bg-emerald-50 text-emerald-700 border-emerald-200'}`}>
                          {advAdvisory.is_applicable ? `Est. Non-TDS Tax: ${formatINR(advAdvisory.estimated_non_tds_tax)}` : 'TDS Covered (Below ₹10,000)'}
                        </span>
                      </div>
                      <div className="grid grid-cols-2 sm:grid-cols-4 gap-2 text-[11px]">
                        {advAdvisory.schedule.map((q) => (
                          <div key={q.installment} className="p-2.5 rounded-lg bg-slate-50 border border-slate-200">
                            <span className="text-[10px] font-semibold text-slate-500 block">{q.installment} ({q.pct}%)</span>
                            <span className="font-mono font-bold text-slate-900 mt-0.5 block">{formatINR(q.cumulative_due)}</span>
                          </div>
                        ))}
                      </div>
                    </div>
                  )}
                </div>
              )}

              {/* 3 Real CA Action Insights */}
              <div className="bg-[#10243E] dark:bg-gradient-to-b dark:from-[#211F1B] dark:to-[#151412] text-white p-6 rounded-2xl border border-[#17375B] dark:border-[#36332D] shadow-sm dark:shadow-[inset_0_1px_0_rgba(255,250,240,0.12),0_10px_28px_rgba(0,0,0,0.55)] space-y-4">
                <div className="flex items-center justify-between">
                  <div>
                    <div className="flex items-center gap-2 flex-wrap">
                      <span className="text-[10px] font-bold uppercase tracking-wider text-teal-200 bg-[#0D9488]/25 px-2 py-0.5 rounded border border-[#0D9488]/40">
                        Rule-Verified CA Intelligence
                      </span>
                      <span className="text-[10px] font-bold uppercase tracking-wider text-amber-200 bg-amber-500/20 px-2 py-0.5 rounded border border-amber-400/35">
                        Reviewed Financial Data • Subject to CA Review
                      </span>
                    </div>
                    <h3 className="text-base font-bold text-white mt-1.5 font-display">
                      Key Findings &amp; Return Readiness Insights for {activeClient?.name}
                    </h3>
                  </div>
                  <span className="text-xs text-slate-300 hidden sm:inline">
                    Derived from {activeClientDocs?.length || 0} Vault Document(s)
                  </span>
                </div>

                <div className="grid grid-cols-1 md:grid-cols-3 gap-4 pt-2">
                  {clientInsights.map((insight) => (
                    <div
                      key={insight.id}
                      className="bg-[#17375B]/80 dark:bg-[#1E1C18] rounded-xl p-4 border border-[#2B4C7E] dark:border-[#3A3730] dark:shadow-[inset_0_1px_0_rgba(255,250,240,0.08)] flex flex-col justify-between"
                    >
                      <div>
                        <div className="flex items-center justify-between gap-2 mb-2">
                          <div className="flex items-center gap-2">
                            <span className={`w-2 h-2 rounded-full ${insight.dotColor}`} />
                            <h4 className="text-xs font-bold text-white">{insight.title}</h4>
                          </div>
                        </div>
                        <span className="text-[9px] uppercase font-semibold px-1.5 py-0.2 rounded bg-[#10243E] dark:bg-[#0E0D0C] text-[#2DD4BF] border border-[#2B4C7E] dark:border-[#3A3730] mb-2 inline-block">
                          {insight.badge}
                        </span>
                        <p className="text-xs text-slate-200 dark:text-[#EAE6DC] leading-relaxed mt-1">
                          {insight.narrative}
                        </p>

                        {/* Separate Breakout for Idle Cash if present */}
                        {insight.breakout && (
                          <div className="mt-3 pt-2.5 border-t border-slate-700/80 dark:border-[#302D27] grid grid-cols-3 gap-1.5 text-[10px] text-center">
                            <div className="bg-slate-900/60 dark:bg-[#11100E] p-1.5 rounded border border-slate-700/60 dark:border-[#302D27]">
                              <span className="text-slate-400 dark:text-[#B6B0A4] block text-[9px]">Assumed Rate</span>
                              <span className="font-semibold text-slate-200 dark:text-white">{insight.breakout.assumedRate}</span>
                            </div>
                            <div className="bg-slate-900/60 dark:bg-[#11100E] p-1.5 rounded border border-slate-700/60 dark:border-[#302D27]">
                              <span className="text-slate-400 dark:text-[#B6B0A4] block text-[9px]">Est. Balance</span>
                              <span className="font-semibold text-amber-300">{insight.breakout.estimatedBalance}</span>
                            </div>
                            <div className="bg-slate-900/60 dark:bg-[#11100E] p-1.5 rounded border border-slate-700/60 dark:border-[#302D27]">
                              <span className="text-slate-400 dark:text-[#B6B0A4] block text-[9px]">Hypo. Gain</span>
                              <span className="font-semibold text-emerald-400">{insight.breakout.hypotheticalGain}</span>
                            </div>
                          </div>
                        )}
                      </div>

                      <div className="mt-4 pt-3 border-t border-slate-700 text-[11px] text-teal-400 font-semibold">
                        {insight.action}
                      </div>
                    </div>
                  ))}
                </div>
              </div>

              {/* Visual Analytics: Income vs Deductions and Allocation */}
              <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
                {/* Year-over-Year Growth Chart */}
                <div className="bg-white p-5 rounded-xl border border-slate-200 shadow-xs">
                  <div className="flex items-center justify-between mb-4">
                    <div>
                      <h3 className="text-sm font-bold text-slate-900">
                        Extracted Income, Profit &amp; Tax Breakdown — {activeClient?.name}
                      </h3>
                      <p className="text-xs text-slate-500">Real canonical streams, prepaid tax credits &amp; tax liability ({activeAy})</p>
                    </div>
                  </div>
                  <div className="h-64 w-full">
                    <ResponsiveContainer width="100%" height="100%">
                      <BarChart data={yoyData} margin={{ top: 10, right: 10, left: -10, bottom: 0 }}>
                        <CartesianGrid strokeDasharray="3 3" stroke={chartTokens.grid} vertical={false} />
                        <XAxis
                          dataKey="year"
                          tick={{ fontSize: 11, fill: chartTokens.axis }}
                          axisLine={{ stroke: chartTokens.grid }}
                          tickLine={{ stroke: chartTokens.grid }}
                        />
                        <YAxis
                          tickFormatter={(val) => `₹${(val / 100000).toFixed(1)}L`}
                          tick={{ fontSize: 11, fill: chartTokens.axis }}
                          axisLine={{ stroke: chartTokens.grid }}
                          tickLine={{ stroke: chartTokens.grid }}
                        />
                        <Tooltip
                          formatter={(val) => formatINR(val)}
                          contentStyle={{
                            backgroundColor: chartTokens.tooltipBg,
                            borderColor: chartTokens.tooltipBorder,
                            color: chartTokens.tooltipText,
                            borderRadius: '8px',
                            fontSize: '11px',
                          }}
                          itemStyle={{ color: chartTokens.tooltipText }}
                          labelStyle={{ color: chartTokens.tooltipText, fontWeight: 700 }}
                        />
                        <Legend wrapperStyle={{ fontSize: '11px', color: chartTokens.legendText }} />
                        <Bar dataKey="income" name="Income / Revenue / Profit" fill={chartTokens.secondary} radius={[4, 4, 0, 0]} />
                        <Bar dataKey="savings" name="Credits / Deductions" fill={chartTokens.primary} radius={[4, 4, 0, 0]} />
                        <Bar dataKey="tax" name="Tax Liability" fill={isDark ? chartTokens.indigo : chartTokens.navy} radius={[4, 4, 0, 0]} />
                      </BarChart>
                    </ResponsiveContainer>
                  </div>
                </div>

                {/* Income Allocation Pie Chart */}
                <div className="bg-white p-5 rounded-xl border border-slate-200 shadow-xs">
                  <div className="flex items-center justify-between mb-4">
                    <div>
                      <h3 className="text-sm font-bold text-slate-900">
                        Head-Wise Composition — {activeClient?.name} ({formatINR(snapshot.grossIncome)})
                      </h3>
                      <p className="text-xs text-slate-500">Breakdown by extracted statutory income head</p>
                    </div>
                  </div>
                  <div className="h-64 w-full flex items-center justify-center">
                    <ResponsiveContainer width="100%" height="100%">
                      <PieChart>
                        <Pie
                          data={allocationData}
                          cx="50%"
                          cy="50%"
                          innerRadius={55}
                          outerRadius={85}
                          paddingAngle={3}
                          dataKey="value"
                        >
                          {allocationData.map((entry, index) => (
                            <Cell
                              key={`cell-${index}`}
                              fill={isDark && entry.color === '#0f2b46' ? chartTokens.primary : entry.color}
                            />
                          ))}
                        </Pie>
                        <Tooltip
                          formatter={(val) => formatINR(val)}
                          contentStyle={{
                            backgroundColor: chartTokens.tooltipBg,
                            borderColor: chartTokens.tooltipBorder,
                            color: chartTokens.tooltipText,
                            borderRadius: '8px',
                            fontSize: '11px',
                          }}
                          itemStyle={{ color: chartTokens.tooltipText }}
                          labelStyle={{ color: chartTokens.tooltipText, fontWeight: 700 }}
                        />
                        <Legend wrapperStyle={{ fontSize: '11px', color: chartTokens.legendText }} />
                      </PieChart>
                    </ResponsiveContainer>
                  </div>
                </div>
              </div>

              {/* Advisory Vision Tiers: Silver (Live) | Gold & Platinum (Future Roadmap) */}
              <div className="cb-card p-5 space-y-3" data-testid="insights-vision-tiers">
                <div className="flex items-center justify-between gap-2">
                  <div>
                    <h3 className="text-sm font-bold text-[#10243E] font-display">
                      CA-Client Financial Intelligence Tiers
                    </h3>
                    <p className="text-xs text-[#64748B]">
                      Tax filing establishes the verified financial baseline for ongoing practice value
                    </p>
                  </div>
                </div>
                <div className="grid grid-cols-1 md:grid-cols-3 gap-3 text-xs">
                  <div className="p-4 rounded-xl border border-emerald-200 bg-emerald-50/40 space-y-1.5">
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-bold text-[#10243E]">SILVER · Annual Financial Eye-Opener</span>
                      <span className="text-[10px] font-bold px-2 py-0.5 rounded bg-emerald-100 text-emerald-800 border border-emerald-200">
                        Active
                      </span>
                    </div>
                    <p className="text-[11px] text-[#172B45] leading-relaxed">
                      Derived directly from reconciled tax records: income composition, book vs taxable profit, and effective tax rate.
                    </p>
                  </div>

                  <div className="p-4 rounded-xl border border-amber-200 bg-amber-50/40 space-y-1.5">
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-bold text-[#10243E]">GOLD · Monthly Financial Insights</span>
                      <span className="text-[10px] font-bold px-2 py-0.5 rounded bg-amber-100 text-amber-900 border border-amber-200">
                        Future Roadmap
                      </span>
                    </div>
                    <p className="text-[11px] text-[#64748B] leading-relaxed">
                      Planned monthly cash-flow tracking and quarterly advance tax review cadence with the practice team.
                    </p>
                  </div>

                  <div className="p-4 rounded-xl border border-indigo-200 bg-indigo-50/40 space-y-1.5">
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-bold text-[#10243E]">PLATINUM · Connected Wealth Guidance</span>
                      <span className="text-[10px] font-bold px-2 py-0.5 rounded bg-indigo-100 text-[#6366F1] border border-indigo-200">
                        Future Roadmap
                      </span>
                    </div>
                    <p className="text-[11px] text-[#64748B] leading-relaxed">
                      Planned holistic wealth reporting, strictly subject to compliant regulatory and SEBI RIA advisory arrangements.
                    </p>
                  </div>
                </div>
              </div>
            </>
          )}
        </div>
      )}

      {/* TAB 2: GOLD MONTHLY ADVISORY PORTAL */}
      {activeTab === 'GOLD_ADVISORY' && (
        <div className="space-y-6">
          {snapshot.isIncomplete ? (
            <div className="bg-white rounded-xl border border-slate-200 p-8 shadow-xs text-center space-y-4">
              <div className="w-12 h-12 rounded-full bg-amber-50 border border-amber-200 text-amber-600 flex items-center justify-center mx-auto">
                <Clock className="w-6 h-6" />
              </div>
              <div className="max-w-md mx-auto">
                <h3 className="text-base font-bold text-slate-900">
                  Gold Advisory Pending Document Intake
                </h3>
                <p className="text-xs text-slate-600 mt-1 leading-relaxed">
                  Advance tax compliance calendars and capital gains harvesting models for <span className="font-semibold text-slate-800">{activeClient?.name}</span> require verified income records. Please complete document intake and reconciliation before accessing monthly advisory modules.
                </p>
              </div>

              {snapshot.missingDocs && snapshot.missingDocs.length > 0 && (
                <div className="bg-amber-50/80 border border-amber-200 rounded-lg p-3 text-left max-w-md mx-auto text-xs">
                  <p className="font-bold text-amber-900 mb-1.5 flex items-center gap-1.5">
                    <AlertCircle className="w-3.5 h-3.5 text-amber-700 shrink-0" />
                    Missing Required Intake Documents ({snapshot.missingDocs.length}):
                  </p>
                  <ul className="list-disc pl-5 space-y-1 text-amber-800">
                    {snapshot.missingDocs.map((doc, idx) => (
                      <li key={idx} className="font-medium">{doc}</li>
                    ))}
                  </ul>
                </div>
              )}

              <div className="pt-2 flex items-center justify-center gap-3">
                <button
                  onClick={() => navigate('/document-intelligence')}
                  className="px-4 py-2 text-xs font-semibold rounded-lg bg-teal-600 hover:bg-teal-700 text-white transition-colors flex items-center gap-1.5 shadow-xs cursor-pointer"
                >
                  <Upload className="w-4 h-4" />
                  <span>Go to Document Vault</span>
                </button>
              </div>
            </div>
          ) : (
            <>
              {/* Gold Advisory Banner */}
              <div className="bg-gradient-to-r from-amber-500/10 via-amber-500/5 to-slate-50 border border-amber-300 rounded-xl p-5 flex flex-col md:flex-row md:items-center justify-between gap-4">
                <div>
                  <span className="text-[10px] font-bold uppercase tracking-wider text-amber-900 bg-amber-100 px-2 py-0.5 rounded border border-amber-300">
                    Gold Monthly Advisory • Active Context: {activeClient?.name}
                  </span>
                  <h3 className="text-base font-bold text-slate-900 mt-1">
                    Ongoing Tax Planning & Advance Tax Monitoring
                  </h3>
                  <p className="text-xs text-slate-600 mt-0.5 max-w-2xl">
                    CAs eliminate the July burnout by managing client cash flow and advance tax quarterly. Taxpayers avoid surprise interest penalties under Section 234B and 234C.
                  </p>
                </div>

                <button
                  onClick={() => setIsConsultationModalOpen(true)}
                  className="px-4 py-2 text-xs font-bold rounded-lg bg-amber-600 hover:bg-amber-700 text-white transition-colors flex items-center gap-1.5 shrink-0 shadow-xs cursor-pointer"
                >
                  <PhoneCall className="w-3.5 h-3.5" />
                  <span>Schedule CA Quarterly Call</span>
                </button>
              </div>

              {/* Advance Tax Progress Calendar */}
              <div className="bg-white rounded-xl border border-slate-200 shadow-xs p-5">
                <div className="flex items-center justify-between mb-4">
                  <div>
                    <h3 className="text-sm font-bold text-slate-900">
                      Advance Tax Compliance Calendar — {activeClient?.name} ({activeAy})
                    </h3>
                    <p className="text-xs text-slate-500">Mandatory quarterly tax deposits under Sections 208-211</p>
                  </div>
                  <span className="text-xs font-semibold px-2 py-0.5 rounded bg-emerald-100 text-emerald-800">
                    Compliance Verified by CA
                  </span>
                </div>

                <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3.5">
                  {advanceTaxSchedule.map((item, idx) => (
                    <div
                      key={idx}
                      className={`p-4 rounded-xl border flex flex-col justify-between ${
                        item.status === 'PAID'
                          ? 'border-emerald-200 bg-emerald-50/40'
                          : item.status === 'EXEMPT'
                          ? 'border-blue-200 bg-blue-50/40'
                          : 'border-slate-200 bg-white'
                      }`}
                    >
                      <div>
                        <div className="flex items-center justify-between mb-2">
                          <span className="text-xs font-bold text-slate-900">{item.quarter}</span>
                          <span
                            className={`text-[10px] font-bold px-1.5 py-0.2 rounded ${
                              item.status === 'PAID'
                                ? 'bg-emerald-100 text-emerald-800'
                                : item.status === 'EXEMPT'
                                ? 'bg-blue-100 text-blue-800'
                                : 'bg-amber-100 text-amber-800'
                            }`}
                          >
                            {item.status}
                          </span>
                        </div>
                        <span className="text-lg font-bold text-slate-900 font-mono">
                          {formatINR(item.targetAmount)}
                        </span>
                        <p className="text-[11px] text-slate-500 mt-0.5">Cumulative target: {item.percentage}</p>
                      </div>

                      <div className="mt-3 pt-3 border-t border-slate-200/60 text-[11px] text-slate-500 flex items-center justify-between">
                        <span>Due: {item.dueDate}</span>
                        {item.status === 'PAID' && <CheckCircle2 className="w-3.5 h-3.5 text-emerald-600" />}
                      </div>
                    </div>
                  ))}
                </div>
              </div>

              {/* March LTCG Tax-Loss Harvesting Widget */}
              <div className="bg-white rounded-xl border border-slate-200 shadow-xs p-5">
                <div className="flex items-center justify-between mb-3">
                  <div>
                    <h3 className="text-sm font-bold text-slate-900">
                      March LTCG Tax Harvesting Advisor (Sec 112A) — {activeClient?.name}
                    </h3>
                    <p className="text-xs text-slate-500">
                      Utilize the annual ₹1.25 Lakhs tax-free equity capital gain exemption before March 31
                    </p>
                  </div>
                  <span className="text-xs font-bold text-teal-700 font-mono">
                    {formatINR(snapshot.ltcgUtilized)} / ₹1,25,000 Utilized
                  </span>
                </div>

                {/* Progress bar */}
                <div className="w-full bg-slate-100 rounded-full h-3 mb-3 overflow-hidden">
                  <div className="bg-teal-600 h-3 rounded-full transition-all" style={{ width: `${ltcgPercentage}%` }} />
                </div>

                <div className="p-3.5 bg-teal-50/80 rounded-xl border border-teal-200 text-xs text-teal-900 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
                  <div>
                    <span className="font-bold">1-Click Harvesting Recommendation:</span>
                    <p className="text-teal-800 mt-0.5">
                      {activeClient?.name} has <b>{formatINR(ltcgHeadroom)} remaining</b> of tax-free headroom under Section 112A. Selling and repurchasing up to {formatINR(ltcgHeadroom)} of appreciated mutual funds before March 31 permanently resets the acquisition cost basis at <b>0% tax</b>. (Subject to STT and brokerage).
                    </p>
                  </div>
                  <button
                    onClick={() => alert(`Harvesting trade instructions dispatched to ${activeClient?.name}'s WhatsApp.`)}
                    className="px-3 py-1.5 rounded-lg bg-teal-600 hover:bg-teal-700 text-white font-semibold shrink-0 cursor-pointer text-xs"
                  >
                    Send Advice to Client
                  </button>
                </div>
              </div>
            </>
          )}
        </div>
      )}

      {/* TAB 3: CLIENT COMMUNICATION DRAFTS */}
      {activeTab === 'COMMS' && (
        <div className="space-y-4">
          <div className="flex items-center gap-2 border-b border-slate-200 pb-3">
            <button
              onClick={() => setSelectedCommsTemplate('MISSING_DOCS')}
              className={`px-3 py-1.5 rounded-lg text-xs font-semibold cursor-pointer ${
                selectedCommsTemplate === 'MISSING_DOCS'
                  ? 'bg-teal-600 text-white'
                  : 'bg-slate-100 text-slate-700 hover:bg-slate-200'
              }`}
            >
              Missing Docs Request
            </button>
            <button
              onClick={() => setSelectedCommsTemplate('DISCREPANCY_ALERT')}
              className={`px-3 py-1.5 rounded-lg text-xs font-semibold cursor-pointer ${
                selectedCommsTemplate === 'DISCREPANCY_ALERT'
                  ? 'bg-teal-600 text-white'
                  : 'bg-slate-100 text-slate-700 hover:bg-slate-200'
              }`}
            >
              AIS Discrepancy Notice
            </button>
            <button
              onClick={() => setSelectedCommsTemplate('FILING_READY')}
              className={`px-3 py-1.5 rounded-lg text-xs font-semibold cursor-pointer ${
                selectedCommsTemplate === 'FILING_READY'
                  ? 'bg-teal-600 text-white'
                  : 'bg-slate-100 text-slate-700 hover:bg-slate-200'
              }`}
            >
              Filing Approved & Refund Notice
            </button>
          </div>

          <div className="bg-white rounded-xl border border-slate-200 p-5 shadow-xs space-y-4 text-xs">
            <div className="flex items-center justify-between border-b pb-3">
              <div>
                <h4 className="text-sm font-bold text-slate-900">
                  {commsDrafts[selectedCommsTemplate].title}
                </h4>
                <p className="text-slate-500 text-[11px]">
                  Channel: {commsDrafts[selectedCommsTemplate].channel} • Recipient: {commsDrafts[selectedCommsTemplate].recipient}
                </p>
              </div>

              <div className="flex items-center gap-2">
                <button
                  onClick={() => handleCopyComms(commsDrafts[selectedCommsTemplate].message, selectedCommsTemplate)}
                  className="px-3 py-1.5 rounded-lg bg-slate-100 hover:bg-slate-200 text-slate-700 font-semibold flex items-center gap-1.5 cursor-pointer"
                >
                  {copiedCommsId === selectedCommsTemplate ? <Check className="w-3.5 h-3.5 text-emerald-600" /> : <Copy className="w-3.5 h-3.5" />}
                  <span>{copiedCommsId === selectedCommsTemplate ? 'Copied' : 'Copy Text'}</span>
                </button>
                <button
                  onClick={() => alert(`Simulated message dispatched to ${activeClient?.name} via verified business channel.`)}
                  className="px-3.5 py-1.5 rounded-lg bg-emerald-600 hover:bg-emerald-700 text-white font-bold flex items-center gap-1.5 cursor-pointer shadow-xs"
                >
                  <Send className="w-3.5 h-3.5" />
                  <span>Send via WhatsApp</span>
                </button>
              </div>
            </div>

            <div className="bg-slate-50 p-4 rounded-xl font-mono text-[11.5px] border border-slate-200 text-slate-800 whitespace-pre-wrap leading-relaxed shadow-inner">
              {commsDrafts[selectedCommsTemplate].message}
            </div>
          </div>
        </div>
      )}

      {/* TAB 4: AUDIT TRAIL LOG */}
      {activeTab === 'AUDIT' && (
        <div className="bg-white rounded-xl border border-slate-200 shadow-xs overflow-hidden">
          <div className="p-4 border-b border-slate-100 flex items-center justify-between bg-slate-50/50">
            <div>
              <h3 className="text-sm font-bold text-slate-900">Tamper-Proof Audit & Monitoring Log</h3>
              <p className="text-xs text-slate-500">Every view, edit, override, and CA sign-off logged with IP hash</p>
            </div>
            <span className="text-xs font-semibold px-2 py-0.5 rounded bg-slate-100 text-slate-700">
              {auditLogs.length} Events Logged
            </span>
          </div>

          <div className="divide-y divide-slate-100 text-xs">
            {auditLogs.map((log) => (
              <div key={log.id} className="p-4 hover:bg-slate-50 transition-colors">
                <div className="flex items-center justify-between mb-1">
                  <div className="flex items-center gap-2">
                    <span className="font-bold text-slate-900">{log.actor}</span>
                    <span className="px-2 py-0.2 rounded bg-slate-100 text-slate-600 text-[10px] font-mono">
                      {log.action}
                    </span>
                    <span className="text-slate-500">({log.clientName})</span>
                  </div>
                  <span className="text-[11px] text-slate-400 font-mono">
                    {formatDate(log.timestamp, true)}
                  </span>
                </div>
                <p className="text-slate-700 mt-1 leading-relaxed">{log.details}</p>
                <div className="mt-1 text-[10px] text-slate-400 font-mono">
                  IP: {log.ipAddress} • Category: {log.category}
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* MODAL: 2-PAGE VISUAL FINANCIAL EYE-OPENER REPORT PREVIEW */}
      <Modal
        isOpen={isReportModalOpen}
        onClose={() => setIsReportModalOpen(false)}
        title={`Annual Financial Eye-Opener Report — ${activeClient?.name}`}
        subtitle={`Fictional Taxpayer: ${activeClient?.name} (${maskPAN(activeClient?.pan)}) • ${firmDetails.firmName} • Sample Report`}
        maxWidth="max-w-4xl"
      >
        <div className="cb-preserve-light space-y-6 text-xs print:p-0 relative p-2 rounded-xl">
          {/* Calm Prototype Watermark */}
          <div className="bg-slate-50 border border-slate-200 rounded-lg px-3 py-2 text-center text-slate-600 font-semibold uppercase tracking-wider text-[10.5px] flex items-center justify-center gap-2">
            <AlertCircle className="w-3.5 h-3.5 text-slate-500" />
            <span>Prototype Summary • Prepared for CA Review</span>
          </div>

          {/* Page 1: Executive Tax & Earnings Summary */}
          <div className="border border-slate-300 rounded-xl p-6 bg-white shadow-xs space-y-4">
            <div className="flex items-center justify-between border-b pb-4">
              <div>
                <h3 className="font-bold text-slate-900 text-base">{firmDetails.firmName}</h3>
                <p className="text-slate-500 text-[11px]">FRN: {firmDetails.registrationNo} • Chartered Accountants</p>
              </div>
              <div className="text-right">
                <span className="text-[10px] font-bold uppercase tracking-wider text-amber-900 bg-amber-50 px-2.5 py-0.5 rounded border border-amber-200 block">
                  ANNUAL FINANCIAL EYE-OPENER
                </span>
                <span className="text-xs font-semibold text-slate-700">{activeAy}</span>
              </div>
            </div>

            <div className="bg-slate-50 p-4 rounded-lg border border-slate-200 grid grid-cols-2 sm:grid-cols-4 gap-4">
              <div>
                <span className="text-[10px] text-slate-500 uppercase font-semibold">Taxpayer Name</span>
                <p className="font-bold text-slate-900 text-sm">{activeClient?.name}</p>
              </div>
              <div>
                <span className="text-[10px] text-slate-500 uppercase font-semibold">PAN (Masked)</span>
                <p className="font-mono font-bold text-slate-900 text-sm">{activeClient?.pan}</p>
              </div>
              <div>
                <span className="text-[10px] text-slate-500 uppercase font-semibold">Gross Annual Earnings</span>
                <p className="font-mono font-bold text-slate-900 text-sm">{formatINR(snapshot.grossIncome)}</p>
              </div>
              <div>
                <span className="text-[10px] text-slate-500 uppercase font-semibold">
                  {snapshot.isCorporatePreview
                    ? 'Corporate Tax Status'
                    : snapshot.refundAmount > 0
                    ? 'Verified Refund'
                    : snapshot.taxDueAmount > 0
                    ? 'Net Tax Payable'
                    : 'Net Tax Balance'}
                </span>
                <p
                  className={`font-mono font-bold text-sm ${
                    snapshot.isCorporatePreview
                      ? 'text-amber-700'
                      : snapshot.refundAmount > 0
                      ? 'text-emerald-700'
                      : snapshot.taxDueAmount > 0
                      ? 'text-rose-700'
                      : 'text-slate-900'
                  }`}
                >
                  {snapshot.isCorporatePreview
                    ? 'Pending CA Adj.'
                    : formatINR(
                        snapshot.refundAmount > 0
                          ? snapshot.refundAmount
                          : snapshot.taxDueAmount
                      )}
                </p>
              </div>
            </div>

            {/* Financial & Reconciliation Indicators */}
            <div className="grid grid-cols-3 gap-3 text-center">
              <div className="p-3 bg-slate-50 rounded-lg border border-slate-200">
                <span className="text-slate-500 text-[10px] uppercase font-semibold block">Effective Tax Rate</span>
                <span className="text-base font-bold text-teal-700 font-mono">
                  {snapshot.isCorporatePreview
                    ? 'Pending'
                    : snapshot.effectiveTaxRate !== null
                    ? `${snapshot.effectiveTaxRate}%`
                    : '0.0%'}
                </span>
                <span className="text-[10px] text-slate-400 block mt-0.5">Tax Paid: {formatINR(snapshot.taxPaid)}</span>
              </div>
              <div className="p-3 bg-slate-50 rounded-lg border border-slate-200">
                <span className="text-slate-500 text-[10px] uppercase font-semibold block">Open Discrepancies</span>
                <span className="text-base font-bold text-amber-700 font-mono">{snapshot.openDiscrepanciesCount}</span>
                <span className="text-[10px] text-slate-400 block mt-0.5">
                  Resolved: {snapshot.discrepanciesResolvedCount} • Checks: {snapshot.totalFindingsCount}
                </span>
              </div>
              <div className="p-3 bg-slate-50 rounded-lg border border-slate-200">
                <span className="text-slate-500 text-[10px] uppercase font-semibold block">Reconciled Variances</span>
                <span className="text-base font-bold text-slate-700 font-mono">{formatINR(snapshot.missingIncomeIdentified)}</span>
                <span className="text-[10px] text-slate-400 block mt-0.5">
                  {snapshot.selectedItrForm} • {snapshot.recommendedRegime}
                </span>
              </div>
            </div>

            <div className="border border-slate-200 rounded-lg p-4 space-y-2">
              <h4 className="font-bold text-slate-900">Statutory Tax Computation & Reconciliation Summary</h4>
              <p className="text-slate-600 leading-relaxed text-[11px]">
                {snapshot.isCorporatePreview
                  ? `${activeClient?.name} is evaluated in ITR-6 Preview mode. Revenue (${formatINR(snapshot.grossRevenue)}), expenses (${formatINR(snapshot.totalExpenses)}), and pre-tax profit (${formatINR(snapshot.bookProfit ?? 0)}) come from validated Trial Balance, Bank, and GST sources; corporate tax under Sec 115BAA / MAT 115JB remains pending CA input.`
                  : `Computed under ${snapshot.recommendedRegime} (${snapshot.selectedItrForm}) on validated canonical financial records for ${activeClient?.name}. Total prepaid TDS/advance tax recorded is ${formatINR(snapshot.taxPaid)} against verified tax liability of ${formatINR(snapshot.taxLiability ?? 0)}${
                      snapshot.refundAmount > 0
                        ? `, indicating an estimated refund of ${formatINR(snapshot.refundAmount)}.`
                        : snapshot.taxDueAmount > 0
                        ? `, indicating net tax payable of ${formatINR(snapshot.taxDueAmount)}.`
                        : ', with nil net balance due.'
                    }`}
              </p>
            </div>

            {/* Client Wealth Insights Summary */}
            <div className="border border-slate-200 rounded-lg p-4 space-y-2.5">
              <h4 className="font-bold text-slate-900">Client Wealth Action Points for {activeClient?.name}</h4>
              <div className="space-y-2">
                {clientInsights.map((ins) => (
                  <div key={ins.id} className="bg-slate-50 p-2.5 rounded-lg border border-slate-200 text-[11px]">
                    <span className="font-semibold text-slate-800">{ins.title}</span>
                    <p className="text-slate-600 mt-0.5">{ins.narrative}</p>
                  </div>
                ))}
              </div>
            </div>

            {/* Visible Assumptions Callout */}
            <div className="bg-slate-50 p-3 rounded-lg border border-slate-200 text-[10.5px] text-slate-500 space-y-1">
              <span className="font-semibold text-slate-700 block">Report Basis & Statutory Guardrails:</span>
              <ul className="list-disc pl-4 space-y-0.5">
                {(snapshot.assumptions || []).map((a, idx) => (
                  <li key={idx}>{a}</li>
                ))}
                <li>All tax computations, reconciliations, and regime choices require final sign-off by a licensed Chartered Accountant.</li>
              </ul>
            </div>
          </div>

          <div className="flex items-center justify-between pt-2 border-t border-slate-200">
            <span className="text-[11px] text-slate-500">
              Powered by CA Bharat AI • Certified by CA Rajesh Sharma (Demo Partner • FCA #DEMO049281)
            </span>
            <div className="flex items-center gap-2">
              {authSession?.access_token && (
                <button
                  type="button"
                  data-testid="insights-download-json-btn"
                  onClick={handleDownloadRealInsightsJson}
                  className="px-3.5 py-2 rounded-lg bg-slate-100 hover:bg-slate-200 text-slate-700 font-semibold cursor-pointer"
                >
                  Download JSON
                </button>
              )}
              <button
                type="button"
                data-testid="insights-download-pdf-btn"
                disabled={downloadingInsightsPdf}
                onClick={handleDownloadRealInsightsPdf}
                className="px-4 py-2 rounded-lg bg-teal-600 hover:bg-teal-700 disabled:opacity-60 text-white font-bold cursor-pointer"
              >
                {downloadingInsightsPdf ? 'Generating PDF...' : 'Download PDF'}
              </button>
            </div>
          </div>
          {insightsDownloadError && (
            <div role="alert" className="text-rose-700 bg-rose-50 border border-rose-200 rounded-lg px-3 py-2 text-xs">
              {insightsDownloadError}
            </div>
          )}
        </div>
      </Modal>

      {/* MODAL: SCHEDULE CA CONSULTATION */}
      <Modal
        isOpen={isConsultationModalOpen}
        onClose={() => setIsConsultationModalOpen(false)}
        title={`Schedule Quarterly Tax Review — ${activeClient?.name}`}
        subtitle={`1-on-1 Consultation with CA Rajesh Sharma, FCA (#DEMO049281)`}
        maxWidth="max-w-md"
      >
        <div className="space-y-4 text-xs">
          <div>
            <label className="block font-semibold text-slate-700 mb-1">Taxpayer Profile</label>
            <input
              type="text"
              readOnly
              value={`${activeClient?.name} (${activeClient?.pan})`}
              className="w-full bg-slate-100 border border-slate-200 rounded-lg p-2 text-xs font-semibold text-slate-700"
            />
          </div>
          <div>
            <label className="block font-semibold text-slate-700 mb-1">Select Consultation Date</label>
            <input
              type="date"
              max={new Date(Date.now() + 86400000 - new Date().getTimezoneOffset() * 60000).toISOString().split('T')[0]}
              defaultValue={new Date(Date.now() - new Date().getTimezoneOffset() * 60000).toISOString().split('T')[0]}
              className="w-full bg-slate-50 border border-slate-200 rounded-lg p-2 text-xs"
            />
          </div>
          <div>
            <label className="block font-semibold text-slate-700 mb-1">Preferred Time Slot</label>
            <select className="w-full bg-slate-50 border border-slate-200 rounded-lg p-2 text-xs">
              <option>11:00 AM - 11:15 AM (IST)</option>
              <option>02:30 PM - 02:45 PM (IST)</option>
              <option>05:00 PM - 05:15 PM (IST)</option>
            </select>
          </div>
          <div>
            <label className="block font-semibold text-slate-700 mb-1">Agenda / Discussion Topics</label>
            <textarea
              rows={3}
              defaultValue={`Review Section 80CCD(1B) NPS contribution options and set up auto-sweep FD to avoid idle cash loss for ${activeClient?.name}.`}
              className="w-full bg-slate-50 border border-slate-200 rounded-lg p-2 text-xs"
            />
          </div>
          <div className="flex justify-end gap-2 pt-2 border-t">
            <button
              onClick={() => setIsConsultationModalOpen(false)}
              className="px-3 py-1.5 rounded-lg text-slate-600 hover:bg-slate-100 cursor-pointer"
            >
              Cancel
            </button>
            <button
              onClick={() => {
                alert(`Calendar invite and Google Meet link dispatched to ${activeClient?.email}.`)
                setIsConsultationModalOpen(false)
              }}
              className="px-4 py-1.5 rounded-lg bg-teal-600 text-white font-semibold cursor-pointer"
            >
              Confirm Booking
            </button>
          </div>
        </div>
      </Modal>
    </div>
  )
}
