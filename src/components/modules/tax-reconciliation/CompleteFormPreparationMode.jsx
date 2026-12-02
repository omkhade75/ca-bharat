import React, { useMemo, useState } from 'react'
import {
  ArrowDownRight,
  BookOpen,
  Check,
  ChevronDown,
  ChevronRight,
  Copy,
  Download,
  Edit3,
  ExternalLink,
  Eye,
  FileSpreadsheet,
  LayoutGrid,
  Printer,
  Search,
  ShieldAlert,
} from 'lucide-react'
import { formatINR, formatRawPortalCopyValue } from '../../../utils/formatters'

const PREP_BADGE_MAP = {
  EXTRACTED: 'bg-emerald-50 text-emerald-700 border-emerald-200',
  CALCULATED: 'bg-sky-50 text-sky-700 border-sky-200',
  CA_CONFIRMED: 'bg-slate-900 text-white border-slate-900',
  MISSING: 'bg-rose-50 text-rose-700 border-rose-200',
  NEEDS_REVIEW: 'bg-amber-50 text-amber-800 border-amber-200',
  MANUAL_INPUT_REQUIRED: 'bg-indigo-50 text-indigo-800 border-indigo-200',
  NOT_APPLICABLE: 'bg-slate-100 text-slate-500 border-slate-200',
  UNSUPPORTED: 'bg-amber-100 text-amber-900 border-amber-300',
}

function formatPortalValue(fld) {
  const val = fld.effective_value
  if (fld.preparation_state === 'UNSUPPORTED') {
    return val && val !== 'PENDING_CA_CORPORATE_COMPUTATION' ? String(val) : 'UNSUPPORTED — Manual CA Compute'
  }
  if (fld.preparation_state === 'MANUAL_INPUT_REQUIRED' && (val === null || val === undefined || val === '')) {
    return 'MANUAL INPUT REQUIRED'
  }
  if (val === null || val === undefined || val === '') {
    return fld.preparation_state === 'NOT_APPLICABLE' ? 'NOT APPLICABLE' : 'MISSING / NOT PROVIDED'
  }
  if (fld.value_type === 'currency') {
    const n = Number(val)
    return Number.isNaN(n) ? String(val) : formatINR(n)
  }
  if (typeof val === 'boolean') return val ? 'Yes' : 'No'
  return String(val)
}

/**
 * Full-Width Complete Official ITR Form Preparation Mode.
 * Follows official CBDT schedule hierarchy order so CAs can manually enter every applicable
 * schedule field into the official Income Tax portal accurately with copy helpers & proof links.
 */
