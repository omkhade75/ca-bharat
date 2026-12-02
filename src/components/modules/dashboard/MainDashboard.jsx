import React, { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import {
  Users,
  FileCheck2,
  Scale,
  ArrowRight,
  AlertTriangle,
  Clock,
  FileText,
  UserPlus,
  ShieldAlert,
  ChevronRight,
  FolderOpen,
  PlayCircle,
  ClipboardCheck,
} from 'lucide-react'
import { ResponsiveContainer, BarChart, Bar, XAxis, YAxis, Tooltip, CartesianGrid } from 'recharts'
import { useApp } from '../../../context/AppContext'
import { useTheme } from '../../../context/ThemeContext'
import { formatDate, maskPAN } from '../../../utils/formatters'
import { WORKFLOW_STATUS_META } from '../../../utils/workflowHelper'
import { TEN_WORKFLOW_STAGES } from '../../../utils/workspaceStages'
import Badge from '../../common/Badge'
import PageHeader from '../../common/PageHeader'

export default function MainDashboard() {
  const navigate = useNavigate()
  const { chartTokens } = useTheme()
  const {
    clients = [],
    activeClient,
    setActiveClientId,
    documents = [],
    taxCases = [],
    activeTaxCase,
    auditLogs = [],
    activeAy,
    firmDetails,
    authSession,
    investorDemoMode,
    operationsQueue,
    setIsGuidedDemoOpen,
    getWorkflowStageForClient,
  } = useApp()

  const [filterStatus, setFilterStatus] = useState('ALL')

  const qSummary = operationsQueue?.summary || null
  const qItems = Array.isArray(operationsQueue?.items) ? operationsQueue.items : []

  // Real backend metrics (never hardcoded demo numbers in firm accounts)
  const totalCustomers = qSummary?.total_customers ?? clients.length
  const activeTaxCasesCount = qSummary?.active_tax_cases ?? taxCases.length
  const docsAwaitingExtractionCount =
    qSummary?.docs_awaiting_extraction ??
    documents.filter((d) =>
      ['UPLOADED', 'PENDING', 'PROCESSING', 'OCR_REVIEW', 'FAILED'].includes(
        String(d.processingStatus || d.status || '').toUpperCase()
      )
    ).length
  const casesWithMissingDocsCount =
    qSummary?.cases_with_missing_docs ?? clients.filter((c) => Number(c.docsUploaded || 0) === 0).length
  const casesWithDiscrepanciesCount =
    qSummary?.cases_with_recon_discrepancies ??
    taxCases.filter(
      (tc) =>
        tc.reconciliationItems?.some((i) => !i.isAccepted && i.status?.includes('MISMATCH')) ||
        clients.find((c) => c.id === tc.clientId)?.discrepancyCount > 0
    ).length
  const casesAwaitingReviewCount =
    qSummary?.awaiting_partner_review ??
    taxCases.filter(
      (tc) =>
        !tc.approval?.isApproved &&
        (tc.status === 'Ready for Review' ||
          (tc.reconciliationItems?.length > 0 &&
            tc.reconciliationItems.every((i) => i.isAccepted || i.status?.startsWith('MATCHED'))))
    ).length
  const casesWithPreparedWorkpapersCount =
    qSummary?.cases_with_prepared_workpapers ??
    taxCases.filter((tc) => tc.approval?.isApproved || documents.some((d) => d.clientId === tc.clientId)).length

  const totalMismatchesCount = qItems.length
    ? qItems.reduce((acc, it) => acc + Number(it.unresolved_recon_count || 0), 0)
    : clients.reduce((acc, c) => acc + (c.discrepancyCount || 0), 0)

  const recentFeed =
    Array.isArray(operationsQueue?.recent_activity) && operationsQueue.recent_activity.length > 0
      ? operationsQueue.recent_activity
      : auditLogs

  const stageChartData = [
    { stage: 'Missing Docs', cases: casesWithMissingDocsCount },
    {
      stage: 'Awaiting Extract',
      cases: qItems.filter((it) => Number(it.documents_pending_extraction || 0) > 0).length,
    },
    { stage: 'Open Recon', cases: casesWithDiscrepanciesCount },
    { stage: 'CA Review', cases: casesAwaitingReviewCount },
    { stage: 'Workpaper Ready', cases: casesWithPreparedWorkpapersCount },
  ]

  const filteredClients = clients.filter((c) => {
    if (filterStatus === 'ALL') return true
    const qRow = qItems.find((it) => it.client_id === c.id)
    const stage = getWorkflowStageForClient ? getWorkflowStageForClient(c) : c.status
    if (filterStatus === 'DISCREPANCIES') {
      return qRow ? qRow.unresolved_recon_count > 0 : stage === 'DISCREPANCIES_FOUND' || c.discrepancyCount > 0
    }
    if (filterStatus === 'READY_FOR_REVIEW') {
      return qRow ? qRow.filing_status === 'READY_FOR_CA_REVIEW' : stage === 'READY_FOR_CA_REVIEW' || c.status === 'Ready for Review'
    }
    if (filterStatus === 'APPROVED') {
      return qRow
        ? ['CA_APPROVED', 'READY_FOR_FILING', 'VERIFIED_ON_TIME', 'VERIFIED_LATE'].includes(qRow.filing_status)
        : stage === 'CA_APPROVED' || stage === 'REPORT_GENERATED' || c.status === 'CA Approved'
    }
    return true
  })

  const actionRequiredRows = qItems.filter(
    (it) =>
      Number(it.unresolved_recon_count || 0) > 0 ||
      it.document_completeness_status === 'REPLACEMENT_OR_REVIEW_REQUIRED' ||
      it.filing_status === 'READY_FOR_CA_REVIEW'
  )

  const openClientWorkspace = (clientId, route = '/document-intelligence?tab=VAULT&stage=2') => {
    setActiveClientId(clientId)
    navigate(route)
  }

  return (
    <div className="space-y-5 animate-in fade-in duration-150">
      <PageHeader
        variant="navy"
        eyebrow={firmDetails?.firmName || authSession?.firm_name || 'Chartered Accountant Firm'}
        meta={
          <span className="text-xs text-slate-300">
            {activeAy} • {investorDemoMode ? 'Investor Demo Sandbox' : 'Live CA Practice Workspace'}
          </span>
        }
        title="Your practice, simplified."
        tagline="Manage customers, automate financial preparation and focus on professional review."
        actions={
          <>
            <button
              type="button"
              data-testid="dashboard-add-customer-btn"
              onClick={() => navigate('/firm-clients?action=add')}
              className="px-4 py-2.5 text-xs font-semibold rounded-lg bg-[#2563EB] hover:bg-blue-500 text-white transition-all flex items-center gap-1.5 shadow-sm cursor-pointer"
            >
              <UserPlus className="w-3.5 h-3.5" />
              <span>Add New Customer</span>
            </button>
            <button
              type="button"
              data-testid="dashboard-existing-customers-btn"
              onClick={() => navigate('/firm-clients?tab=CLIENTS')}
              className="px-4 py-2.5 text-xs font-semibold rounded-lg bg-[#17375B] hover:bg-[#1E436E] text-white transition-all flex items-center gap-1.5 border border-[#2B4C7E] cursor-pointer"
            >
              <FolderOpen className="w-3.5 h-3.5" />
              <span>Existing Customers</span>
            </button>
            <button
              type="button"
              data-testid="dashboard-guided-demo-btn"
              onClick={() => {
                if (setIsGuidedDemoOpen) setIsGuidedDemoOpen(true)
                navigate('/firm-clients?tab=CLIENTS')
              }}
              className="px-3.5 py-2.5 text-xs font-semibold rounded-lg bg-[#6366F1] hover:bg-indigo-500 text-white transition-all flex items-center gap-1.5 cursor-pointer"
            >
              <PlayCircle className="w-3.5 h-3.5" />
              <span>Investor Demo</span>
            </button>
          </>
        }
      />

      {/* 7 Real Backend Practice Metric Cards */}
      <div className="grid grid-cols-2 sm:grid-cols-3 xl:grid-cols-7 gap-3">
        <div data-testid="kpi-total-customers" className="cb-card p-3.5 border-t-2 border-t-[#10243E] dark:border-t-white">
          <div className="flex items-center justify-between text-[#64748B] mb-1.5">
            <span className="text-[10.5px] font-bold uppercase tracking-wider">Total Customers</span>
            <Users className="w-4 h-4 text-[#10243E] dark:text-white" aria-hidden="true" />
          </div>
          <div className="text-2xl font-bold text-[#10243E] cb-num">{totalCustomers}</div>
          <p className="text-[10.5px] text-[#64748B] mt-1">Firm customer directory</p>
        </div>

        <div data-testid="kpi-active-cases" className="cb-card p-3.5 border-t-2 border-t-[#2563EB] dark:border-t-[#60A5FA]">
          <div className="flex items-center justify-between text-[#64748B] mb-1.5">
            <span className="text-[10.5px] font-bold uppercase tracking-wider">Active Tax Cases</span>
            <FileText className="w-4 h-4 text-[#2563EB] dark:text-[#60A5FA]" aria-hidden="true" />
          </div>
          <div className="text-2xl font-bold text-[#10243E] cb-num">{activeTaxCasesCount}</div>
          <p className="text-[10.5px] text-[#64748B] mt-1">{activeAy}</p>
        </div>

        <div data-testid="kpi-docs-awaiting-extraction" className="cb-card p-3.5 border-t-2 border-t-[#6366F1] dark:border-t-[#EAE6DC]">
          <div className="flex items-center justify-between text-[#64748B] mb-1.5">
            <span className="text-[10.5px] font-bold uppercase tracking-wider">Docs Awaiting Ext.</span>
            <Clock className="w-4 h-4 text-[#6366F1] dark:text-[#EAE6DC]" aria-hidden="true" />
          </div>
          <div className="text-2xl font-bold text-[#10243E] cb-num">{docsAwaitingExtractionCount}</div>
          <p className="text-[10.5px] text-[#64748B] mt-1">Pending reader run</p>
        </div>

        <div data-testid="kpi-missing-docs-cases" className="cb-card p-3.5 border-t-2 border-t-[#F59E0B]">
          <div className="flex items-center justify-between text-[#64748B] mb-1.5">
            <span className="text-[10.5px] font-bold uppercase tracking-wider">Missing Docs Cases</span>
            <FileCheck2 className="w-4 h-4 text-[#F59E0B]" aria-hidden="true" />
          </div>
          <div className="text-2xl font-bold text-amber-800 cb-num">{casesWithMissingDocsCount}</div>
          <p className="text-[10.5px] text-[#64748B] mt-1 cb-num">
            {qSummary?.cases_with_no_docs !== undefined
              ? `${qSummary.cases_with_no_docs} none • ${qSummary.cases_with_partial_docs || 0} partial • ${qSummary.cases_requiring_doc_review_or_replacement || 0} review`
              : 'Require source upload'}
          </p>
        </div>

        <div data-testid="kpi-recon-discrepancies" className="cb-card p-3.5 border-t-2 border-t-[#DC2626]">
          <div className="flex items-center justify-between text-[#64748B] mb-1.5">
            <span className="text-[10.5px] font-bold uppercase tracking-wider">Open Review</span>
            <AlertTriangle className="w-4 h-4 text-[#DC2626]" aria-hidden="true" />
          </div>
          <div className="text-2xl font-bold text-[#DC2626] cb-num">{casesWithDiscrepanciesCount}</div>
          <p className="text-[10.5px] text-[#DC2626] font-medium mt-1 cb-num">{totalMismatchesCount} unresolved row(s)</p>
        </div>

        <div data-testid="kpi-awaiting-ca-review" className="cb-card p-3.5 border-t-2 border-t-[#0D9488]">
          <div className="flex items-center justify-between text-[#64748B] mb-1.5">
            <span className="text-[10.5px] font-bold uppercase tracking-wider">Awaiting CA Review</span>
            <Scale className="w-4 h-4 text-[#0D9488]" aria-hidden="true" />
          </div>
          <div className="text-2xl font-bold text-[#0D9488] cb-num">{casesAwaitingReviewCount}</div>
          <p className="text-[10.5px] text-[#64748B] mt-1">Partner sign-off queue</p>
        </div>

        <div data-testid="kpi-prepared-workpapers" className="cb-card p-3.5 border-t-2 border-t-[#10B981]">
          <div className="flex items-center justify-between text-[#64748B] mb-1.5">
            <span className="text-[10.5px] font-bold uppercase tracking-wider">Prepared Workpapers</span>
            <ClipboardCheck className="w-4 h-4 text-[#10B981]" aria-hidden="true" />
          </div>
          <div className="text-2xl font-bold text-emerald-800 cb-num">{casesWithPreparedWorkpapersCount}</div>
          <p className="text-[10.5px] text-emerald-800 mt-1">Excel / PDF compiled</p>
        </div>
      </div>

      {/* Case Workflow Progress + Document Completeness & Pipeline Chart */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-5">
        <div className="lg:col-span-2 cb-card p-5 flex flex-col justify-between space-y-4">
          <div>
            <div className="flex items-center justify-between mb-3 gap-2">
              <div>
                <h2 className="text-sm font-bold text-[#10243E] font-display">10-Stage Customer Filing Workflow</h2>
                <p className="text-xs text-[#64748B]">Jump directly to any workflow stage for the active customer</p>
              </div>
              {activeClient && (
                <span className="text-[11px] font-semibold px-2.5 py-1 rounded-full bg-blue-50 text-[#2563EB] border border-blue-200 truncate">
                  Active: {activeClient.name}
                </span>
              )}
            </div>
            <div className="grid grid-cols-2 sm:grid-cols-5 gap-2">
              {TEN_WORKFLOW_STAGES.map((st) => (
                <button
                  key={st.number}
                  type="button"
                  onClick={() => navigate(st.to)}
                  className="p-2.5 rounded-xl border border-[#E2E8F0] bg-[#F5F7FB] hover:border-[#2563EB] hover:bg-blue-50/40 text-left transition-colors cursor-pointer"
                >
                  <div className="flex items-center justify-between text-[10.5px] font-bold text-[#10243E]">
                    <span>Step {st.number}</span>
                    <ChevronRight className="w-3 h-3 text-[#64748B]" />
                  </div>
                  <div className="text-xs font-semibold text-[#172B45] mt-1 truncate">{st.label}</div>
                </button>
              ))}
            </div>
          </div>

          {activeTaxCase && activeTaxCase.reconciliationItems?.some((i) => !i.isAccepted && i.status?.includes('MISMATCH')) && (
            <div className="bg-amber-50 border border-amber-300 rounded-xl p-3.5 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
              <div className="flex items-start gap-2.5">
                <ShieldAlert className="w-4 h-4 text-[#F59E0B] shrink-0 mt-0.5" />
                <p className="text-xs text-amber-900 font-medium">
                  <strong>{activeClient?.name}:</strong>{' '}
                  {activeTaxCase.reconciliationItems.filter((i) => !i.isAccepted && i.status?.includes('MISMATCH')).length}{' '}
                  reconciliation variance(s) require CA review before ITR sign-off.
                </p>
              </div>
              <button
                type="button"
                onClick={() => navigate('/tax-reconciliation?tab=RECONCILIATION&stage=5')}
                className="px-3.5 py-1.5 text-xs font-semibold rounded-lg bg-[#10243E] hover:bg-[#17375B] text-white shrink-0 flex items-center gap-1 cursor-pointer"
              >
                Review Differences <ArrowRight className="w-3.5 h-3.5" />
              </button>
            </div>
          )}
        </div>

        {/* Genuine Case Readiness Chart + Document Completeness Overview */}
        <div className="cb-card p-5 space-y-3">
          <div>
            <h3 className="text-sm font-bold text-[#10243E] font-display">How Many Cases Are Ready per Stage?</h3>
            <p className="text-xs text-[#64748B]">Live backend counts across active firm cases</p>
          </div>
          {clients.length === 0 ? (
            <div className="h-44 flex flex-col items-center justify-center text-center bg-[#F5F7FB] rounded-xl border border-dashed border-[#E2E8F0] p-4">
              <p className="text-xs font-semibold text-[#10243E]">No active customer cases yet</p>
              <p className="text-[11px] text-[#64748B] mt-1">Add a customer or open the Investor Demo to populate live stage metrics.</p>
            </div>
          ) : (
            <div className="h-44 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={stageChartData} margin={{ top: 8, right: 8, left: -24, bottom: 0 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke={chartTokens.grid} vertical={false} />
                  <XAxis dataKey="stage" tick={{ fontSize: 10, fill: chartTokens.axis }} axisLine={{ stroke: chartTokens.grid }} tickLine={{ stroke: chartTokens.grid }} />
                  <YAxis allowDecimals={false} tick={{ fontSize: 10, fill: chartTokens.axis }} axisLine={{ stroke: chartTokens.grid }} tickLine={{ stroke: chartTokens.grid }} />
                  <Tooltip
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
                  <Bar dataKey="cases" name="Cases" fill={chartTokens.primary} radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          )}
        </div>
      </div>

      {/* Customer Case Work Queue + Action-Required & Recent Activity */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-5">
        <div className="lg:col-span-2 cb-card overflow-hidden flex flex-col">
          <div className="p-4 border-b border-[#E2E8F0] flex flex-col sm:flex-row sm:items-center justify-between gap-3 bg-[#F8FAFC]">
            <div>
              <h3 className="text-sm font-bold text-[#10243E] font-display">Active Customer Cases</h3>
              <p className="text-xs text-[#64748B]">Customer filing readiness for {activeAy}</p>
            </div>

            <div className="flex flex-wrap items-center gap-1 bg-white rounded-lg p-1 border border-[#E2E8F0] text-xs">
              <button
                type="button"
                onClick={() => setFilterStatus('ALL')}
                className={`px-2.5 py-1 rounded-md font-semibold transition-colors cursor-pointer ${
                  filterStatus === 'ALL' ? 'bg-[#10243E] text-white' : 'text-[#64748B] hover:text-[#10243E]'
                }`}
              >
                All ({clients.length})
              </button>
              <button
                type="button"
                onClick={() => setFilterStatus('DISCREPANCIES')}
                className={`px-2.5 py-1 rounded-md font-semibold transition-colors cursor-pointer ${
                  filterStatus === 'DISCREPANCIES' ? 'bg-[#DC2626] text-white' : 'text-[#64748B] hover:text-[#10243E]'
                }`}
              >
                Discrepancies ({casesWithDiscrepanciesCount})
              </button>
              <button
                type="button"
                onClick={() => setFilterStatus('READY_FOR_REVIEW')}
                className={`px-2.5 py-1 rounded-md font-semibold transition-colors cursor-pointer ${
                  filterStatus === 'READY_FOR_REVIEW' ? 'bg-[#6366F1] text-white' : 'text-[#64748B] hover:text-[#10243E]'
                }`}
              >
                CA Review ({casesAwaitingReviewCount})
              </button>
              <button
                type="button"
                onClick={() => setFilterStatus('APPROVED')}
                className={`px-2.5 py-1 rounded-md font-semibold transition-colors cursor-pointer ${
                  filterStatus === 'APPROVED' ? 'bg-[#10B981] text-white' : 'text-[#64748B] hover:text-[#10243E]'
                }`}
              >
                Approved ({casesWithPreparedWorkpapersCount})
              </button>
            </div>
          </div>

          <div className="overflow-x-auto flex-1">
            <table className="w-full text-left border-collapse text-xs">
              <thead>
                <tr className="bg-[#F5F7FB] border-b border-[#E2E8F0] text-[#64748B] font-semibold uppercase text-[10.5px] tracking-wider">
                  <th className="py-2.5 px-4">Customer</th>
                  <th className="py-2.5 px-3">ITR Form</th>
                  <th className="py-2.5 px-3">Document Completeness</th>
                  <th className="py-2.5 px-3">Stage / Next Action</th>
                  <th className="py-2.5 px-4 text-right">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {filteredClients.length === 0 ? (
                  <tr>
                    <td colSpan={5} className="py-12 text-center">
                      <Users className="w-7 h-7 mx-auto mb-2 text-slate-300" />
                      <p className="font-semibold text-[#10243E] text-xs">No Matching Customers</p>
                      <p className="text-[11px] text-[#64748B] mt-0.5">
                        Add a new customer or initialize an Investor Demo scenario to begin.
                      </p>
                    </td>
                  </tr>
                ) : (
                  filteredClients.map((client) => {
                    const isCurrent = client.id === activeClient?.id
                    const qRow = qItems.find((it) => it.client_id === client.id)
                    const stage = getWorkflowStageForClient ? getWorkflowStageForClient(client) : client.status
                    const meta = WORKFLOW_STATUS_META[stage]
                    return (
                      <tr
                        key={client.id}
                        onClick={() => openClientWorkspace(client.id)}
                        className={`hover:bg-blue-50/40 transition-colors cursor-pointer ${isCurrent ? 'bg-blue-50/60' : ''}`}
                      >
                        <td className="py-3 px-4">
                          <div className="flex items-center gap-2.5">
                            <div className="w-7 h-7 rounded-full bg-[#10243E] text-white text-[11px] font-bold flex items-center justify-center shrink-0">
                              {(client.name || 'C')[0]}
                            </div>
                            <div className="min-w-0">
                              <p className="font-semibold text-[#10243E] flex items-center gap-1.5 truncate">
                                {client.name}
                                {isCurrent && (
                                  <span className="text-[9.5px] px-1.5 py-0.2 rounded bg-blue-100 text-[#2563EB] font-bold">
                                    ACTIVE
                                  </span>
                                )}
                              </p>
                              <p className="text-[10.5px] text-[#64748B] font-mono">
                                {maskPAN(client.pan)} • {client.category?.split(' - ')[0] || client.legalType}
                              </p>
                            </div>
                          </div>
                        </td>
                        <td className="py-3 px-3">
                          <span className="font-semibold px-2 py-0.5 rounded bg-[#F5F7FB] text-[#10243E] border border-[#E2E8F0] font-mono text-[11px]">
                            {qRow?.selected_itr_form || client.itrType}
                          </span>
                        </td>
                        <td className="py-3 px-3 text-[#172B45] font-medium cb-num">
                          <div>{qRow?.documents_total ?? client.docsUploaded ?? 0} file(s)</div>
                          {qRow?.document_completeness_status && (
                            <span
                              className={`inline-block mt-0.5 text-[10px] font-semibold px-1.5 py-0.2 rounded border ${
                                qRow.document_completeness_status === 'ALL_REQUIRED_RECEIVED'
                                  ? 'bg-emerald-50 text-emerald-800 border-emerald-200'
                                  : qRow.document_completeness_status === 'REPLACEMENT_OR_REVIEW_REQUIRED'
                                  ? 'bg-red-50 text-[#DC2626] border-red-200'
                                  : qRow.document_completeness_status === 'PARTIALLY_RECEIVED'
                                  ? 'bg-amber-50 text-amber-800 border-amber-200'
                                  : 'bg-[#F5F7FB] text-[#64748B] border-[#E2E8F0]'
                              }`}
                            >
                              {qRow.document_completeness_status === 'ALL_REQUIRED_RECEIVED'
                                ? `All Req (${qRow.required_docs_received}/${qRow.required_docs_total})`
                                : qRow.document_completeness_status === 'REPLACEMENT_OR_REVIEW_REQUIRED'
                                ? 'Review / Replace'
                                : qRow.document_completeness_status === 'PARTIALLY_RECEIVED'
                                ? `Partial (${qRow.required_docs_received}/${qRow.required_docs_total})`
                                : `None (0/${qRow.required_docs_total || 0})`}
                            </span>
                          )}
                        </td>
                        <td className="py-3 px-3">
                          {qRow ? (
                            <div>
                              <span className="text-[10px] font-bold px-2 py-0.5 rounded bg-[#F5F7FB] text-[#10243E] border border-[#E2E8F0]">
                                {qRow.filing_status}
                              </span>
                              <p className="text-[10.5px] text-[#64748B] mt-0.5 truncate max-w-[210px]">
                                {qRow.next_action_label}
                              </p>
                            </div>
                          ) : meta ? (
                            <span className={`text-[10px] font-bold px-2 py-0.5 rounded-md border ${meta.colorClasses}`}>
                              {meta.label}
                            </span>
                          ) : (
                            <Badge variant="default" size="xs">
                              {client.status}
                            </Badge>
                          )}
                        </td>
                        <td className="py-3 px-4 text-right">
                          <span className="inline-flex items-center text-[#2563EB] font-semibold gap-1 text-[11px]">
                            Open <ChevronRight className="w-3.5 h-3.5" />
                          </span>
                        </td>
                      </tr>
                    )
                  })
                )}
              </tbody>
            </table>
          </div>
        </div>

        {/* Right Rail: Action-Required Queue + Recent Activity */}
        <div className="space-y-5">
          {actionRequiredRows.length > 0 && (
            <div className="cb-card overflow-hidden">
              <div className="p-3.5 border-b border-[#E2E8F0] bg-amber-50/50 flex items-center justify-between">
                <h3 className="text-xs font-bold text-[#10243E] uppercase tracking-wider">Action-Required Queue</h3>
                <span className="text-[11px] font-bold px-2 py-0.5 rounded-full bg-amber-100 text-amber-900 cb-num">
                  {actionRequiredRows.length}
                </span>
              </div>
              <div className="divide-y divide-slate-100">
                {actionRequiredRows.slice(0, 4).map((row) => (
                  <button
                    key={row.client_id}
                    type="button"
                    onClick={() => openClientWorkspace(row.client_id, '/tax-reconciliation?tab=RECONCILIATION&stage=5')}
                    className="w-full p-3 text-left hover:bg-[#F5F7FB] flex items-center justify-between gap-2 text-xs cursor-pointer"
                  >
                    <div className="min-w-0">
                      <p className="font-semibold text-[#10243E] truncate">{row.client_name}</p>
                      <p className="text-[11px] text-[#64748B] truncate">{row.next_action_label}</p>
                    </div>
                    <ArrowRight className="w-3.5 h-3.5 text-[#2563EB] shrink-0" />
                  </button>
                ))}
              </div>
            </div>
          )}

          <div className="cb-card flex flex-col overflow-hidden">
            <div className="p-4 border-b border-[#E2E8F0] flex items-center justify-between bg-[#F8FAFC]">
              <div>
                <h3 className="text-sm font-bold text-[#10243E] font-display">Recent Activity</h3>
                <p className="text-xs text-[#64748B]">Persisted CA & extraction events</p>
              </div>
              <button
                type="button"
                onClick={() => navigate('/settings?tab=audit')}
                className="text-[11px] text-[#2563EB] font-semibold hover:underline cursor-pointer"
              >
                Audit History
              </button>
            </div>

            <div className="p-4 flex-1 overflow-y-auto space-y-3 max-h-80">
              {recentFeed.length === 0 ? (
                <p className="text-xs text-[#64748B] text-center py-6">
                  No backend activity logged yet. Add a customer or upload a document to begin.
                </p>
              ) : (
                recentFeed.slice(0, 6).map((log) => (
                  <div
                    key={log.id}
                    className="text-xs flex items-start gap-2.5 pb-3 border-b border-slate-100 last:border-0 last:pb-0"
                  >
                    <div className="w-2 h-2 rounded-full bg-[#2563EB] mt-1.5 shrink-0" />
                    <div className="min-w-0 flex-1">
                      <div className="flex items-center justify-between gap-2">
                        <span className="font-semibold text-[#172B45] text-[11px] truncate">{log.actor}</span>
                        <span className="text-[10px] text-[#64748B] shrink-0">{formatDate(log.timestamp, true)}</span>
                      </div>
                      <p className="text-[#64748B] text-[11px] mt-0.5 leading-snug">{log.details}</p>
                      <span className="inline-block mt-1 text-[9.5px] px-1.5 py-0.2 rounded bg-[#F5F7FB] text-[#172B45] border border-[#E2E8F0] font-mono">
                        {log.category || log.action}
                      </span>
                    </div>
                  </div>
                ))
              )}
            </div>
          </div>
        </div>
      </div>
    </div>
  )
}
