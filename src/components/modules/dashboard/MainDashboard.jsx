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
import {
  ResponsiveContainer,
  BarChart,
  Bar,
  XAxis,
  YAxis,
  Tooltip,
  CartesianGrid,
} from 'recharts'
import { useApp } from '../../../context/AppContext'
import { formatDate, maskPAN } from '../../../utils/formatters'
import { WORKFLOW_STATUS_META } from '../../../utils/workflowHelper'
import { TEN_WORKFLOW_STAGES } from '../../../utils/workspaceStages'
import Badge from '../../common/Badge'

export default function MainDashboard() {
  const navigate = useNavigate()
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

  // All 7 genuine Practice Dashboard KPIs derived from backend queue / active records (never hardcoded)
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
    qSummary?.cases_with_missing_docs ??
    clients.filter((c) => Number(c.docsUploaded || 0) === 0).length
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

  // Chart data derived strictly from genuine case statuses (zero invented revenue/AI accuracy %)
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

  // Filter clients table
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
    if (filterStatus === 'INTAKE_PENDING') {
      return qRow ? qRow.documents_total === 0 : stage === 'DOCUMENTS_PENDING' || stage === 'ONBOARDING' || stage === 'CONSENT_PENDING'
    }
    return true
  })

  const openClientWorkspace = (clientId, route = '/document-intelligence?tab=VAULT&stage=2') => {
    setActiveClientId(clientId)
    navigate(route)
  }

  return (
    <div className="space-y-5 animate-in fade-in duration-150">
      {/* Top Practice Command Header */}
      <div className="bg-[#142B4A] text-white rounded-2xl p-6 shadow-sm border border-[#1E3A5F] flex flex-col lg:flex-row lg:items-center justify-between gap-5">
        <div>
          <div className="flex flex-wrap items-center gap-2 mb-2">
            <span className="text-xs font-semibold px-2.5 py-0.5 rounded bg-blue-500/20 text-blue-100 border border-blue-400/30">
              {firmDetails?.firmName || authSession?.firm_name || 'Chartered Accountant Firm'}
            </span>
            <span className="text-xs text-slate-300">
              • {activeAy} ({investorDemoMode ? 'Investor Demo Sandbox' : 'Live CA Practice Workspace'})
            </span>
          </div>
          <h1 className="text-2xl font-bold tracking-tight text-white">
            CA Practice Operations Dashboard
          </h1>
          <p className="text-slate-300 text-xs sm:text-[13px] mt-1 max-w-2xl leading-relaxed">
            Real-time queue across customer onboarding, document extraction, 3-way reconciliation, statutory tax computation, ITR workpapers, and partner sign-off.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2.5 shrink-0">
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
            className="px-4 py-2.5 text-xs font-semibold rounded-lg bg-white/10 hover:bg-white/20 text-white transition-all flex items-center gap-1.5 border border-white/20 cursor-pointer"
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
        </div>
      </div>

      {/* 7 Genuine Backend Practice KPI Cards */}
      <div className="grid grid-cols-2 sm:grid-cols-3 xl:grid-cols-7 gap-3">
        <div data-testid="kpi-total-customers" className="bg-white rounded-xl p-3.5 border border-slate-200 border-t-2 border-t-[#142B4A] shadow-xs">
          <div className="flex items-center justify-between text-slate-500 mb-1.5">
            <span className="text-[10.5px] font-bold uppercase tracking-wider">Total Customers</span>
            <Users className="w-4 h-4 text-[#142B4A]" />
          </div>
          <div className="text-2xl font-bold text-slate-900">{totalCustomers}</div>
          <p className="text-[10.5px] text-slate-500 mt-1">Firm taxpayer directory</p>
        </div>

        <div data-testid="kpi-active-cases" className="bg-white rounded-xl p-3.5 border border-slate-200 border-t-2 border-t-[#2563EB] shadow-xs">
          <div className="flex items-center justify-between text-slate-500 mb-1.5">
            <span className="text-[10.5px] font-bold uppercase tracking-wider">Active Tax Cases</span>
            <FileText className="w-4 h-4 text-[#2563EB]" />
          </div>
          <div className="text-2xl font-bold text-slate-900">{activeTaxCasesCount}</div>
          <p className="text-[10.5px] text-slate-500 mt-1">{activeAy}</p>
        </div>

        <div data-testid="kpi-docs-awaiting-extraction" className="bg-white rounded-xl p-3.5 border border-slate-200 border-t-2 border-t-[#6366F1] shadow-xs">
          <div className="flex items-center justify-between text-slate-500 mb-1.5">
            <span className="text-[10.5px] font-bold uppercase tracking-wider">Docs Awaiting Ext.</span>
            <Clock className="w-4 h-4 text-[#6366F1]" />
          </div>
          <div className="text-2xl font-bold text-slate-900">{docsAwaitingExtractionCount}</div>
          <p className="text-[10.5px] text-slate-500 mt-1">Pending parser run</p>
        </div>

        <div data-testid="kpi-missing-docs-cases" className="bg-white rounded-xl p-3.5 border border-slate-200 border-t-2 border-t-[#F59E0B] shadow-xs">
          <div className="flex items-center justify-between text-slate-500 mb-1.5">
            <span className="text-[10.5px] font-bold uppercase tracking-wider">Missing Docs Cases</span>
            <FileCheck2 className="w-4 h-4 text-[#F59E0B]" />
          </div>
          <div className="text-2xl font-bold text-amber-700">{casesWithMissingDocsCount}</div>
          <p className="text-[10.5px] text-slate-500 mt-1">
            {qSummary?.cases_with_no_docs !== undefined
              ? `${qSummary.cases_with_no_docs} none • ${qSummary.cases_with_partial_docs || 0} partial • ${qSummary.cases_requiring_doc_review_or_replacement || 0} review`
              : 'Require source upload'}
          </p>
        </div>

        <div data-testid="kpi-recon-discrepancies" className="bg-white rounded-xl p-3.5 border border-slate-200 border-t-2 border-t-[#DC2626] shadow-xs">
          <div className="flex items-center justify-between text-slate-500 mb-1.5">
            <span className="text-[10.5px] font-bold uppercase tracking-wider">Recon Discrepancies</span>
            <AlertTriangle className="w-4 h-4 text-[#DC2626]" />
          </div>
          <div className="text-2xl font-bold text-rose-700">{casesWithDiscrepanciesCount}</div>
          <p className="text-[10.5px] text-rose-600 font-medium mt-1">{totalMismatchesCount} unresolved row(s)</p>
        </div>

        <div data-testid="kpi-awaiting-ca-review" className="bg-white rounded-xl p-3.5 border border-slate-200 border-t-2 border-t-[#2563EB] shadow-xs">
          <div className="flex items-center justify-between text-slate-500 mb-1.5">
            <span className="text-[10.5px] font-bold uppercase tracking-wider">Awaiting CA Review</span>
            <Scale className="w-4 h-4 text-[#2563EB]" />
          </div>
          <div className="text-2xl font-bold text-blue-700">{casesAwaitingReviewCount}</div>
          <p className="text-[10.5px] text-slate-500 mt-1">Partner sign-off queue</p>
        </div>

        <div data-testid="kpi-prepared-workpapers" className="bg-white rounded-xl p-3.5 border border-slate-200 border-t-2 border-t-[#10B981] shadow-xs">
          <div className="flex items-center justify-between text-slate-500 mb-1.5">
            <span className="text-[10.5px] font-bold uppercase tracking-wider">Prepared Workpapers</span>
            <ClipboardCheck className="w-4 h-4 text-[#10B981]" />
          </div>
          <div className="text-2xl font-bold text-emerald-700">{casesWithPreparedWorkpapersCount}</div>
          <p className="text-[10.5px] text-emerald-700 mt-1">Excel / PDF compiled</p>
        </div>
      </div>

      {/* Compact 10-Stage Workflow Summary + Real Data Case Distribution Chart */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-5">
        <div className="lg:col-span-2 bg-white rounded-xl p-5 border border-slate-200 shadow-xs flex flex-col justify-between">
          <div>
            <div className="flex items-center justify-between mb-3">
              <div>
                <h2 className="text-sm font-bold text-[#142B4A]">10-Stage End-to-End Customer Filing Workflow</h2>
                <p className="text-xs text-slate-500">Click any stage to open the active customer workspace directly at that step</p>
              </div>
              {activeClient && (
                <span className="text-[11px] font-semibold px-2.5 py-1 rounded-full bg-blue-50 text-[#2563EB] border border-blue-200">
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
                  className="p-2.5 rounded-lg border border-slate-200 bg-[#F5F7FB] hover:border-[#2563EB] hover:bg-blue-50/40 text-left transition-colors cursor-pointer"
                >
                  <div className="flex items-center justify-between text-[10.5px] font-bold text-[#142B4A]">
                    <span>Step {st.number}</span>
                    <ChevronRight className="w-3 h-3 text-slate-400" />
                  </div>
                  <div className="text-xs font-semibold text-slate-800 mt-1 truncate">{st.label}</div>
                </button>
              ))}
            </div>
          </div>

          {activeTaxCase && activeTaxCase.reconciliationItems?.some((i) => !i.isAccepted && i.status?.includes('MISMATCH')) && (
            <div className="mt-4 bg-amber-50 border border-amber-300 rounded-xl p-3.5 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
              <div className="flex items-start gap-2.5">
                <ShieldAlert className="w-4 h-4 text-[#F59E0B] shrink-0 mt-0.5" />
                <p className="text-xs text-amber-900 font-medium">
                  <strong>{activeClient?.name}:</strong> {activeTaxCase.reconciliationItems.filter((i) => !i.isAccepted && i.status?.includes('MISMATCH')).length} reconciliation variance(s) require CA review before ITR sign-off.
                </p>
              </div>
              <button
                type="button"
                onClick={() => navigate('/tax-reconciliation?tab=RECONCILIATION&stage=5')}
                className="px-3.5 py-1.5 text-xs font-semibold rounded-lg bg-[#142B4A] hover:bg-slate-800 text-white shrink-0 flex items-center gap-1 cursor-pointer"
              >
                Review Reconciliation <ArrowRight className="w-3.5 h-3.5" />
              </button>
            </div>
          )}
        </div>

        {/* Genuine Case Readiness Distribution Chart */}
        <div className="bg-white rounded-xl p-5 border border-slate-200 shadow-xs">
          <div className="mb-3">
            <h3 className="text-sm font-bold text-[#142B4A]">Case Readiness Pipeline</h3>
            <p className="text-xs text-slate-500">Live backend counts across active firm cases</p>
          </div>
          <div className="h-44 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={stageChartData} margin={{ top: 8, right: 8, left: -24, bottom: 0 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" vertical={false} />
                <XAxis dataKey="stage" tick={{ fontSize: 10, fill: '#475569' }} />
                <YAxis allowDecimals={false} tick={{ fontSize: 10, fill: '#475569' }} />
                <Tooltip contentStyle={{ fontSize: '12px', borderRadius: '8px', borderColor: '#CBD5E1' }} />
                <Bar dataKey="cases" name="Cases" fill="#2563EB" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      {/* Customer Directory & Real-Time Audit Activity */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-5">
        <div className="lg:col-span-2 bg-white rounded-xl border border-slate-200 shadow-xs overflow-hidden flex flex-col">
          <div className="p-4 border-b border-slate-100 flex flex-col sm:flex-row sm:items-center justify-between gap-3 bg-[#F5F7FB]">
            <div>
              <h3 className="text-sm font-bold text-[#142B4A]">Customer Case Work Queue</h3>
              <p className="text-xs text-slate-500">Active taxpayer files for {activeAy}</p>
            </div>

            <div className="flex items-center gap-1 bg-white rounded-lg p-1 border border-slate-200 text-xs">
              <button
                onClick={() => setFilterStatus('ALL')}
                className={`px-2 py-1 rounded-md font-semibold transition-colors cursor-pointer ${
                  filterStatus === 'ALL' ? 'bg-[#142B4A] text-white' : 'text-slate-600 hover:text-slate-900'
                }`}
              >
                All ({clients.length})
              </button>
              <button
                onClick={() => setFilterStatus('DISCREPANCIES')}
                className={`px-2 py-1 rounded-md font-semibold transition-colors cursor-pointer ${
                  filterStatus === 'DISCREPANCIES' ? 'bg-[#DC2626] text-white' : 'text-slate-600 hover:text-slate-900'
                }`}
              >
                Discrepancies ({casesWithDiscrepanciesCount})
              </button>
              <button
                onClick={() => setFilterStatus('READY_FOR_REVIEW')}
                className={`px-2 py-1 rounded-md font-semibold transition-colors cursor-pointer ${
                  filterStatus === 'READY_FOR_REVIEW' ? 'bg-[#6366F1] text-white' : 'text-slate-600 hover:text-slate-900'
                }`}
              >
                CA Review ({casesAwaitingReviewCount})
              </button>
              <button
                onClick={() => setFilterStatus('APPROVED')}
                className={`px-2 py-1 rounded-md font-semibold transition-colors cursor-pointer ${
                  filterStatus === 'APPROVED' ? 'bg-[#10B981] text-white' : 'text-slate-600 hover:text-slate-900'
                }`}
              >
                Approved ({casesWithPreparedWorkpapersCount})
              </button>
            </div>
          </div>

          <div className="overflow-x-auto flex-1">
            <table className="w-full text-left border-collapse text-xs">
              <thead>
                <tr className="bg-slate-50 border-b border-slate-200 text-slate-500 font-semibold uppercase text-[10px] tracking-wider">
                  <th className="py-2.5 px-4">Customer</th>
                  <th className="py-2.5 px-3">ITR Form</th>
                  <th className="py-2.5 px-3">Docs</th>
                  <th className="py-2.5 px-3">Stage / Next Action</th>
                  <th className="py-2.5 px-4 text-right">Open</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {filteredClients.length === 0 ? (
                  <tr>
                    <td colSpan={5} className="py-12 text-center">
                      <Users className="w-7 h-7 mx-auto mb-2 text-slate-300" />
                      <p className="font-semibold text-slate-700 text-xs">No Matching Customers</p>
                      <p className="text-[11px] text-slate-400 mt-0.5">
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
                        className={`hover:bg-blue-50/40 transition-colors cursor-pointer ${
                          isCurrent ? 'bg-blue-50/60' : ''
                        }`}
                      >
                        <td className="py-3 px-4">
                          <div className="flex items-center gap-2.5">
                            <div className="w-7 h-7 rounded-full bg-[#142B4A] text-white text-[11px] font-bold flex items-center justify-center shrink-0">
                              {(client.name || 'C')[0]}
                            </div>
                            <div className="min-w-0">
                              <p className="font-semibold text-slate-900 flex items-center gap-1.5 truncate">
                                {client.name}
                                {isCurrent && (
                                  <span className="text-[9px] px-1.5 py-0.2 rounded bg-blue-100 text-[#2563EB] font-bold">
                                    ACTIVE
                                  </span>
                                )}
                              </p>
                              <p className="text-[10.5px] text-slate-500 font-mono">
                                {maskPAN(client.pan)} • {client.category?.split(' - ')[0] || client.legalType}
                              </p>
                            </div>
                          </div>
                        </td>
                        <td className="py-3 px-3">
                          <span className="font-semibold px-2 py-0.5 rounded bg-slate-100 text-slate-800 border border-slate-200 font-mono text-[11px]">
                            {qRow?.selected_itr_form || client.itrType}
                          </span>
                        </td>
                        <td className="py-3 px-3 text-slate-700 font-medium">
                          <div>{qRow?.documents_total ?? client.docsUploaded ?? 0} file(s)</div>
                          {qRow?.document_completeness_status && (
                            <span
                              className={`inline-block mt-0.5 text-[9.5px] font-semibold px-1.5 py-0.2 rounded border ${
                                qRow.document_completeness_status === 'ALL_REQUIRED_RECEIVED'
                                  ? 'bg-emerald-50 text-emerald-700 border-emerald-200'
                                  : qRow.document_completeness_status === 'REPLACEMENT_OR_REVIEW_REQUIRED'
                                  ? 'bg-rose-50 text-rose-700 border-rose-200'
                                  : qRow.document_completeness_status === 'PARTIALLY_RECEIVED'
                                  ? 'bg-amber-50 text-amber-800 border-amber-200'
                                  : 'bg-slate-100 text-slate-600 border-slate-200'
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
                              <span className="text-[10px] font-bold px-2 py-0.5 rounded bg-slate-100 text-slate-800 border border-slate-200">
                                {qRow.filing_status}
                              </span>
                              <p className="text-[10px] text-slate-500 mt-0.5 truncate max-w-[210px]">
                                {qRow.next_action_label}
                              </p>
                            </div>
                          ) : meta ? (
                            <span className={`text-[10px] font-bold px-2 py-0.5 rounded-md border ${meta.colorClasses}`}>
                              {meta.label}
                            </span>
                          ) : (
                            <Badge variant="default" size="xs">{client.status}</Badge>
                          )}
                        </td>
                        <td className="py-3 px-4 text-right">
                          <span className="inline-flex items-center text-[#2563EB] font-semibold gap-1 text-[11px]">
                            Open Workspace <ChevronRight className="w-3.5 h-3.5" />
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

        {/* Genuine Recent Activity Feed */}
        <div className="bg-white rounded-xl border border-slate-200 shadow-xs flex flex-col">
          <div className="p-4 border-b border-slate-100 flex items-center justify-between bg-[#F5F7FB]">
            <div>
              <h3 className="text-sm font-bold text-[#142B4A]">Recent Activity & Audit Trail</h3>
              <p className="text-xs text-slate-500">Persisted CA & extraction events</p>
            </div>
            <button
              onClick={() => navigate('/firm-clients?tab=OPERATIONS')}
              className="text-[11px] text-[#2563EB] font-semibold hover:underline cursor-pointer"
            >
              Queue
            </button>
          </div>

          <div className="p-4 flex-1 overflow-y-auto space-y-3">
            {recentFeed.length === 0 ? (
              <p className="text-xs text-slate-500 text-center py-6">
                No backend activity logged yet. Add a customer or upload a document to begin.
              </p>
            ) : (
              recentFeed.slice(0, 6).map((log) => (
                <div key={log.id} className="text-xs flex items-start gap-2.5 pb-3 border-b border-slate-100 last:border-0 last:pb-0">
                  <div className="w-2 h-2 rounded-full bg-[#2563EB] mt-1.5 shrink-0" />
                  <div className="min-w-0 flex-1">
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-semibold text-slate-800 text-[11px] truncate">{log.actor}</span>
                      <span className="text-[10px] text-slate-400 shrink-0">{formatDate(log.timestamp, true)}</span>
                    </div>
                    <p className="text-slate-600 text-[11px] mt-0.5 leading-snug">{log.details}</p>
                    <span className="inline-block mt-1 text-[9.5px] px-1.5 py-0.2 rounded bg-slate-100 text-slate-600 font-mono">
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
  )
}
