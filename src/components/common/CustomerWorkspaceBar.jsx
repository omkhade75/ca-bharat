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
import { generateDynamicChecklist } from '../../data/intakeSchema'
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
    backendInsightsSummary,
    clientArtifacts = [],
    operationsQueue,
    activeAy,
    activeWorkflowMeta,
    activeDocBreakdown,
  } = useApp() || {}

  const checklistItems = React.useMemo(
    () => (activeClient ? generateDynamicChecklist(activeClient, activeTaxCase) : []),
    [activeClient, activeTaxCase]
  )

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
            <p className="text-xs font-bold text-[#10243E]">No Active Customer Selected</p>
            <p className="text-[11.5px] text-[#64748B]">
              Select or add a taxpayer to start.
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
    backendInsights: backendInsightsSummary,
    clientArtifacts,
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
    Number(
      checklistItems.length ||
        activeDocBreakdown?.totalRequired ||
        activeClient.docsRequired ||
        docsUploaded ||
        0
    )
  )

  return (
    <section
      data-testid="customer-workspace-header"
      className="bg-[var(--cb-card)] border border-[var(--cb-border)] rounded-2xl shadow-xs dark:shadow-[inset_0_1px_0_rgba(255,250,240,0.11),0_10px_28px_rgba(0,0,0,0.5)] overflow-hidden"
    >
      {/* Top Customer Summary Header */}
      <div className="bg-[#10243E] dark:bg-gradient-to-br dark:from-[#261821] dark:via-[#1E151B] dark:to-[#160F14] text-white px-3.5 sm:px-5 py-3.5 flex flex-wrap items-center justify-between gap-3 border-b border-transparent dark:border-[#382831]">
        <div className="flex flex-wrap items-center gap-3 min-w-0">
          <div className="min-w-0">
            <div className="flex flex-wrap items-center gap-2">
              <h2 className="text-sm sm:text-base font-bold tracking-tight truncate font-display">{activeClient.name}</h2>
              <span className="px-2 py-0.5 rounded bg-[#17375B] dark:bg-[#8B5CF6]/25 dark:text-[#EDE9FE] border border-[#2B4C7E] dark:border-[#A78BFA]/45 text-[11px] font-mono font-bold text-blue-100">
                {activeClient.pan}
              </span>
              {activeClient.isSyntheticDemo && (
                <span className="px-2 py-0.5 rounded bg-amber-500/20 text-amber-200 dark:bg-[#D8A47F]/20 dark:text-[#F0C9A4] border border-amber-400/40 dark:border-[#D8A47F]/40 text-[10px] font-bold uppercase tracking-wide">
                  Sample Case
                </span>
              )}
              <span className="px-2 py-0.5 rounded bg-[#2563EB]/25 dark:bg-[#2F202A] text-blue-100 dark:text-[#FAF5F0] border border-blue-400/35 dark:border-[#533C4A] text-[10.5px] font-semibold">
                {selectedItr}
              </span>
              <span className="px-2 py-0.5 rounded bg-[#17375B] dark:bg-[#2F202A] text-slate-200 dark:text-[#E6DBD5] border border-[#2B4C7E] dark:border-[#533C4A] text-[10.5px] font-medium">
                {ayLabel}
              </span>
            </div>
            <div className="flex flex-wrap items-center gap-x-4 gap-y-1 mt-1 text-[11px] text-slate-300 dark:text-[#E6DBD5]">
              <span>
                Type: <strong className="text-white">{activeClient.category || activeClient.legalType || 'Individual'}</strong>
              </span>
              <span>
                Assigned: <strong className="text-white">{stageSummary.assignedStaffName}</strong>
              </span>
              <span className="cb-num">
                Docs: <strong className="text-white">{docsUploaded}/{firmQueueItem?.required_docs_total ?? docsRequired}</strong>
              </span>
              <span className="cb-num">
                Progress: <strong className="text-white">{stageSummary.completedCount}/10</strong>
              </span>
            </div>
          </div>
        </div>

        {/* Right Controls: Switcher, Back & Continue */}
        <div className="grid grid-cols-2 sm:flex sm:flex-wrap items-center gap-2 w-full lg:w-auto">
          <select
            aria-label="Switch Active Customer"
            value={activeClient.id}
            onChange={(e) => setActiveClientId(e.target.value)}
            className="col-span-2 bg-[#17375B] dark:bg-[#140E12] border border-[#2B4C7E] dark:border-[#4D3744] text-white text-xs rounded-lg px-2.5 py-2 sm:py-1.5 w-full sm:w-auto sm:max-w-[210px] truncate focus:outline-hidden cursor-pointer [&>option]:text-[#172B45] dark:[&>option]:text-white"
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
              className="px-2.5 py-1.5 rounded-lg bg-[#17375B] dark:bg-[#2B1D26] hover:bg-[#1E436E] dark:hover:bg-[#382632] border border-[#2B4C7E] dark:border-[#533C4A] text-white text-xs font-semibold flex items-center gap-1 cursor-pointer"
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
              className="px-3 py-1.5 rounded-lg bg-[#2563EB] dark:bg-gradient-to-r dark:from-[#8B5CF6] dark:to-[#B87D56] hover:bg-blue-500 dark:hover:opacity-95 text-white text-xs font-bold flex items-center gap-1 shadow-xs cursor-pointer"
            >
              Continue: {nextStage.shortLabel.replace(/^\d+\.\s*/, '')}
              <ArrowRight className="w-3.5 h-3.5" />
            </button>
          )}
        </div>
      </div>

      {/* 10-Stage Horizontal Navigation Stepper */}
      <nav
        aria-label="10-Stage Customer Workflow"
        className="px-3 sm:px-3.5 py-2.5 flex items-center gap-1.5 overflow-x-auto no-scrollbar snap-x bg-[var(--cb-card)]"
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
                  ? 'bg-[#10243E] dark:bg-[#8B5CF6] text-white border-[#10243E] dark:border-[#A78BFA]/60 shadow-xs font-bold'
                  : isDone
                  ? 'bg-[var(--cb-card)] text-[var(--cb-text)] border-[var(--cb-border)] hover:bg-[var(--cb-bg-subtle)]'
                  : isBlocked
                  ? 'bg-[var(--cb-error-bg)] text-[var(--cb-error-text)] border-[var(--cb-error-border)] hover:opacity-90'
                  : 'bg-[var(--cb-bg-subtle)] text-[var(--cb-text-secondary)] border-[var(--cb-border)] hover:bg-[var(--cb-surface-elevated)] hover:text-[var(--cb-text)]'
              }`}
            >
              <span
                className={`w-4 h-4 rounded-full text-[10px] font-bold flex items-center justify-center ${
                  isCurrent
                    ? 'bg-[#2563EB] dark:bg-white text-white dark:text-[#6D28D9]'
                    : isDone
                    ? 'bg-[var(--cb-surface-elevated)] text-[#059669] dark:text-[#D8A47F] border border-[var(--cb-border-strong)]'
                    : isBlocked
                    ? 'bg-[#DC2626] text-white'
                    : 'bg-[var(--cb-border-strong)] text-[var(--cb-text)]'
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

      {/* Optional merged module toolbar slot (populated by Document/Reconciliation views) */}
      <div id="cb-workspace-merged-actions" />
    </section>
  )
}
