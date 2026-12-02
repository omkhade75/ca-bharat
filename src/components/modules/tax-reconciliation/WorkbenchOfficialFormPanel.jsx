import React, { useEffect, useMemo, useState } from 'react'
import {
  ArrowDownRight,
  BookOpen,
  Check,
  ChevronDown,
  ChevronRight,
  Copy,
  Download,
  ExternalLink,
  FileSpreadsheet,
  Maximize2,
  Printer,
  Search,
  ShieldAlert,
} from 'lucide-react'
import { formatINR, formatRawPortalCopyValue } from '../../../utils/formatters'

const PREP_STATE_STYLES = {
  EXTRACTED: 'bg-emerald-50 text-emerald-700 border-emerald-200',
  CALCULATED: 'bg-sky-50 text-sky-700 border-sky-200',
  CA_CONFIRMED: 'bg-slate-900 text-white border-slate-900',
  MISSING: 'bg-rose-50 text-rose-700 border-rose-200',
  NEEDS_REVIEW: 'bg-amber-50 text-amber-800 border-amber-200',
  MANUAL_INPUT_REQUIRED: 'bg-indigo-50 text-indigo-800 border-indigo-200',
  NOT_APPLICABLE: 'bg-slate-100 text-slate-500 border-slate-200',
  UNSUPPORTED: 'bg-amber-100 text-amber-900 border-amber-300',
}

function formatMappedValue(fld) {
  const val = fld.effective_value
  if (fld.preparation_state === 'UNSUPPORTED') {
    return val && val !== 'PENDING_CA_CORPORATE_COMPUTATION' ? String(val) : 'UNSUPPORTED'
  }
  if (fld.preparation_state === 'MANUAL_INPUT_REQUIRED') {
    return val !== null && val !== undefined ? String(val) : 'MANUAL INPUT REQ.'
  }
  if (val === null || val === undefined || val === '') {
    return fld.preparation_state === 'NOT_APPLICABLE' ? 'N/A' : 'MISSING'
  }
  if (fld.value_type === 'currency') {
    const n = Number(val)
    return Number.isNaN(n) ? String(val) : formatINR(n)
  }
  if (typeof val === 'boolean') return val ? 'Yes' : 'No'
  return String(val)
}

/**
 * Right Panel for the 3-Panel ITR Preparation Workbench.
 * Presents official CBDT schedule hierarchy, exact official labels/field numbers,
 * AY 2026-27 validation references, search/incomplete filters, Next Incomplete jump,
 * single-field copy for manual portal filing, and full-width Form Mode toggle.
 */
