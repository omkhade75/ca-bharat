import React from 'react'
import { useLocation, useNavigate } from 'react-router-dom'
import {
  ArrowLeft,
  ArrowRight,
  CheckCircle2,
  AlertTriangle,
  Sparkles,
  FileText,
  UserCheck,
  PlayCircle,
  ShieldCheck,
  XCircle,
} from 'lucide-react'
import { useApp } from '../../context/AppContext'
import {
  TEN_WORKFLOW_STAGES,
  detectCurrentStageNumber,
  computeBackendStageSummary,
} from '../../utils/workspaceStages'

const WORKSPACE_ROUTE_PREFIXES = [
  '/firm-clients',
  '/document-intelligence',
  '/tax-reconciliation',
  '/itr-workbench',
  '/insights-delivery',
]

export default function CustomerWorkspaceBar({ onOpenGuidedDemo = null }) {
  const location = useLocation()
  const navigate = useNavigate()
  const {
    clients = [],
    activeClient,
    setActiveClientId,
    activeTaxCase,
    activeClientDocs = [],
    backendReconciliation,
    backendTaxComparison,
    operationsQueue,
    activeAy,
    activeWorkflowMeta,
    activeDocBreakdown,
  } = useApp() || {}

  const isWorkspaceRoute = WORKSPACE_ROUTE_PREFIXES.some((p) => location.pathname.startsWith(p))
  if (!isWorkspaceRoute) {
    return null
  }

  const currentStageNumber = detectCurrentStageNumber(location.pathname, location.search)

  if (!activeClient) {
    return (
      <div
        data-testid="customer-workspace-empty"
        className="bg-white border border-[#E2E8F0] rounded-2xl px-4 py-3.5 flex flex-wrap items-center justify-between gap-3 shadow-xs"
      >
        <div className="flex items-center gap-3">
          <div className="w-10 h-10 rounded-xl bg-[#10243E] text-white flex items-center justify-center shrink-0">
            <UserCheck className="w-4 h-4 text-[#2DD4BF]" />
          </div>
          <div>
            <p className="text-xs font-bold text-[#10243E]">No Active Customer Workspace Selected</p>
            <p className="text-[11.5px] text-[#64748B]">
              Select an existing customer, onboard a new taxpayer, or launch an Investor Demo scenario to begin the 10-stage workflow.
            </p>
          </div>
        </div>
        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={() => navigate('/firm-clients?tab=CLIENTS&stage=1')}
            className="px-3.5 py-2 rounded-lg bg-[#2563EB] hover:bg-blue-700 text-white text-xs font-semibold cursor-pointer"
          >
            Select or Add Customer
          </button>
          {onOpenGuidedDemo && (
            <button
              type="button"
              onClick={onOpenGuidedDemo}
              className="px-3.5 py-2 rounded-lg bg-indigo-50 hover:bg-indigo-100 text-[#6366F1] border border-indigo-200 text-xs font-semibold flex items-center gap-1.5 cursor-pointer"
            >
              <PlayCircle className="w-3.5 h-3.5" />
              Guided Demo
            </button>
          )}
        </div>
      </div>
    )
  }

  const firmQueueItem = (operationsQueue?.items || []).find((item) => item.client_id === activeClient.id)
  const stageSummary = computeBackendStageSummary({
    activeClient,
    activeTaxCase,
    activeClientDocs,
    backendReconciliation,
    backendTaxComparison,
    firmQueueItem,
  })

  const prevStage =
    currentStageNumber > 1 ? TEN_WORKFLOW_STAGES.find((s) => s.number === currentStageNumber - 1) : null
  const nextStage =
    currentStageNumber < 10 ? TEN_WORKFLOW_STAGES.find((s) => s.number === currentStageNumber + 1) : null

  const ayLabel = activeClient.activeAY || activeTaxCase?.assessmentYear || activeAy || 'AY 2026-27'
  const selectedItr =
    backendTaxComparison?.recommendedItr || activeClient.itrType || activeTaxCase?.filingForm || 'ITR-1'
  const docsUploaded = stageSummary.docCount
  const docsRequired = Math.max(
    docsUploaded,
    Number(activeDocBreakdown?.totalRequired || activeClient.docsRequired || docsUploaded || 0)
  )

  return (
    <section
      data-testid="customer-workspace-header"
      className="bg-white border border-[#E2E8F0] rounded-2xl shadow-xs overflow-hidden"
    >
      {/* Top Customer Summary Header */}
      <div className="bg-[#10243E] text-white px-4 sm:px-5 py-3.5 flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap items-center gap-3 min-w-0">
          <div className="min-w-0">
            <div className="flex flex-wrap items-center gap-2">
              <h2 className="text-sm sm:text-base font-bold tracking-tight truncate font-display">{activeClient.name}</h2>
              <span className="px-2 py-0.5 rounded bg-[#17375B] border border-[#2B4C7E] text-[11px] font-mono font-semibold text-blue-100">
                {activeClient.pan}
              </span>
              {activeClient.isSyntheticDemo && (
                <span className="px-2 py-0.5 rounded bg-amber-500/20 text-amber-200 border border-amber-400/40 text-[10px] font-bold uppercase tracking-wide">
                  Demo Sandbox
                </span>
              )}
              <span className="px-2 py-0.5 rounded bg-[#2563EB]/25 text-blue-100 border border-blue-400/35 text-[10.5px] font-semibold">
                {selectedItr}
              </span>
              <span className="px-2 py-0.5 rounded bg-[#17375B] text-slate-200 border border-[#2B4C7E] text-[10.5px] font-medium">
                {ayLabel}
              </span>
            </div>
            <div className="flex flex-wrap items-center gap-x-4 gap-y-1 mt-1 text-[11px] text-slate-300">
              <span>
                Type: <strong className="text-white">{activeClient.category || activeClient.legalType || 'Individual'}</strong>
              </span>
              <span>
                Assigned: <strong className="text-white">{stageSummary.assignedStaffName}</strong>
              </span>
              <span>
                Stage: <strong className="text-[#34D399]">{activeWorkflowMeta?.label || `Step ${currentStageNumber}/10`}</strong>
              </span>
            </div>
          </div>
        </div>

        {/* Right Controls: Switcher, Back, Continue & Guided Demo */}
        <div className="flex flex-wrap items-center gap-2">
          <select
            aria-label="Switch Active Customer"
            value={activeClient.id}
            onChange={(e) => setActiveClientId(e.target.value)}
            className="bg-[#17375B] border border-[#2B4C7E] text-white text-xs rounded-lg px-2.5 py-1.5 max-w-[210px] truncate focus:outline-hidden cursor-pointer [&>option]:text-[#172B45]"
          >
            {clients.map((c) => (
              <option key={c.id} value={c.id}>
                {c.name} ({c.pan})
              </option>
            ))}
          </select>

          {prevStage && (
            <button
              type="button"
              data-testid="workspace-back-btn"
              onClick={() => navigate(prevStage.to)}
              className="px-2.5 py-1.5 rounded-lg bg-[#17375B] hover:bg-[#1E436E] border border-[#2B4C7E] text-white text-xs font-semibold flex items-center gap-1 cursor-pointer"
            >
              <ArrowLeft className="w-3.5 h-3.5" />
              Back
            </button>
          )}
          {nextStage && (
            <button
              type="button"
              data-testid="workspace-continue-btn"
              onClick={() => navigate(nextStage.to)}
              className="px-3 py-1.5 rounded-lg bg-[#2563EB] hover:bg-blue-500 text-white text-xs font-semibold flex items-center gap-1 shadow-xs cursor-pointer"
            >
              Continue: {nextStage.shortLabel.replace(/^\d+\.\s*/, '')}
              <ArrowRight className="w-3.5 h-3.5" />
            </button>
          )}
          {onOpenGuidedDemo && (
            <button
              type="button"
              data-testid="open-guided-demo-btn"
              onClick={onOpenGuidedDemo}
              className="px-2.5 py-1.5 rounded-lg bg-[#6366F1] hover:bg-indigo-500 text-white text-xs font-semibold flex items-center gap-1 cursor-pointer"
            >
              <Sparkles className="w-3.5 h-3.5" />
              Guided Demo
            </button>
          )}
        </div>
      </div>

      {/* Live Backend Status Strip */}
      <div className="px-4 sm:px-5 py-2 bg-[#F5F7FB] border-b border-[#E2E8F0] flex flex-wrap items-center justify-between gap-3 text-[11px]">
        <div className="flex flex-wrap items-center gap-4">
          <span className="flex items-center gap-1.5 text-[#172B45] font-medium cb-num">
            <FileText className="w-3.5 h-3.5 text-[#2563EB]" />
            Docs:{' '}
            <strong className="text-[#10243E]">
              {docsUploaded}/{firmQueueItem?.required_docs_total ?? docsRequired} ({stageSummary.extractedDocCount} extracted
              {firmQueueItem?.missing_required_docs_count > 0
                ? `, ${firmQueueItem.missing_required_docs_count} req missing`
                : ''}
              )
            </strong>
          </span>

          <span className="flex items-center gap-1.5 text-[#172B45] font-medium">
            {stageSummary.outstandingIssuesCount > 0 ? (
              <AlertTriangle className="w-3.5 h-3.5 text-[#F59E0B]" />
            ) : (
              <CheckCircle2 className="w-3.5 h-3.5 text-[#10B981]" />
            )}
            Financial Review:{' '}
            <strong className={stageSummary.outstandingIssuesCount > 0 ? 'text-amber-800' : 'text-emerald-800'}>
              {stageSummary.reviewStatus}
            </strong>
          </span>

          <span className="flex items-center gap-1.5 text-[#172B45] font-medium">
            <ShieldCheck className="w-3.5 h-3.5 text-[#0D9488]" />
            Preparation Status:{' '}
            <strong className="text-[#10243E]">
              {stageSummary.isApproved
                ? 'CA Partner Approved'
                : stageSummary.prepStatus === 'PREPARED_DRAFT'
                ? 'Workpaper Draft Ready'
                : 'Preparation In Progress'}
            </strong>
          </span>
        </div>

        <div className="text-[#64748B] font-semibold cb-num">
          Backend Readiness: {stageSummary.completedCount}/10 Stages Verified
        </div>
      </div>

      {/* 10-Stage Horizontal Navigation Stepper */}
      <nav
        aria-label="10-Stage Customer Workflow"
        className="px-3.5 py-2.5 flex items-center gap-1.5 overflow-x-auto bg-white"
      >
        {stageSummary.stages.map((st) => {
          const isCurrent = st.number === currentStageNumber
          const isDone = st.state === 'DONE'
          const isBlocked = st.state === 'BLOCKED'
          const isAttention = st.state === 'ATTENTION'
          const isInProgress = st.state === 'IN_PROGRESS'
          const stateLabel = isDone
            ? 'Completed'
            : isBlocked
            ? 'Blocked'
            : isAttention
            ? 'Needs attention'
            : isInProgress
            ? 'In progress'
            : 'Pending'

          return (
            <button
              key={st.number}
              type="button"
              data-testid={`stage-step-${st.number}`}
              onClick={() => navigate(st.to)}
              title={`${st.label} (${stateLabel})`}
              aria-current={isCurrent ? 'step' : undefined}
              className={`shrink-0 px-2.5 py-1.5 rounded-lg text-[11px] font-semibold flex items-center gap-1.5 border transition-colors cursor-pointer ${
                isCurrent
                  ? 'bg-[#10243E] text-white border-[#10243E] shadow-xs'
                  : isDone
                  ? 'bg-emerald-50 text-emerald-900 border-emerald-200 hover:bg-emerald-100'
                  : isBlocked
                  ? 'bg-red-50 text-[#DC2626] border-red-200 hover:bg-red-100'
                  : isAttention
                  ? 'bg-amber-50 text-amber-900 border-amber-200 hover:bg-amber-100'
                  : isInProgress
                  ? 'bg-blue-50 text-[#2563EB] border-blue-200 hover:bg-blue-100'
                  : 'bg-[#F5F7FB] text-[#64748B] border-[#E2E8F0] hover:bg-slate-100 hover:text-[#172B45]'
              }`}
            >
              <span
                className={`w-4 h-4 rounded-full text-[10px] font-bold flex items-center justify-center ${
                  isCurrent
                    ? 'bg-[#2563EB] text-white'
                    : isDone
                    ? 'bg-[#10B981] text-white'
                    : isBlocked
                    ? 'bg-[#DC2626] text-white'
                    : isAttention
                    ? 'bg-[#F59E0B] text-white'
                    : 'bg-slate-200 text-[#172B45]'
                }`}
              >
                {isDone && !isCurrent ? (
                  '✓'
                ) : isBlocked && !isCurrent ? (
                  <XCircle className="w-3 h-3" aria-hidden="true" />
                ) : (
                  st.number
                )}
              </span>
              <span className="whitespace-nowrap">{st.shortLabel.replace(/^\d+\.\s*/, '')}</span>
            </button>
          )
        })}
      </nav>
    </section>
  )
}