export default function CompleteFormPreparationMode({
  workbench,
  onExitToStudio,
  onInspectInStudio,
  onEditField,
  onQuickVerify,
  onDownloadPrepPdf,
  prepPdfDownloading = false,
  onDownloadFilingWorksheetPdf = null,
  worksheetPdfDownloading = false,
  onDownloadExcel,
  excelDownloading = false,
  onOpenPrintModal,
}) {
  const [searchQuery, setSearchQuery] = useState('')
  const [filterMode, setFilterMode] = useState('ALL') // ALL | INCOMPLETE | REVIEW | UNSUPPORTED | POPULATED
  const [expandedMap, setExpandedMap] = useState(() => {
    const initial = {}
    ;(workbench?.schedules || []).forEach((s) => {
      initial[s.schedule_id] = true
    })
    return initial
  })
  const [copiedKey, setCopiedKey] = useState(null)
  const [focusedFieldPath, setFocusedFieldPath] = useState(null)

  const schedules = workbench?.schedules || []
  const isCorp = Boolean(
    workbench?.computation_summary?.is_corporate_preview ||
      String(workbench?.selected_itr_form || '').toUpperCase().includes('ITR-6')
  )

  const filteredSchedules = useMemo(() => {
    const q = searchQuery.trim().toLowerCase()
    return schedules
      .map((sch) => {
        const rows = (sch.fields || []).filter((f) => {
          const st = f.preparation_state || 'MISSING'
          if (filterMode === 'INCOMPLETE' && !['MISSING', 'MANUAL_INPUT_REQUIRED', 'NEEDS_REVIEW'].includes(st)) {
            return false
          }
          if (filterMode === 'REVIEW' && st !== 'NEEDS_REVIEW') {
            return false
          }
          if (filterMode === 'UNSUPPORTED' && st !== 'UNSUPPORTED') {
            return false
          }
          if (filterMode === 'POPULATED' && !['EXTRACTED', 'CALCULATED', 'CA_CONFIRMED'].includes(st)) {
            return false
          }
          if (!q) return true
          const hay = `${f.field_label || ''} ${f.official_field_number || ''} ${f.json_schema_path || ''} ${f.field_path || ''} ${sch.title || ''} ${sch.schedule_id || ''}`.toLowerCase()
          return hay.includes(q)
        })
        return { ...sch, visibleFields: rows }
      })
      .filter((sch) => sch.visibleFields.length > 0)
  }, [schedules, searchQuery, filterMode])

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

  const setAllExpanded = (val) => {
    const next = {}
    schedules.forEach((s) => {
      next[s.schedule_id] = val
    })
    setExpandedMap(next)
  }

  const handleCopyValue = (fld) => {
    const raw = formatRawPortalCopyValue(fld)
    if (raw && navigator?.clipboard?.writeText) {
      navigator.clipboard.writeText(raw).catch(() => {})
    }
    setCopiedKey(fld.field_path)
    setTimeout(() => setCopiedKey((prev) => (prev === fld.field_path ? null : prev)), 1500)
  }

  if (!workbench) return null

  return (
    <div className="space-y-4" data-testid="complete-form-preparation-mode">
      {/* Top Official Preparation Header */}
      <div className="bg-slate-900 text-white rounded-xl border border-slate-800 p-5 shadow-xs space-y-4">
        <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-4">
          <div className="space-y-1">
            <div className="flex flex-wrap items-center gap-2">
              <span className="text-[10px] font-bold uppercase tracking-wider px-2 py-0.5 rounded bg-blue-600 text-white">
                Complete Form Preparation Mode
              </span>
              <span className="text-[11px] font-mono px-2 py-0.5 rounded bg-slate-800 text-amber-300 border border-slate-700">
                {workbench.selected_itr_form} • AY {workbench.assessment_year}
              </span>
              <span className="text-[11px] font-mono text-slate-300">
                {workbench.client_name} ({workbench.client_pan})
              </span>
            </div>
            <h2 className="text-lg font-bold tracking-tight">
              Official Income Tax Portal Entry Reference &amp; Schedule Checklist
            </h2>
            <p className="text-xs text-slate-300 max-w-3xl">
              Follow schedules in official filing sequence. Copy verified values directly into the Income Tax portal. No automated portal login or submission is performed.
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2 shrink-0">
            <button
              type="button"
              onClick={onExitToStudio}
              data-testid="exit-complete-form-mode-btn"
              className="px-3 py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 border border-slate-600 text-xs font-semibold text-white inline-flex items-center gap-1.5 cursor-pointer"
            >
              <LayoutGrid className="w-3.5 h-3.5" />
              <span>Back to 3-Panel Studio</span>
            </button>
            {onDownloadFilingWorksheetPdf && (
              <button
                type="button"
                onClick={onDownloadFilingWorksheetPdf}
                disabled={worksheetPdfDownloading}
                data-testid="complete-mode-filing-worksheet-btn"
                className="px-3 py-1.5 rounded-lg bg-[#10B981] hover:bg-emerald-600 text-white text-xs font-bold inline-flex items-center gap-1.5 cursor-pointer disabled:opacity-50"
              >
                <Download className="w-3.5 h-3.5" />
                <span>{worksheetPdfDownloading ? 'Worksheet...' : 'Filing Worksheet PDF'}</span>
              </button>
            )}
            <button
              type="button"
              onClick={onDownloadPrepPdf}
              disabled={prepPdfDownloading}
              className="px-3 py-1.5 rounded-lg bg-white hover:bg-slate-100 text-slate-900 text-xs font-bold inline-flex items-center gap-1.5 cursor-pointer disabled:opacity-50"
            >
              <Download className="w-3.5 h-3.5" />
              <span>{prepPdfDownloading ? 'PDF...' : 'Prep Report PDF'}</span>
            </button>
            <button
              type="button"
              onClick={onDownloadExcel}
              disabled={excelDownloading}
              className="px-3 py-1.5 rounded-lg bg-white hover:bg-slate-100 text-slate-900 text-xs font-bold inline-flex items-center gap-1.5 cursor-pointer disabled:opacity-50"
            >
              <FileSpreadsheet className="w-3.5 h-3.5 text-emerald-700" />
              <span>Excel Workpaper</span>
            </button>
            {onOpenPrintModal && (
              <button
                type="button"
                onClick={onOpenPrintModal}
                className="px-3 py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 border border-slate-600 text-white text-xs font-semibold inline-flex items-center gap-1.5 cursor-pointer"
              >
                <Printer className="w-3.5 h-3.5" />
                <span>Print</span>
              </button>
            )}
            <a
              href="https://www.incometax.gov.in/iec/foportal/"
              target="_blank"
              rel="noopener noreferrer"
              className="px-3 py-1.5 rounded-lg bg-blue-600 hover:bg-blue-500 text-white text-xs font-bold inline-flex items-center gap-1.5"
            >
              <span>Open Official Portal</span>
              <ExternalLink className="w-3.5 h-3.5" />
            </a>
          </div>
        </div>

        {/* Readiness Progress Bar & Counters */}
        <div className="bg-slate-800/70 border border-slate-700 rounded-lg p-3.5 space-y-2">
          <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
            <span className="font-semibold text-slate-200">
              Applicable Field Readiness: {workbench.populated_fields} / {workbench.applicable_fields || workbench.total_fields} fields prepared ({workbench.completeness_pct || 0}%)
            </span>
            <div className="flex flex-wrap items-center gap-3 text-[11px] font-mono">
              <span className="text-rose-300">{workbench.missing_fields_count} Missing</span>
              <span className="text-indigo-300">{workbench.manual_input_required_count || 0} Manual CA Input</span>
              <span className="text-amber-300">{workbench.requires_review_count} Needs Review / Unsup</span>
              {isCorp && <span className="text-amber-400 font-bold">{workbench.unsupported_fields_count || 0} Unsupported Corp.</span>}
            </div>
          </div>
          <div className="w-full h-2 bg-slate-700 rounded-full overflow-hidden">
            <div
              className="h-full bg-emerald-500 transition-all"
              style={{ width: `${Math.min(100, Number(workbench.completeness_pct || 0))}%` }}
            />
          </div>
          {workbench.official_validation_rules_url && (
            <div className="flex items-center justify-between text-[11px] text-slate-300 pt-1">
              <span className="flex items-center gap-1.5">
                <BookOpen className="w-3.5 h-3.5 text-blue-400" />
                <span>Reference: {workbench.official_schema_version}</span>
              </span>
              <a
                href={workbench.official_validation_rules_url}
                target="_blank"
                rel="noopener noreferrer"
                className="text-blue-300 hover:underline inline-flex items-center gap-1"
              >
                <span>Official CBDT Validation Rules PDF</span>
                <ExternalLink className="w-3 h-3" />
              </a>
            </div>
          )}
        </div>
      </div>

      {isCorp && (
        <div className="bg-amber-50 border border-amber-300 rounded-xl p-3.5 text-xs text-amber-950 flex items-start gap-2.5">
          <ShieldAlert className="w-4 h-4 text-amber-700 shrink-0 mt-0.5" />
          <div>
            <strong>ITR-6 Corporate Preview Notice:</strong> Uncertified statutory fields (Section 32 tax depreciation, MAT u/s 115JB, Section 115BAA/115BAB election, and final tax liability) remain explicitly tagged <span className="font-mono font-bold">UNSUPPORTED</span> and are excluded from false completion percentage.
          </div>
        </div>
      )}

      {/* Search, Filter & Jump Controls */}
      <div className="bg-white rounded-xl border border-slate-200 p-3.5 shadow-xs flex flex-col xl:flex-row xl:items-center justify-between gap-3">
        <div className="flex flex-wrap flex-1 items-center gap-2 min-w-0">
          <div className="relative flex-1 min-w-[220px] max-w-md">
            <Search className="w-4 h-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
            <input
              type="text"
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              placeholder="Search schedule, official field #, label or JSON path..."
              data-testid="complete-form-search-input"
              className="w-full pl-9 pr-3 py-1.5 text-xs bg-slate-50 border border-slate-200 rounded-lg focus:bg-white focus:outline-hidden focus:ring-1 focus:ring-blue-600"
            />
          </div>
          {firstIncompleteField && (
            <button
              type="button"
              data-testid="complete-form-next-incomplete-btn"
              onClick={() => {
                if (firstIncompleteField.schedule_id) {
                  setExpandedMap((prev) => ({ ...prev, [firstIncompleteField.schedule_id]: true }))
                }
                setFocusedFieldPath(firstIncompleteField.field_path)
              }}
              className="px-3 py-1.5 rounded-lg bg-rose-50 hover:bg-rose-100 border border-rose-200 text-rose-800 text-xs font-semibold inline-flex items-center gap-1.5 shrink-0 cursor-pointer"
            >
              <ArrowDownRight className="w-3.5 h-3.5" />
              <span>Next Incomplete Field</span>
            </button>
          )}
        </div>

        <div className="flex flex-wrap items-center gap-2 text-xs shrink-0">
          {[
            { id: 'ALL', label: 'All Fields' },
            { id: 'INCOMPLETE', label: 'Incomplete / Manual' },
            { id: 'REVIEW', label: 'Review Required' },
            ...(isCorp ? [{ id: 'UNSUPPORTED', label: 'Unsupported' }] : []),
            { id: 'POPULATED', label: 'Prepared Only' },
          ].map((btn) => (
            <button
              key={btn.id}
              type="button"
              data-testid={`complete-form-filter-${btn.id}`}
              onClick={() => setFilterMode(btn.id)}
              className={`px-2.5 py-1 rounded-lg border font-semibold cursor-pointer ${
                filterMode === btn.id
                  ? 'bg-slate-900 text-white border-slate-900'
                  : 'bg-white text-slate-600 border-slate-200 hover:bg-slate-50'
              }`}
            >
              {btn.label}
            </button>
          ))}
          <button
            type="button"
            onClick={() => setAllExpanded(true)}
            className="px-2.5 py-1 rounded-lg border border-slate-200 bg-slate-50 hover:bg-slate-100 text-slate-700 font-medium cursor-pointer"
          >
            Expand All
          </button>
          <button
            type="button"
            onClick={() => setAllExpanded(false)}
            className="px-2.5 py-1 rounded-lg border border-slate-200 bg-slate-50 hover:bg-slate-100 text-slate-700 font-medium cursor-pointer"
          >
            Collapse All
          </button>
        </div>
      </div>

      {/* Full Schedule Hierarchy List */}
      <div className="space-y-3">
        {filteredSchedules.map((sch) => {
          const isOpen = expandedMap[sch.schedule_id] !== false
          return (
            <div
              key={sch.schedule_id}
              className="bg-white rounded-xl border border-slate-200 shadow-xs overflow-hidden"
              data-testid={`complete-schedule-${sch.schedule_id}`}
            >
              <button
                type="button"
                onClick={() => setExpandedMap((prev) => ({ ...prev, [sch.schedule_id]: !isOpen }))}
                className="w-full px-5 py-3 bg-slate-50 hover:bg-slate-100/80 border-b border-slate-200 flex flex-col sm:flex-row sm:items-center justify-between gap-2 text-left cursor-pointer"
              >
                <div className="flex items-center gap-2.5 min-w-0">
                  {isOpen ? (
                    <ChevronDown className="w-4 h-4 text-slate-500 shrink-0" />
                  ) : (
                    <ChevronRight className="w-4 h-4 text-slate-500 shrink-0" />
                  )}
                  <div className="min-w-0">
                    <div className="flex items-center gap-2 flex-wrap">
                      <span className="text-sm font-bold text-slate-900">{sch.title}</span>
                      <span className="text-[11px] font-mono px-2 py-0.5 rounded bg-slate-200/70 text-slate-700">
                        {sch.schedule_id}
                      </span>
                    </div>
                    <p className="text-[11px] text-slate-500 truncate">
                      {sch.official_reference_section || sch.statutory_section}
                    </p>
                  </div>
                </div>

                <div className="flex items-center gap-3 text-[11px] font-mono shrink-0">
                  <span className="px-2 py-0.5 rounded bg-emerald-50 text-emerald-800 border border-emerald-200 font-bold">
                    {sch.completeness_pct ?? 0}% ({sch.populated_count}/{sch.applicable_count ?? sch.fields.length})
                  </span>
                  {sch.missing_count > 0 && (
                    <span className="text-rose-700 font-semibold">{sch.missing_count} missing</span>
                  )}
                  {sch.manual_input_count > 0 && (
                    <span className="text-indigo-700 font-semibold">{sch.manual_input_count} manual</span>
                  )}
                  {sch.unsupported_count > 0 && (
                    <span className="text-amber-800 font-semibold">{sch.unsupported_count} unsupported</span>
                  )}
                </div>
              </button>

              {isOpen && (
                <div className="overflow-x-auto">
                  <table className="w-full text-left border-collapse text-xs">
                    <thead>
                      <tr className="bg-slate-50/70 border-b border-slate-200 text-slate-500 uppercase text-[10px] tracking-wider">
                        <th className="py-2.5 px-4">Field # / JSON Path</th>
                        <th className="py-2.5 px-3">Official Field Label</th>
                        <th className="py-2.5 px-3 text-right">Prepared Value</th>
                        <th className="py-2.5 px-3">State</th>
                        <th className="py-2.5 px-3">Source Evidence / Notes</th>
                        <th className="py-2.5 px-4 text-right">Actions</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100">
                      {sch.visibleFields.map((fld) => {
                        const badgeCls =
                          PREP_BADGE_MAP[fld.preparation_state] || PREP_BADGE_MAP.MISSING
                        const isFocused = focusedFieldPath === fld.field_path
                        return (
                          <tr
                            key={fld.field_path}
                            className={
                              isFocused
                                ? 'bg-amber-50/90 ring-1 ring-inset ring-amber-300'
                                : 'hover:bg-slate-50/60'
                            }
                          >
                            <td className="py-2.5 px-4 align-top font-mono text-[11px] text-slate-600">
                              <div className="font-bold text-slate-800">
                                {fld.official_field_number || fld.official_field_id || '—'}
                              </div>
                              <div className="text-[10px] text-slate-400 break-all max-w-[200px]">
                                {fld.json_schema_path || fld.field_path}
                              </div>
                            </td>

                            <td className="py-2.5 px-3 align-top">
                              <div className="font-semibold text-slate-900">
                                {fld.field_label}
                                {fld.requirement === 'MANDATORY' && (
                                  <span className="text-rose-600 ml-1" title="Mandatory field">*</span>
                                )}
                              </div>
                              <div className="text-[10px] text-slate-500">
                                {fld.requirement} • {fld.applicable_conditions || fld.validation_rule}
                              </div>
                            </td>

                            <td className="py-2.5 px-3 align-top text-right font-mono font-bold text-slate-900">
                              <span
                                className={
                                  ['MISSING', 'UNSUPPORTED', 'MANUAL_INPUT_REQUIRED'].includes(
                                    fld.preparation_state
                                  )
                                    ? 'text-rose-700'
                                    : 'text-slate-900'
                                }
                              >
                                {formatPortalValue(fld)}
                              </span>
                            </td>

                            <td className="py-2.5 px-3 align-top">
                              <span
                                className={`inline-block text-[10px] font-semibold px-2 py-0.5 rounded-full border ${badgeCls}`}
                              >
                                {fld.preparation_state || 'MISSING'}
                              </span>
                            </td>

                            <td className="py-2.5 px-3 align-top text-[11px] text-slate-600 max-w-xs">
                              {fld.source_document_name ? (
                                <span className="font-medium text-slate-800">
                                  {fld.source_document_name}
                                  {fld.source_page_number ? ` (Pg ${fld.source_page_number})` : ''}
                                </span>
                              ) : (
                                <span className="text-slate-400">
                                  {fld.client_question_prompt || 'Derived / Manual Reference'}
                                </span>
                              )}
                            </td>

                            <td className="py-2.5 px-4 align-top text-right">
                              <div className="inline-flex items-center gap-1">
                                {fld.effective_value !== null && fld.effective_value !== undefined && (
                                  <button
                                    type="button"
                                    data-testid={`complete-copy-${fld.field_path}`}
                                    onClick={() => handleCopyValue(fld)}
                                    title="Copy clean portal value (no currency symbol or commas)"
                                    className="px-2 py-1 rounded border border-slate-200 bg-white hover:bg-slate-100 text-[10.5px] font-semibold text-slate-700 inline-flex items-center gap-1 cursor-pointer"
                                  >
                                    {copiedKey === fld.field_path ? (
                                      <Check className="w-3 h-3 text-emerald-700" />
                                    ) : (
                                      <Copy className="w-3 h-3" />
                                    )}
                                    <span>{copiedKey === fld.field_path ? 'Copied' : 'Copy'}</span>
                                  </button>
                                )}
                                {onInspectInStudio && (
                                  <button
                                    type="button"
                                    onClick={() => onInspectInStudio(fld)}
                                    title="Open in 3-Panel Studio"
                                    className="px-2 py-1 rounded border border-slate-200 bg-white hover:bg-slate-100 text-[10.5px] font-semibold text-slate-700 inline-flex items-center gap-1 cursor-pointer"
                                  >
                                    <Eye className="w-3 h-3" />
                                    <span>Proof</span>
                                  </button>
                                )}
                                {onEditField && (
                                  <button
                                    type="button"
                                    onClick={() => onEditField(fld)}
                                    className="px-2 py-1 rounded border border-slate-200 bg-white hover:bg-slate-100 text-[10.5px] font-semibold text-slate-800 inline-flex items-center gap-1 cursor-pointer"
                                  >
                                    <Edit3 className="w-3 h-3" />
                                    <span>Edit</span>
                                  </button>
                                )}
                                {onQuickVerify && fld.preparation_state === 'NEEDS_REVIEW' && (
                                  <button
                                    type="button"
                                    onClick={() => onQuickVerify(fld)}
                                    className="px-2 py-1 rounded border border-emerald-200 bg-emerald-50 hover:bg-emerald-100 text-[10.5px] font-semibold text-emerald-800 inline-flex items-center gap-1 cursor-pointer"
                                  >
                                    <Check className="w-3 h-3" />
                                    <span>Verify</span>
                                  </button>
                                )}
                              </div>
                            </td>
                          </tr>
                        )
                      })}
                    </tbody>
                  </table>
                </div>
              )}
            </div>
          )
        })}
      </div>
    </div>
  )
}