export default function WorkbenchOfficialFormPanel({
  workbench,
  activeScheduleId = null,
  selectedFieldPath = null,
  onSelectField = null,
  onSelectSchedule = null,
  onDownloadPrepPdf = null,
  prepPdfDownloading = false,
  onDownloadFilingWorksheetPdf = null,
  worksheetPdfDownloading = false,
  onDownloadExcel = null,
  excelDownloading = false,
  onOpenPrintModal = null,
  onOpenCompleteFormMode = null,
  onClosePanel = null,
}) {
  const [copiedPath, setCopiedPath] = useState(null)
  const [searchQuery, setSearchQuery] = useState('')
  const [quickFilter, setQuickFilter] = useState('ALL') // ALL | INCOMPLETE | REVIEW | UNSUPPORTED
  const [collapsed, setCollapsed] = useState({})

  const schedules = workbench?.schedules || []
  const isCorp = Boolean(
    workbench?.computation_summary?.is_corporate_preview ||
      String(workbench?.selected_itr_form || '').toUpperCase().includes('ITR-6')
  )

  // Automatically expand active schedule when center/left navigation jumps to a schedule
  useEffect(() => {
    if (activeScheduleId) {
      setCollapsed((prev) => ({ ...prev, [activeScheduleId]: false }))
    }
  }, [activeScheduleId])

  const filteredSchedules = useMemo(() => {
    const q = searchQuery.trim().toLowerCase()
    return schedules
      .map((sch) => {
        const fields = (sch.fields || []).filter((f) => {
          const st = f.preparation_state || 'MISSING'
          if (quickFilter === 'INCOMPLETE' && !['MISSING', 'MANUAL_INPUT_REQUIRED', 'NEEDS_REVIEW'].includes(st)) {
            return false
          }
          if (quickFilter === 'REVIEW' && st !== 'NEEDS_REVIEW') {
            return false
          }
          if (quickFilter === 'UNSUPPORTED' && st !== 'UNSUPPORTED') {
            return false
          }
          if (!q) return true
          const hay = `${f.field_label || ''} ${f.official_field_number || ''} ${f.json_schema_path || ''} ${f.field_path || ''} ${sch.title || ''}`.toLowerCase()
          return hay.includes(q)
        })
        return { ...sch, visibleFields: fields }
      })
      .filter((sch) => sch.visibleFields.length > 0)
  }, [schedules, searchQuery, quickFilter])

  const firstIncompleteField = useMemo(() => {
    for (const sch of schedules) {
      for (const f of sch.fields || []) {
        if (['MISSING', 'MANUAL_INPUT_REQUIRED', 'NEEDS_REVIEW'].includes(f.preparation_state)) {
          return f
        }
      }
    }
    return null
  }, [schedules])

  const toggleAllSchedules = (shouldCollapse) => {
    const next = {}
    schedules.forEach((s) => {
      next[s.schedule_id] = shouldCollapse
    })
    setCollapsed(next)
  }

  const handleCopy = (e, fld) => {
    e.stopPropagation()
    const raw = formatRawPortalCopyValue(fld)
    if (raw && navigator?.clipboard?.writeText) {
      navigator.clipboard.writeText(raw).catch(() => {})
    }
    setCopiedPath(fld.field_path)
    setTimeout(() => setCopiedPath((prev) => (prev === fld.field_path ? null : prev)), 1500)
  }

  if (!workbench) return null

  return (
    <div
      className="bg-white rounded-2xl border border-[#E2E8F0] shadow-xs overflow-hidden flex flex-col h-full"
      data-testid="workbench-official-form-panel"
    >
      {/* Navy Official Form Header */}
      <div className="px-3.5 py-2.5 border-b border-[#17375B] bg-[#10243E] text-white flex items-center justify-between gap-2">
        <div className="min-w-0">
          <div className="flex items-center gap-1.5 flex-wrap">
            <span className="text-xs font-bold truncate">
              Right Panel · Official ITR Mapping ({workbench.selected_itr_form})
            </span>
            <span className="text-[9.5px] font-mono px-1.5 py-0.2 rounded bg-[#17375B] text-teal-200 border border-[#2B4C7E]">
              AY {workbench.assessment_year}
            </span>
          </div>
          <p className="text-[10px] text-slate-300 truncate">
            {workbench.is_ca_approved
              ? 'CA Partner Approved Reference'
              : 'Draft Internal Preparation Reference'}{' '}
            • {workbench.completeness_pct || 0}% ({workbench.populated_fields}/{workbench.applicable_fields || workbench.total_fields} applicable)
          </p>
        </div>
        <div className="flex items-center gap-1.5 shrink-0">
          {onOpenCompleteFormMode && (
            <button
              type="button"
              onClick={onOpenCompleteFormMode}
              data-testid="open-complete-form-mode-btn"
              title="Open Full-Width Official ITR Preparation Mode"
              className="px-2 py-1 rounded bg-blue-600 hover:bg-blue-500 text-white text-[10px] font-semibold inline-flex items-center gap-1 cursor-pointer"
            >
              <Maximize2 className="w-3 h-3" />
              <span>Full Form</span>
            </button>
          )}
          {onClosePanel && (
            <button
              type="button"
              onClick={onClosePanel}
              className="text-[11px] text-slate-300 hover:text-white font-medium cursor-pointer"
            >
              Hide
            </button>
          )}
        </div>
      </div>

      {/* Deliverable & Portal Action Bar */}
      <div className="p-2.5 border-b border-slate-100 bg-slate-50 flex flex-wrap items-center gap-1.5">
        {onDownloadFilingWorksheetPdf && (
          <button
            type="button"
            disabled={worksheetPdfDownloading}
            onClick={onDownloadFilingWorksheetPdf}
            data-testid="btn-download-filing-worksheet-pdf"
            className="px-2.5 py-1 rounded-md bg-[#10B981] hover:bg-emerald-600 text-white text-[10.5px] font-semibold inline-flex items-center gap-1 cursor-pointer disabled:opacity-50"
          >
            <Download className="w-3 h-3" />
            <span>{worksheetPdfDownloading ? 'PDF...' : 'Worksheet PDF'}</span>
          </button>
        )}
        {onDownloadPrepPdf && (
          <button
            type="button"
            disabled={prepPdfDownloading}
            onClick={onDownloadPrepPdf}
            data-testid="btn-download-prep-pdf"
            className="px-2.5 py-1 rounded-md bg-slate-900 hover:bg-slate-800 text-white text-[10.5px] font-semibold inline-flex items-center gap-1 cursor-pointer disabled:opacity-50"
          >
            <Download className="w-3 h-3" />
            <span>{prepPdfDownloading ? 'PDF...' : 'Prep PDF'}</span>
          </button>
        )}
        {onDownloadExcel && (
          <button
            type="button"
            disabled={excelDownloading}
            onClick={onDownloadExcel}
            className="px-2.5 py-1 rounded-md bg-white border border-slate-300 hover:bg-slate-50 text-slate-800 text-[10.5px] font-semibold inline-flex items-center gap-1 cursor-pointer"
          >
            <FileSpreadsheet className="w-3 h-3 text-emerald-700" />
            <span>Excel</span>
          </button>
        )}
        {onOpenPrintModal && (
          <button
            type="button"
            onClick={onOpenPrintModal}
            className="px-2.5 py-1 rounded-md bg-white border border-slate-300 hover:bg-slate-50 text-slate-800 text-[10.5px] font-semibold inline-flex items-center gap-1 cursor-pointer"
          >
            <Printer className="w-3 h-3" />
            <span>Print</span>
          </button>
        )}
        <a
          href="https://www.incometax.gov.in/iec/foportal/"
          target="_blank"
          rel="noopener noreferrer"
          className="px-2.5 py-1 rounded-md bg-white border border-slate-200 hover:bg-slate-100 text-slate-700 text-[10.5px] font-semibold inline-flex items-center gap-1 ml-auto"
        >
          <span>Portal</span>
          <ExternalLink className="w-3 h-3" />
        </a>
      </div>

      {/* Search, Incomplete Filters, Expand/Collapse & Next Incomplete Jump */}
      <div className="p-2.5 border-b border-slate-100 bg-white space-y-2">
        <div className="flex items-center gap-1.5">
          <div className="relative flex-1">
            <Search className="w-3.5 h-3.5 text-slate-400 absolute left-2.5 top-1/2 -translate-y-1/2" />
            <input
              type="text"
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              placeholder="Search ITR field, number or schedule..."
              data-testid="official-panel-search-input"
              className="w-full pl-7 pr-2.5 py-1 text-[11px] bg-slate-50 border border-slate-200 rounded-md focus:bg-white focus:outline-hidden focus:ring-1 focus:ring-blue-600"
            />
          </div>
          {firstIncompleteField && (
            <button
              type="button"
              data-testid="official-next-incomplete-btn"
              onClick={() => {
                if (firstIncompleteField.schedule_id) {
                  setCollapsed((prev) => ({ ...prev, [firstIncompleteField.schedule_id]: false }))
                  onSelectSchedule?.(firstIncompleteField.schedule_id)
                }
                onSelectField?.(firstIncompleteField)
              }}
              className="px-2 py-1 rounded-md bg-rose-50 hover:bg-rose-100 border border-rose-200 text-rose-800 text-[10px] font-semibold inline-flex items-center gap-1 shrink-0 cursor-pointer"
              title={`Jump to ${firstIncompleteField.field_label}`}
            >
              <ArrowDownRight className="w-3 h-3" />
              <span>Next Open</span>
            </button>
          )}
        </div>

        <div className="flex flex-wrap items-center justify-between gap-1 text-[10px]">
          <div className="flex flex-wrap items-center gap-1">
            {[
              { id: 'ALL', label: 'All' },
              { id: 'INCOMPLETE', label: 'Incomplete' },
              { id: 'REVIEW', label: 'Review' },
              ...(isCorp ? [{ id: 'UNSUPPORTED', label: 'Unsupported' }] : []),
            ].map((pill) => (
              <button
                key={pill.id}
                type="button"
                onClick={() => setQuickFilter(pill.id)}
                className={`px-2 py-0.5 rounded font-semibold border cursor-pointer ${
                  quickFilter === pill.id
                    ? 'bg-slate-900 text-white border-slate-900'
                    : 'bg-slate-50 text-slate-600 border-slate-200 hover:bg-slate-100'
                }`}
              >
                {pill.label}
              </button>
            ))}
          </div>
          <div className="flex items-center gap-1.5 text-slate-500">
            <button
              type="button"
              onClick={() => toggleAllSchedules(false)}
              className="hover:text-slate-900 font-medium cursor-pointer"
            >
              Expand
            </button>
            <span>/</span>
            <button
              type="button"
              onClick={() => toggleAllSchedules(true)}
              className="hover:text-slate-900 font-medium cursor-pointer"
            >
              Collapse
            </button>
          </div>
        </div>
      </div>

      {isCorp && (
        <div className="mx-2.5 mt-2 p-2 rounded-lg bg-amber-50 border border-amber-200 text-[10.5px] text-amber-900 flex items-start gap-1.5">
          <ShieldAlert className="w-3.5 h-3.5 text-amber-700 shrink-0 mt-0.5" />
          <span>
            <strong>ITR-6 Preview Only:</strong> Corporate P&amp;L and Part A-BS are extracted from uploaded statements. Tax Depreciation u/s 32 and MAT / Sec 115BAA require manual CA computation and are marked UNSUPPORTED.
          </span>
        </div>
      )}

      {/* Official Reference Link */}
      {workbench.official_validation_rules_url && (
        <div className="px-3 pt-2 text-[10px] text-slate-500 flex items-center justify-between gap-2">
          <span className="truncate flex items-center gap-1">
            <BookOpen className="w-3 h-3 text-blue-600 shrink-0" />
            <span>{workbench.official_schema_version}</span>
          </span>
          <a
            href={workbench.official_validation_rules_url}
            target="_blank"
            rel="noopener noreferrer"
            className="text-blue-700 hover:underline font-medium shrink-0 inline-flex items-center gap-0.5"
          >
            <span>CBDT Rules PDF</span>
            <ExternalLink className="w-2.5 h-2.5" />
          </a>
        </div>
      )}

      {/* Mapped Schedule Fields Hierarchy */}
      <div className="flex-1 overflow-y-auto p-2.5 space-y-2 max-h-[620px]">
        {filteredSchedules.length === 0 ? (
          <div className="p-6 text-center text-[11px] text-slate-500">
            No official ITR fields match the current search or filter.
          </div>
        ) : (
          filteredSchedules.map((sch) => {
            const isOpen = collapsed[sch.schedule_id] === false || (!collapsed[sch.schedule_id] && (sch.schedule_id === activeScheduleId || Boolean(searchQuery) || quickFilter !== 'ALL'))
            return (
              <div
                key={sch.schedule_id}
                className={`border rounded-lg overflow-hidden ${
                  sch.schedule_id === activeScheduleId ? 'border-slate-900' : 'border-slate-200'
                }`}
              >
                <button
                  type="button"
                  onClick={() => {
                    setCollapsed((prev) => ({ ...prev, [sch.schedule_id]: isOpen }))
                    onSelectSchedule?.(sch.schedule_id)
                  }}
                  className="w-full px-3 py-2 bg-slate-50 hover:bg-slate-100 flex items-center justify-between gap-2 text-left cursor-pointer"
                >
                  <div className="min-w-0">
                    <div className="text-[11px] font-bold text-slate-900 truncate">
                      {sch.schedule_id}: {sch.title}
                    </div>
                    <div className="text-[10px] text-slate-500 flex items-center gap-2">
                      <span>{sch.completeness_pct ?? 0}% ready</span>
                      <span>•</span>
                      <span>
                        {sch.populated_count}/{sch.applicable_count ?? sch.fields.length}
                      </span>
                      {sch.unsupported_count > 0 && (
                        <span className="text-amber-800 font-semibold">
                          • {sch.unsupported_count} unsup
                        </span>
                      )}
                    </div>
                  </div>
                  {isOpen ? (
                    <ChevronDown className="w-3.5 h-3.5 text-slate-500 shrink-0" />
                  ) : (
                    <ChevronRight className="w-3.5 h-3.5 text-slate-500 shrink-0" />
                  )}
                </button>

                {isOpen && (
                  <div className="divide-y divide-slate-100 bg-white">
                    {sch.visibleFields.map((fld) => {
                      const stateStyle =
                        PREP_STATE_STYLES[fld.preparation_state] || PREP_STATE_STYLES.MISSING
                      const isSel = selectedFieldPath === fld.field_path
                      return (
                        <div
                          key={fld.field_path}
                          onClick={() => onSelectField?.(fld)}
                          data-testid={`official-field-${fld.field_path}`}
                          className={`px-3 py-2 text-[11px] transition-colors cursor-pointer ${
                            isSel ? 'bg-amber-50/90 ring-1 ring-inset ring-amber-300' : 'hover:bg-slate-50'
                          }`}
                        >
                          <div className="flex items-start justify-between gap-2">
                            <div className="min-w-0">
                              <div className="font-semibold text-slate-800 leading-snug">
                                {fld.field_label}
                                {fld.requirement === 'MANDATORY' && (
                                  <span className="text-rose-600 ml-0.5">*</span>
                                )}
                              </div>
                              <div className="text-[9.5px] font-mono text-slate-400 truncate">
                                {fld.official_field_number ? `${fld.official_field_number} • ` : ''}
                                {fld.json_schema_path || fld.field_path}
                              </div>
                            </div>
                            <span
                              className={`text-[9px] font-semibold px-1.5 py-0.5 rounded border shrink-0 ${stateStyle}`}
                            >
                              {fld.preparation_state || 'MISSING'}
                            </span>
                          </div>

                          <div className="mt-1 flex items-center justify-between gap-2">
                            <span
                              className={`font-mono font-bold text-xs ${
                                ['MISSING', 'UNSUPPORTED', 'MANUAL_INPUT_REQUIRED'].includes(fld.preparation_state)
                                  ? 'text-rose-700'
                                  : 'text-slate-900'
                              }`}
                            >
                              {formatMappedValue(fld)}
                            </span>

                            <div className="flex items-center gap-2 shrink-0">
                              {fld.source_document_name && (
                                <span className="text-[9.5px] text-teal-700 font-medium truncate max-w-[110px]">
                                  {fld.source_document_name}
                                  {fld.source_page_number ? ` p.${fld.source_page_number}` : ''}
                                </span>
                              )}
                              {fld.effective_value !== null && fld.effective_value !== undefined && (
                                <button
                                  type="button"
                                  onClick={(e) => handleCopy(e, fld)}
                                  title="Copy raw portal value"
                                  className="p-1 rounded hover:bg-slate-200/70 text-slate-500 cursor-pointer"
                                >
                                  {copiedPath === fld.field_path ? (
                                    <Check className="w-3 h-3 text-emerald-700" />
                                  ) : (
                                    <Copy className="w-3 h-3" />
                                  )}
                                </button>
                              )}
                            </div>
                          </div>
                        </div>
                      )
                    })}
                  </div>
                )}
              </div>
            )
          })
        )}
      </div>
    </div>
  )
}
