import React, { useCallback, useEffect, useMemo, useState } from 'react'
import {
  AlertCircle,
  AlertTriangle,
  Ban,
  Check,
  CheckCircle2,
  ClipboardList,
  Copy,
  Download,
  Edit3,
  FileCheck2,
  FileCode2,
  FileSpreadsheet,
  FileText,
  HelpCircle,
  History,
  Info,
  Lock,
  MessageSquarePlus,
  PanelLeft,
  PanelRight,
  Printer,
  RefreshCw,
  RotateCcw,
  Send,
  ShieldAlert,
  ShieldCheck,
  Upload,
} from 'lucide-react'
import { useApp } from '../../../context/AppContext'
import apiClient from '../../../services/apiClient'
import { formatINR, formatRawPortalCopyValue } from '../../../utils/formatters'
import { triggerBlobDownload } from '../../../utils/downloadHelper'
import Modal from '../../common/Modal'
import WorkbenchSourceViewer from './WorkbenchSourceViewer'
import WorkbenchOfficialFormPanel from './WorkbenchOfficialFormPanel'
import CompleteFormPreparationMode from './CompleteFormPreparationMode'

const STATUS_META = {
  AUTO_POPULATED: {
    label: 'Auto-populated',
    className: 'bg-emerald-50 text-emerald-700 border-emerald-200',
  },
  CLIENT_CONFIRMED: {
    label: 'Client-confirmed',
    className: 'bg-sky-50 text-sky-700 border-sky-200',
  },
  CA_CORRECTED: {
    label: 'CA-corrected',
    className: 'bg-slate-900 text-white border-slate-900',
  },
  REQUIRES_REVIEW: {
    label: 'Requires Review',
    className: 'bg-amber-50 text-amber-800 border-amber-200',
  },
  MISSING: {
    label: 'Missing',
    className: 'bg-rose-50 text-rose-700 border-rose-200',
  },
}

const ITR_FORM_OPTIONS = ['ITR-1', 'ITR-2', 'ITR-3', 'ITR-4', 'ITR-6']

const FILING_LIFECYCLE_STEPS = [
  { key: 'DRAFT', label: 'Draft' },
  { key: 'VALIDATION_PENDING', label: 'Validating' },
  { key: 'VALIDATION_FAILED', label: 'Validation Blocked' },
  { key: 'READY_FOR_CA_REVIEW', label: 'Partner Review' },
  { key: 'CA_APPROVED', label: 'Partner Approved' },
  { key: 'READY_FOR_FILING', label: 'Ready for Filing' },
  { key: 'EXPORTED_FOR_OFFLINE_UTILITY', label: 'Prepared Return' },
  { key: 'EXTERNALLY_SUBMITTED', label: 'Submitted Externally' },
  { key: 'AWAITING_VERIFICATION', label: 'Awaiting e-Verify' },
  { key: 'VERIFIED_ON_TIME', label: 'Verified On Time' },
  { key: 'VERIFIED_LATE', label: 'Verified Late' },
  { key: 'REJECTED', label: 'Rejected' },
]

function getLifecyclePillMeta(status) {
  switch (status) {
    case 'VERIFIED_ON_TIME':
      return 'bg-emerald-50 text-emerald-700 border-emerald-200'
    case 'VERIFIED_LATE':
      return 'bg-amber-50 text-amber-800 border-amber-300'
    case 'CA_APPROVED':
    case 'READY_FOR_FILING':
      return 'bg-emerald-50 text-emerald-800 border-emerald-200'
    case 'EXPORTED_FOR_OFFLINE_UTILITY':
    case 'EXTERNALLY_SUBMITTED':
    case 'AWAITING_VERIFICATION':
    case 'READY_FOR_CA_REVIEW':
      return 'bg-sky-50 text-sky-800 border-sky-200'
    case 'VERIFICATION_OVERDUE':
    case 'CONDONATION_PENDING':
      return 'bg-amber-50 text-amber-800 border-amber-300'
    case 'VALIDATION_FAILED':
    case 'DEFECTIVE_RETURN':
    case 'INVALID_UNVERIFIED':
    case 'REJECTED':
      return 'bg-rose-50 text-rose-700 border-rose-200'
    default:
      return 'bg-slate-100 text-slate-700 border-slate-200'
  }
}

function formatFieldDisplay(value, valueType) {
  if (value === null || value === undefined || value === '') {
    return '—'
  }
  if (valueType === 'currency') {
    const num = Number(value)
    if (!Number.isNaN(num)) {
      return formatINR(num)
    }
  }
  if (typeof value === 'boolean') {
    return value ? 'Yes' : 'No'
  }
  if (Array.isArray(value)) {
    return value
      .map((item) => (item && typeof item === 'object' ? Object.entries(item).map(([k, v]) => `${k}: ${v}`).join(', ') : String(item)))
      .join(' | ') || '—'
  }
  if (typeof value === 'object') {
    return Object.entries(value)
      .filter(([, v]) => v !== null && v !== undefined && v !== '')
      .map(([k, v]) => `${k.replace(/_/g, ' ')}: ${v}`)
      .join(' • ') || '—'
  }
  return String(value)
}

function normalizeFormCode(itrFormLabel) {
  if (!itrFormLabel) return 'ITR-1'
  return String(itrFormLabel).split(' ')[0].toUpperCase()
}

export default function ITRWorkbenchPanel({ clientId, caseId = null, onSynced = null }) {
  const { activeClientDocs = [], refreshClientArtifacts } = useApp() || {}
  const [workbench, setWorkbench] = useState(null)
  const [showSourcePanel, setShowSourcePanel] = useState(true)
  const [showOfficialPanel, setShowOfficialPanel] = useState(true)
  const [completeFormMode, setCompleteFormMode] = useState(false)
  const [selectedEvidenceField, setSelectedEvidenceField] = useState(null)
  const [copiedFieldPath, setCopiedFieldPath] = useState(null)
  const [officialItr1Summary, setOfficialItr1Summary] = useState(null)
  const [preparingOfficialItr1, setPreparingOfficialItr1] = useState(false)
  const [prepPdfDownloading, setPrepPdfDownloading] = useState(false)
  const [worksheetPdfDownloading, setWorksheetPdfDownloading] = useState(false)
  const [showPrintModal, setShowPrintModal] = useState(false)
  const [selectedFormOverride, setSelectedFormOverride] = useState(null)
  const [activeScheduleId, setActiveScheduleId] = useState(null)
  const [statusFilter, setStatusFilter] = useState('ALL')
  const [loading, setLoading] = useState(false)
  const [recalculating, setRecalculating] = useState(false)
  const [error, setError] = useState(null)
  const [bannerMessage, setBannerMessage] = useState(null)

  // Field verification / correction modal state
  const [editingField, setEditingField] = useState(null)
  const [editValue, setEditValue] = useState('')
  const [editReason, setEditReason] = useState('')
  const [editError, setEditError] = useState(null)
  const [submittingEdit, setSubmittingEdit] = useState(false)
  const [verifyingPath, setVerifyingPath] = useState(null)

  // Client clarification creation modal state
  const [clarTargetField, setClarTargetField] = useState(null)
  const [clarTitle, setClarTitle] = useState('')
  const [clarPrompt, setClarPrompt] = useState('')
  const [clarInternalNotes, setClarInternalNotes] = useState('')
  const [clarError, setClarError] = useState(null)
  const [submittingClar, setSubmittingClar] = useState(false)

  // Accept clarification state
  const [acceptingClarId, setAcceptingClarId] = useState(null)

  // Draft JSON preview modal & Excel export state
  const [draftPreview, setDraftPreview] = useState(null)
  const [previewLoading, setPreviewLoading] = useState(false)
  const [excelDownloading, setExcelDownloading] = useState(false)

  // Collapsible audit drawer
  const [showAuditHistory, setShowAuditHistory] = useState(false)

  // Phase 3: Official Schema Validation, Partner Governance & 11-State Filing Lifecycle
  const [governance, setGovernance] = useState(null)
  const [validationReport, setValidationReport] = useState(null)
  const [validatingSchema, setValidatingSchema] = useState(false)
  const [lifecycleLoading, setLifecycleLoading] = useState(false)
  const [partnerModalAction, setPartnerModalAction] = useState(null) // 'APPROVE' | 'RETURN' | 'REJECT'
  const [partnerRemarks, setPartnerRemarks] = useState('')
  const [partnerSubmitting, setPartnerSubmitting] = useState(false)
  const [showApprovalHistory, setShowApprovalHistory] = useState(false)
  const [showLifecycleLog, setShowLifecycleLog] = useState(false)

  // External portal submission + ITR-V + Verification modals/inputs
  const [showSubmissionModal, setShowSubmissionModal] = useState(false)
  const [ackNumber, setAckNumber] = useState('')
  const [submissionDate, setSubmissionDate] = useState(() => new Date().toISOString().slice(0, 10))
  const [submissionMode, setSubmissionMode] = useState('INCOME_TAX_PORTAL_OFFLINE_JSON')
  const [filingType, setFilingType] = useState('ORIGINAL_139_1')
  const [submissionRemarks, setSubmissionRemarks] = useState('')
  const [moveAwaitingVer, setMoveAwaitingVer] = useState(true)
  const [submittingExtPortal, setSubmittingExtPortal] = useState(false)
  const [uploadingAckPdf, setUploadingAckPdf] = useState(false)

  const [showVerifyModal, setShowVerifyModal] = useState(false)
  const [verifyTargetStatus, setVerifyTargetStatus] = useState('VERIFIED_ON_TIME')
  const [verifyMode, setVerifyMode] = useState('AADHAAR_OTP')
  const [verifyDate, setVerifyDate] = useState(() => new Date().toISOString().slice(0, 10))
  const [verifyTransactionId, setVerifyTransactionId] = useState('')
  const [verifyPortalConfirmed, setVerifyPortalConfirmed] = useState(false)
  const [verifyEvidenceSource, setVerifyEvidenceSource] = useState('CA_REVIEWED_ITRV_PDF_AND_PORTAL_RECEIPT')
  const [verifyLateConsequences, setVerifyLateConsequences] = useState('')
  const [verifyCondonationApproved, setVerifyCondonationApproved] = useState(false)
  const [verifyCondonationReason, setVerifyCondonationReason] = useState('')
  const [verifyCondonationDecision, setVerifyCondonationDecision] = useState('')
  const [verifyCondonationDecisionDate, setVerifyCondonationDecisionDate] = useState('')
  const [verifyCondonationEvidenceRef, setVerifyCondonationEvidenceRef] = useState('')
  const [verifyDefectNoticeRef, setVerifyDefectNoticeRef] = useState('')
  const [verifyRemarks, setVerifyRemarks] = useState('')
  const [submittingVerification, setSubmittingVerification] = useState(false)

  const syncGovernanceFromWorkbench = (data) => {
    if (data?.filing_governance) {
      setGovernance(data.filing_governance)
      if (data.filing_governance.validation_report) {
        setValidationReport(data.filing_governance.validation_report)
      }
    }
  }

  const loadWorkbench = useCallback(
    async (itrFormOpt = selectedFormOverride) => {
      if (!clientId && !caseId) return
      setLoading(true)
      setError(null)
      try {
        const data = clientId
          ? await apiClient.getWorkbenchByClient(clientId, caseId, itrFormOpt)
          : await apiClient.getWorkbenchByCase(caseId, itrFormOpt)
        setWorkbench(data)
        syncGovernanceFromWorkbench(data)
        setActiveScheduleId((prev) => {
          const exists = data?.schedules?.some((s) => s.schedule_id === prev)
          return exists ? prev : data?.schedules?.[0]?.schedule_id || null
        })
        if (onSynced) {
          onSynced(data)
        }
      } catch (err) {
        setError(err?.message || 'Unable to load Canonical ITR Workbench.')
      } finally {
        setLoading(false)
      }
    },
    [clientId, caseId, selectedFormOverride, onSynced]
  )

  useEffect(() => {
    setWorkbench(null)
    setSelectedEvidenceField(null)
    setCompleteFormMode(false)
    setError(null)
    setSelectedFormOverride(null)
    setActiveScheduleId(null)
    setBannerMessage(null)
    setGovernance(null)
    setValidationReport(null)
    loadWorkbench(null)
  }, [clientId, caseId]) // eslint-disable-line react-hooks/exhaustive-deps

  const handleFormSwitch = async (nextForm) => {
    setSelectedFormOverride(nextForm)
    await loadWorkbench(nextForm)
  }

  const handleRecalculate = async () => {
    if (!workbench?.case_id) return
    setRecalculating(true)
    setError(null)
    setBannerMessage(null)
    try {
      const updated = await apiClient.recalculateWorkbenchCase(workbench.case_id)
      setWorkbench(updated)
      syncGovernanceFromWorkbench(updated)
      setBannerMessage(
        `Recalculated schedules cleanly on snapshot v${updated.snapshot_version} (${updated.snapshot_hash?.slice(0, 10)}).`
      )
      if (onSynced) onSynced(updated)
    } catch (err) {
      setError(err?.message || 'Failed to recalculate canonical snapshot.')
    } finally {
      setRecalculating(false)
    }
  }

  const handleQuickVerify = async (field) => {
    if (!workbench?.case_id) return
    setVerifyingPath(field.field_path)
    setError(null)
    setBannerMessage(null)
    try {
      const updated = await apiClient.updateWorkbenchField(workbench.case_id, {
        fieldPath: field.field_path,
        action: 'VERIFY',
        reason: `Verified against ${field.source_document_name || 'working papers'} by CA`,
      })
      setWorkbench(updated)
      syncGovernanceFromWorkbench(updated)
      const updatedFld = (updated?.schedules || [])
        .flatMap((s) => s.fields || [])
        .find((f) => f.field_path === field.field_path)
      if (updatedFld) setSelectedEvidenceField(updatedFld)
      setBannerMessage(`Verified "${field.field_label}" on snapshot v${updated.snapshot_version}.`)
      if (onSynced) onSynced(updated)
    } catch (err) {
      setError(err?.message || `Unable to verify ${field.field_label}.`)
    } finally {
      setVerifyingPath(null)
    }
  }

  const openCorrectionModal = (field) => {
    setEditingField(field)
    setEditValue(
      field.effective_value !== null && field.effective_value !== undefined
        ? String(field.effective_value)
        : ''
    )
    setEditReason(field.correction_reason || '')
    setEditError(null)
  }

  const handleSubmitCorrection = async (e) => {
    e.preventDefault()
    if (!editingField || !workbench?.case_id) return
    if (!editReason.trim() || editReason.trim().length < 3) {
      setEditError('A statutory correction reason (minimum 3 characters) is mandatory.')
      return
    }
    let parsedValue = editValue
    if (editingField.value_type === 'currency') {
      const n = Number(editValue)
      if (editValue === '' || Number.isNaN(n)) {
        setEditError('Enter a valid non-negative numeric amount in INR.')
        return
      }
      parsedValue = n
    }

    setSubmittingEdit(true)
    setEditError(null)
    try {
      const updated = await apiClient.updateWorkbenchField(workbench.case_id, {
        fieldPath: editingField.field_path,
        action: 'CORRECT',
        value: parsedValue,
        reason: editReason.trim(),
      })
      setWorkbench(updated)
      syncGovernanceFromWorkbench(updated)
      const updatedFld = (updated?.schedules || [])
        .flatMap((s) => s.fields || [])
        .find((f) => f.field_path === editingField.field_path)
      if (updatedFld) setSelectedEvidenceField(updatedFld)
      setEditingField(null)
      setBannerMessage(
        `Saved CA correction for "${editingField.field_label}" and recalculated dependent schedules (Snapshot v${updated.snapshot_version}).`
      )
      if (onSynced) onSynced(updated)
    } catch (err) {
      setEditError(err?.message || 'Failed to save CA correction.')
    } finally {
      setSubmittingEdit(false)
    }
  }

  const openClarificationModal = (fieldOrPrompt) => {
    const fieldPath = fieldOrPrompt.field_path
    const label = fieldOrPrompt.field_label || fieldPath
    const suggestedPrompt =
      fieldOrPrompt.client_question_prompt ||
      fieldOrPrompt.prompt ||
      `Please confirm or provide supporting details for ${label}.`
    setClarTargetField(fieldOrPrompt)
    setClarTitle(`Confirm ${label}`)
    setClarPrompt(suggestedPrompt)
    setClarInternalNotes('')
    setClarError(null)
  }

  const handleCreateClarification = async (e) => {
    e.preventDefault()
    if (!clarTargetField || !workbench?.case_id) return
    if (clarTitle.trim().length < 3 || clarPrompt.trim().length < 5) {
      setClarError('Provide both a clear question title and prompt for the client.')
      return
    }
    setSubmittingClar(true)
    setClarError(null)
    try {
      await apiClient.createCaseClarification(workbench.case_id, {
        fieldPath: clarTargetField.field_path,
        questionTitle: clarTitle.trim(),
        questionPrompt: clarPrompt.trim(),
        caInternalNotes: clarInternalNotes.trim() || null,
      })
      setClarTargetField(null)
      await loadWorkbench(selectedFormOverride)
      setBannerMessage(`Clarification request "${clarTitle.trim()}" sent to the Client Portal.`)
    } catch (err) {
      setClarError(err?.message || 'Unable to create client clarification request.')
    } finally {
      setSubmittingClar(false)
    }
  }

  const handleAcceptClarification = async (clarification) => {
    if (!workbench?.case_id) return
    setAcceptingClarId(clarification.id)
    setError(null)
    try {
      const updated = await apiClient.acceptCaseClarification(workbench.case_id, clarification.id, {})
      setWorkbench(updated)
      syncGovernanceFromWorkbench(updated)
      setBannerMessage(
        `Applied client answer for "${clarification.question_title}" to canonical ITR field ${clarification.field_path}.`
      )
      if (onSynced) onSynced(updated)
    } catch (err) {
      setError(err?.message || 'Failed to apply clarification response.')
    } finally {
      setAcceptingClarId(null)
    }
  }

  const handlePreviewFilingPackage = async () => {
    if (!workbench?.client_id) return
    setPreviewLoading(true)
    setError(null)
    try {
      const pkg = await apiClient.getFilingPackage(workbench.client_id, workbench.case_id)
      setDraftPreview(pkg)
    } catch (err) {
      setError(err?.message || 'Unable to compile draft filing JSON from canonical snapshot.')
    } finally {
      setPreviewLoading(false)
    }
  }

  const handleDownloadJsonFile = () => {
    if (!draftPreview) return
    const blob = new Blob([JSON.stringify(draftPreview, null, 2)], { type: 'application/json' })
    const url = URL.createObjectURL(blob)
    const link = document.createElement('a')
    link.href = url
    link.download = `${workbench?.client_pan || 'client'}_${normalizeFormCode(workbench?.selected_itr_form)}_canonical_draft.json`
    link.click()
    URL.revokeObjectURL(url)
  }

  const handleDownloadExcel = async () => {
    if (!workbench?.client_pan) return
    setExcelDownloading(true)
    setError(null)
    try {
      const res = await apiClient.downloadExcelWorkpaperBundle(workbench.client_pan, workbench.case_id)
      const url = URL.createObjectURL(res.blob)
      const link = document.createElement('a')
      link.href = url
      link.download = res.filename || `${workbench.client_pan}_AY${workbench.assessment_year}_Workpaper.xlsx`
      link.click()
      URL.revokeObjectURL(url)
    } catch (err) {
      setError(err?.message || 'Failed to export 19-sheet Excel workpaper.')
    } finally {
      setExcelDownloading(false)
    }
  }

  const handleDownloadPrepPdf = async () => {
    if (!workbench?.case_id) return
    setPrepPdfDownloading(true)
    setError(null)
    try {
      const formCode = normalizeFormCode(selectedFormOverride || workbench.selected_itr_form)
      if (formCode === 'ITR-1' && workbench.client_id) {
        const res = await apiClient.downloadItr1PreparedPdf(workbench.client_id, workbench.case_id)
        triggerBlobDownload(res.blob, res.filename || 'ITR_1_Prepared.pdf')
        refreshClientArtifacts?.(workbench.client_id, workbench.case_id)
      } else {
        const res = await apiClient.downloadPreparationPdf(workbench.case_id, selectedFormOverride)
        triggerBlobDownload(res.blob, res.filename || `CA_ITR_Preparation_Report_${workbench.client_pan}.pdf`)
      }
    } catch (err) {
      setError(err?.message || 'Failed to generate Final CA ITR Preparation PDF Report.')
    } finally {
      setPrepPdfDownloading(false)
    }
  }

  const handlePrepareOfficialItr1Package = async () => {
    if (!workbench?.client_id) return
    setPreparingOfficialItr1(true)
    setError(null)
    setBannerMessage(null)
    try {
      const res = await apiClient.prepareOfficialItr1(workbench.client_id, {
        caseId: workbench.case_id,
        assessmentYear: workbench.assessment_year,
      })
      setOfficialItr1Summary(res)
      refreshClientArtifacts?.(workbench.client_id, workbench.case_id)
      setBannerMessage(
        `Prepared Official ITR-1 outputs in 07_itr_preparation/ (${res?.summary?.populated_fields ?? 0}/${res?.summary?.total_inventory_entries ?? 542} inventory nodes).`
      )
    } catch (err) {
      setError(err?.message || 'Unable to generate Official ITR-1 Preparation outputs.')
    } finally {
      setPreparingOfficialItr1(false)
    }
  }

  const handleCopyFieldValue = (e, fld) => {
    e.stopPropagation()
    const raw = formatRawPortalCopyValue(fld)
    if (raw && navigator?.clipboard?.writeText) {
      navigator.clipboard.writeText(raw).catch(() => {})
    }
    setCopiedFieldPath(fld.field_path)
    setTimeout(() => setCopiedFieldPath((prev) => (prev === fld.field_path ? null : prev)), 1400)
  }

  const handleDownloadFilingWorksheetPdf = async () => {
    if (!workbench?.case_id) return
    setWorksheetPdfDownloading(true)
    setError(null)
    try {
      const res = await apiClient.downloadFilingWorksheetPdf(workbench.case_id, selectedFormOverride)
      const url = URL.createObjectURL(res.blob)
      const link = document.createElement('a')
      link.href = url
      link.download = res.filename || `Filing_Worksheet_${workbench.client_pan}.pdf`
      link.click()
      URL.revokeObjectURL(url)
    } catch (err) {
      setError(err?.message || 'Failed to generate Concise Field-by-Field Filing Worksheet PDF.')
    } finally {
      setWorksheetPdfDownloading(false)
    }
  }

  const handleValidateOfficialSchema = async () => {
    if (!workbench?.case_id) return
    setValidatingSchema(true)
    setError(null)
    setBannerMessage(null)
    try {
      const res = await apiClient.validateWorkbenchPackage(workbench.case_id)
      setGovernance(res.governance)
      setValidationReport(res.validation_report)
      setBannerMessage(
        res.official_schema_verified
          ? `Official CBDT Draft-04 schema PASSED (${res.package_version}, checksum ${res.package_checksum?.slice(0, 12)}...).`
          : `Official validation found issues: ${res.validation_report?.ca_readable_summary || 'See validation report below.'}`
      )
      await loadWorkbench(selectedFormOverride)
    } catch (err) {
      setError(err?.message || 'Official CBDT schema validation request failed.')
    } finally {
      setValidatingSchema(false)
    }
  }

  const handleRefreshLifecycle = async () => {
    if (!workbench?.case_id) return
    setLifecycleLoading(true)
    setError(null)
    try {
      const gov = await apiClient.getFilingLifecycle(workbench.case_id)
      setGovernance(gov)
      if (gov?.validation_report) setValidationReport(gov.validation_report)
    } catch (err) {
      setError(err?.message || 'Failed to refresh filing lifecycle state.')
    } finally {
      setLifecycleLoading(false)
    }
  }

  const handleSubmitForPartnerReview = async () => {
    if (!workbench?.case_id) return
    setPartnerSubmitting(true)
    setError(null)
    setBannerMessage(null)
    try {
      const res = await apiClient.submitCaseForPartnerReview(
        workbench.case_id,
        'Schedules verified against canonical records and submitted for CA Partner review.'
      )
      setGovernance(res.governance)
      if (res.workbench) {
        setWorkbench(res.workbench)
        syncGovernanceFromWorkbench(res.workbench)
      }
      setBannerMessage('Return validated and moved to READY_FOR_CA_REVIEW for CA Partner sign-off.')
      if (onSynced) onSynced(res.workbench || workbench)
    } catch (err) {
      setError(err?.message || 'Unable to submit return for Partner review.')
    } finally {
      setPartnerSubmitting(false)
    }
  }

  const handlePartnerDecision = async (e) => {
    e.preventDefault()
    if (!workbench?.case_id || !partnerModalAction) return
    if (!partnerRemarks.trim()) {
      setError('Mandatory audit remarks are required for CA Partner governance decisions.')
      return
    }
    setPartnerSubmitting(true)
    setError(null)
    setBannerMessage(null)
    try {
      let res
      if (partnerModalAction === 'APPROVE') {
        res = await apiClient.partnerApproveCase(workbench.case_id, partnerRemarks.trim())
      } else if (partnerModalAction === 'RETURN') {
        res = await apiClient.partnerReturnCase(workbench.case_id, partnerRemarks.trim())
      } else {
        res = await apiClient.partnerRejectCase(workbench.case_id, partnerRemarks.trim())
      }
      setGovernance(res.governance)
      if (res.workbench) {
        setWorkbench(res.workbench)
        syncGovernanceFromWorkbench(res.workbench)
      }
      setPartnerModalAction(null)
      setPartnerRemarks('')
      setBannerMessage(
        partnerModalAction === 'APPROVE'
          ? `CA Partner approval bound to Snapshot v${res.governance?.snapshot_version} (${res.governance?.package_checksum?.slice(0, 12)}...).`
          : `Partner decision (${res.governance?.filing_status}) recorded.`
      )
      if (onSynced) onSynced(res.workbench || workbench)
    } catch (err) {
      setError(err?.message || 'Partner governance action failed.')
    } finally {
      setPartnerSubmitting(false)
    }
  }

  const handleReleaseReadyForFiling = async () => {
    if (!workbench?.case_id) return
    setLifecycleLoading(true)
    setError(null)
    try {
      const gov = await apiClient.markCaseReadyForFiling(workbench.case_id)
      setGovernance(gov)
      setBannerMessage('Package checksum verified. Status transitioned to READY_FOR_FILING.')
    } catch (err) {
      setError(err?.message || 'Failed to release return for filing.')
    } finally {
      setLifecycleLoading(false)
    }
  }

  const handleExportOfflineJson = async () => {
    if (!workbench?.case_id) return
    setLifecycleLoading(true)
    setError(null)
    try {
      const res = await apiClient.exportOfflineUtilityJson(workbench.case_id)
      const url = URL.createObjectURL(res.blob)
      const link = document.createElement('a')
      link.href = url
      link.download = res.filename
      link.click()
      URL.revokeObjectURL(url)
      const gov = await apiClient.getFilingLifecycle(workbench.case_id)
      setGovernance(gov)
      setBannerMessage(
        `Official CBDT JSON downloaded (${res.filename}). Lifecycle moved to EXPORTED_FOR_OFFLINE_UTILITY — upload on incometax.gov.in and record Acknowledgement Number.`
      )
    } catch (err) {
      setError(err?.message || 'Official offline JSON export failed.')
    } finally {
      setLifecycleLoading(false)
    }
  }

  const handleRecordExternalSubmission = async (e) => {
    e.preventDefault()
    if (!workbench?.case_id) return
    setSubmittingExtPortal(true)
    setError(null)
    try {
      const gov = await apiClient.recordExternalSubmission(workbench.case_id, {
        acknowledgement_number: ackNumber.trim(),
        submission_date: submissionDate,
        submission_mode: submissionMode,
        filing_type: filingType,
        remarks: submissionRemarks.trim(),
        move_to_awaiting_verification: moveAwaitingVer,
      })
      setGovernance(gov)
      setShowSubmissionModal(false)
      setBannerMessage(
        `External portal submission recorded (Ack No: ${ackNumber.trim()}). Current state: ${gov.filing_status}.`
      )
      await loadWorkbench(selectedFormOverride)
    } catch (err) {
      setError(err?.message || 'Failed to record external portal submission.')
    } finally {
      setSubmittingExtPortal(false)
    }
  }

  const handleUploadAckPdf = async (e) => {
    const file = e.target.files?.[0]
    if (!file || !workbench?.case_id) return
    setUploadingAckPdf(true)
    setError(null)
    try {
      const gov = await apiClient.uploadAcknowledgementPdf(workbench.case_id, file)
      setGovernance(gov)
      setBannerMessage(
        `Uploaded ITR-V Acknowledgement PDF (${gov.acknowledgement?.itrv_file_name}, SHA-256 ${gov.acknowledgement?.itrv_file_sha256?.slice(0, 12)}...).`
      )
    } catch (err) {
      setError(err?.message || 'Failed to attach ITR-V acknowledgement PDF.')
    } finally {
      setUploadingAckPdf(false)
      e.target.value = ''
    }
  }

  const handleRecordVerification = async (e) => {
    e.preventDefault()
    if (!workbench?.case_id) return
    setSubmittingVerification(true)
    setError(null)
    try {
      const gov = await apiClient.recordVerificationStatus(workbench.case_id, {
        target_status: verifyTargetStatus,
        verification_mode: verifyMode,
        verification_date: verifyDate,
        transaction_id: verifyTransactionId.trim() || undefined,
        portal_outcome_confirmed: verifyPortalConfirmed,
        evidence_source: verifyEvidenceSource,
        late_filing_consequences: verifyLateConsequences.trim() || undefined,
        condonation_approved: verifyCondonationApproved,
        condonation_reason: verifyCondonationReason.trim() || undefined,
        condonation_decision: verifyCondonationDecision.trim() || undefined,
        condonation_decision_date: verifyCondonationDecisionDate.trim() || undefined,
        condonation_evidence_ref: verifyCondonationEvidenceRef.trim() || undefined,
        defect_notice_ref: verifyDefectNoticeRef.trim() || undefined,
        remarks: verifyRemarks.trim(),
      })
      setGovernance(gov)
      setShowVerifyModal(false)
      setBannerMessage(`Return verification status updated cleanly to ${gov.filing_status}.`)
    } catch (err) {
      setError(err?.message || 'Failed to record verification outcome.')
    } finally {
      setSubmittingVerification(false)
    }
  }

  const activeSchedule = useMemo(() => {
    if (!workbench?.schedules?.length) return null
    return workbench.schedules.find((s) => s.schedule_id === activeScheduleId) || workbench.schedules[0]
  }, [workbench, activeScheduleId])

  const filteredFields = useMemo(() => {
    if (!activeSchedule?.fields) return []
    if (statusFilter === 'ALL') return activeSchedule.fields
    return activeSchedule.fields.filter((f) => f.field_status === statusFilter)
  }, [activeSchedule, statusFilter])

  const compSummary = workbench?.computation_summary || {}
  const chosenRegimeKey =
    workbench?.recommended_regime === 'OLD_REGIME' ? 'old_regime' : 'new_regime'
  const activeRegimeMetrics = compSummary[chosenRegimeKey] || compSummary.new_regime || {}

  if (!clientId && !caseId) {
    return (
      <div className="bg-white rounded-xl border border-slate-200 p-8 text-center">
        <ClipboardList className="w-8 h-8 text-slate-400 mx-auto mb-3" />
        <h3 className="text-sm font-semibold text-slate-900">No Taxpayer Selected</h3>
        <p className="text-xs text-slate-500 mt-1">
          Select a taxpayer from the sidebar or Firm &amp; Clients directory to open the schedule-by-schedule ITR Preparation Workbench.
        </p>
      </div>
    )
  }

  if (loading && !workbench) {
    return (
      <div className="bg-white rounded-xl border border-slate-200 p-8 text-center">
        <RefreshCw className="w-6 h-6 text-slate-500 animate-spin mx-auto mb-2.5" />
        <p className="text-xs font-medium text-slate-700">
          Compiling Canonical Tax Snapshot &amp; Applicable ITR Schedules...
        </p>
      </div>
    )
  }

  if (error && !workbench) {
    return (
      <div className="bg-rose-50 border border-rose-200 rounded-xl p-6 text-xs text-rose-900 space-y-3">
        <div className="flex items-start gap-2.5">
          <AlertCircle className="w-4 h-4 text-rose-600 shrink-0 mt-0.5" />
          <div>
            <p className="font-semibold">Unable to Load ITR Preparation Workbench</p>
            <p className="text-rose-800 mt-1">{error}</p>
          </div>
        </div>
        <button
          type="button"
          onClick={() => loadWorkbench(selectedFormOverride)}
          className="px-3 py-1.5 rounded-lg bg-slate-900 text-white font-semibold inline-flex items-center gap-1.5 cursor-pointer"
        >
          <RefreshCw className="w-3.5 h-3.5" />
          <span>Retry Workbench Sync</span>
        </button>
      </div>
    )
  }

  if (!workbench) return null

  const currentFormCode = normalizeFormCode(workbench.selected_itr_form)
  const effectiveGovernance = governance || workbench.filing_governance || null
  const filingStatus = effectiveGovernance?.filing_status || workbench.filing_status || 'DRAFT'
  const activeValidationReport = validationReport || effectiveGovernance?.validation_report || null
  const isOfficialSchemaVerified = Boolean(
    effectiveGovernance?.official_schema_verified ||
      activeValidationReport?.official_schema_verified ||
      workbench.official_xsd_verified
  )
  const sessionRole = apiClient.getSession()?.role || 'CA_PARTNER'
  const isPartner = sessionRole === 'CA_PARTNER'
  const validationIssues = activeValidationReport?.issues || []

  return (
    <div className="space-y-5" data-testid="itr-workbench-panel">
      {/* Header & Controls */}
      <div className="bg-white rounded-2xl border border-[#E2E8F0] shadow-xs p-5">
        <div className="space-y-3">
          <div className="space-y-1.5">
            <div className="flex flex-wrap items-center gap-2">
              <span className="px-2.5 py-0.5 rounded-md bg-[#10243E] text-white text-[11px] font-bold tracking-wide">
                {workbench.selected_itr_form}
              </span>
              <span className="px-2.5 py-0.5 rounded-md bg-[#F5F7FB] text-[#172B45] border border-[#E2E8F0] text-[11px] font-medium">
                AY {workbench.assessment_year}
              </span>
              <span
                data-testid="official-schema-badge"
                className={`px-2.5 py-0.5 rounded-md border text-[11px] font-medium ${
                  isOfficialSchemaVerified
                    ? 'bg-emerald-50 text-emerald-800 border-emerald-200'
                    : 'bg-amber-50 text-amber-800 border-amber-200'
                }`}
              >
                {isOfficialSchemaVerified
                  ? 'Official ITR Format Checked'
                  : 'Draft ITR Preview'}
              </span>
              <span
                data-testid="filing-lifecycle-status-badge"
                className={`px-2.5 py-0.5 rounded-md border text-[11px] font-bold ${getLifecyclePillMeta(filingStatus)}`}
              >
                {filingStatus}
              </span>
            </div>
            <h2 className="text-lg sm:text-xl font-extrabold text-[#10243E] font-display">
              Prepare ITR · {workbench.client_name} ({workbench.client_pan})
            </h2>
            <p className="text-xs text-[#64748B]">
              Check every figure beside your client files, fill missing details, and download Worksheet PDF or Excel when ready.
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2 pt-2 border-t border-slate-100">
            <label className="text-[11px] font-medium text-slate-500 flex items-center gap-1.5">
              <span>Form:</span>
              <select
                aria-label="Select ITR Form Schedules"
                value={currentFormCode}
                onChange={(e) => handleFormSwitch(e.target.value)}
                className="bg-slate-50 border border-slate-300 rounded-lg px-2.5 py-1.5 text-xs font-semibold text-slate-800 focus:outline-hidden"
              >
                {ITR_FORM_OPTIONS.map((code) => (
                  <option key={code} value={code}>
                    {code === 'ITR-6' ? 'ITR-6 (Corporate Preview)' : code}
                  </option>
                ))}
              </select>
            </label>

            <button
              type="button"
              onClick={() => setCompleteFormMode((v) => !v)}
              data-testid="toggle-complete-form-mode-btn"
              className={`px-2.5 py-1.5 rounded-lg border text-xs font-semibold inline-flex items-center gap-1 cursor-pointer ${
                completeFormMode
                  ? 'bg-blue-600 text-white border-blue-600'
                  : 'bg-white text-slate-700 border-slate-300 hover:bg-slate-50'
              }`}
            >
              <ClipboardList className="w-3.5 h-3.5" />
              <span>{completeFormMode ? 'Back to 3-Panel View' : 'Full Screen Form'}</span>
            </button>

            <button
              type="button"
              onClick={() => {
                setCompleteFormMode(false)
                setShowSourcePanel((v) => !v)
              }}
              data-testid="toggle-source-panel-btn"
              className={`px-2.5 py-1.5 rounded-lg border text-xs font-semibold inline-flex items-center gap-1 cursor-pointer ${
                !completeFormMode && showSourcePanel
                  ? 'bg-slate-900 text-white border-slate-900'
                  : 'bg-white text-slate-700 border-slate-300 hover:bg-slate-50'
              }`}
            >
              <PanelLeft className="w-3.5 h-3.5" />
              <span>Client Docs</span>
            </button>

            <button
              type="button"
              onClick={() => {
                setCompleteFormMode(false)
                setShowOfficialPanel((v) => !v)
              }}
              data-testid="toggle-official-panel-btn"
              className={`px-2.5 py-1.5 rounded-lg border text-xs font-semibold inline-flex items-center gap-1 cursor-pointer ${
                !completeFormMode && showOfficialPanel
                  ? 'bg-slate-900 text-white border-slate-900'
                  : 'bg-white text-slate-700 border-slate-300 hover:bg-slate-50'
              }`}
            >
              <PanelRight className="w-3.5 h-3.5" />
              <span>ITR Form View</span>
            </button>

            <button
              type="button"
              onClick={handleRecalculate}
              disabled={recalculating}
              data-testid="workbench-recalculate-btn"
              className="px-3 py-1.5 rounded-lg bg-white hover:bg-slate-50 border border-slate-300 text-xs font-semibold text-slate-800 inline-flex items-center gap-1.5 cursor-pointer disabled:opacity-50"
            >
              <RefreshCw className={`w-3.5 h-3.5 ${recalculating ? 'animate-spin' : ''}`} />
              <span>{recalculating ? 'Recalculating...' : 'Recalculate'}</span>
            </button>

            <button
              type="button"
              onClick={handleDownloadFilingWorksheetPdf}
              disabled={worksheetPdfDownloading}
              data-testid="workbench-filing-worksheet-pdf-btn"
              className="px-3 py-1.5 rounded-lg bg-[#10B981] hover:bg-emerald-600 text-xs font-semibold text-white inline-flex items-center gap-1.5 cursor-pointer disabled:opacity-50"
            >
              <Download className="w-3.5 h-3.5" />
              <span>{worksheetPdfDownloading ? 'Worksheet...' : 'Worksheet PDF'}</span>
            </button>

            <button
              type="button"
              onClick={handleDownloadPrepPdf}
              disabled={prepPdfDownloading}
              data-testid="workbench-prep-pdf-btn"
              className="px-3 py-1.5 rounded-lg bg-white hover:bg-slate-50 border border-slate-300 text-xs font-semibold text-slate-800 inline-flex items-center gap-1.5 cursor-pointer disabled:opacity-50"
            >
              <Download className="w-3.5 h-3.5" />
              <span>{prepPdfDownloading ? 'PDF...' : 'Summary PDF'}</span>
            </button>

            <button
              type="button"
              onClick={handlePreviewFilingPackage}
              disabled={previewLoading}
              data-testid="workbench-preview-json-btn"
              className="px-3 py-1.5 rounded-lg bg-white hover:bg-slate-50 border border-slate-300 text-xs font-semibold text-slate-800 inline-flex items-center gap-1.5 cursor-pointer disabled:opacity-50"
            >
              <FileCode2 className="w-3.5 h-3.5" />
              <span>{previewLoading ? 'Loading...' : 'Return Preview'}</span>
            </button>

            <button
              type="button"
              onClick={handleDownloadExcel}
              disabled={excelDownloading}
              data-testid="workbench-export-excel-btn"
              className="px-3 py-1.5 rounded-lg bg-slate-900 hover:bg-slate-800 text-xs font-semibold text-white inline-flex items-center gap-1.5 cursor-pointer disabled:opacity-50"
            >
              <FileSpreadsheet className="w-3.5 h-3.5" />
              <span>{excelDownloading ? 'Generating...' : 'Excel Sheet'}</span>
            </button>
          </div>
        </div>

        {/* Metrics Strip */}
        <div className="grid grid-cols-2 lg:grid-cols-4 gap-3 mt-4 pt-4 border-t border-slate-100">
          <div className="bg-slate-50 border border-slate-200 rounded-lg p-3">
            <div className="text-[11px] font-medium text-slate-500">Fields Filled</div>
            <div className="mt-1 flex items-baseline justify-between">
              <span className="text-base font-bold text-slate-900 font-mono">
                {workbench.populated_fields} / {workbench.applicable_fields || workbench.total_fields}
              </span>
              <span className="text-xs font-semibold text-emerald-700">
                {Math.round(workbench.completeness_pct || 0)}% ready
              </span>
            </div>
          </div>

          <div className="bg-slate-50 border border-slate-200 rounded-lg p-3">
            <div className="text-[11px] font-medium text-slate-500">Missing Details</div>
            <div className="mt-1 flex items-baseline justify-between">
              <span className="text-base font-bold text-slate-900 font-mono">
                {Number(workbench.missing_fields_count || 0) + Number(workbench.manual_input_required_count || 0)}
              </span>
              <span className="text-[11px] text-rose-700 font-medium">
                {workbench.missing_fields_count + (workbench.manual_input_required_count || 0) > 0
                  ? 'Needs details'
                  : 'All filled'}
              </span>
            </div>
          </div>

          <div className="bg-slate-50 border border-slate-200 rounded-lg p-3">
            <div className="text-[11px] font-medium text-slate-500">Need CA Check</div>
            <div className="mt-1 flex items-baseline justify-between">
              <span className="text-base font-bold text-slate-900">{workbench.requires_review_count}</span>
              <span className="text-[11px] text-amber-700 font-medium">
                {workbench.requires_review_count > 0 ? 'Verify or edit' : 'All checked'}
              </span>
            </div>
          </div>

          <div className="bg-slate-50 border border-slate-200 rounded-lg p-3">
            <div className="text-[11px] font-medium text-slate-500">
              {compSummary.is_corporate_preview
                ? 'Corporate Tax Liability (Preview)'
                : Number(activeRegimeMetrics.refund_amount || 0) > 0
                ? 'Estimated Net Refund'
                : 'Estimated Net Tax Payable'}
            </div>
            <div className="mt-1 flex items-baseline justify-between">
              <span className="text-base font-bold text-slate-900 font-mono">
                {compSummary.is_corporate_preview
                  ? 'Pending CA Input'
                  : Number(activeRegimeMetrics.refund_amount || 0) > 0
                  ? formatINR(activeRegimeMetrics.refund_amount)
                  : formatINR(activeRegimeMetrics.tax_due_amount || activeRegimeMetrics.total_tax_liability || 0)}
              </span>
              <span className="text-[11px] text-slate-600 font-medium">
                {compSummary.is_corporate_preview
                  ? 'Sec 32 / 115BAA / MAT'
                  : workbench.recommended_regime === 'OLD_REGIME'
                  ? 'Old Regime'
                  : 'New 115BAC'}
              </span>
            </div>
          </div>
        </div>
      </div>

      {/* Status / Error Alerts */}
      {bannerMessage && (
        <div className="cb-card px-4 py-3 text-xs text-[var(--cb-text)] flex items-center justify-between gap-3">
          <div className="flex items-center gap-2">
            <CheckCircle2 className="w-4 h-4 text-emerald-600 dark:text-[#D8A47F] shrink-0" />
            <span>{bannerMessage}</span>
          </div>
          <button
            type="button"
            onClick={() => setBannerMessage(null)}
            className="text-[var(--cb-royal)] hover:underline font-medium cursor-pointer"
          >
            Dismiss
          </button>
        </div>
      )}

      {error && (
        <div className="bg-rose-50 border border-rose-200 rounded-xl px-4 py-3 text-xs text-rose-900 flex items-center justify-between gap-3">
          <div className="flex items-center gap-2">
            <AlertTriangle className="w-4 h-4 text-rose-600 shrink-0" />
            <span>{error}</span>
          </div>
          <button
            type="button"
            onClick={() => setError(null)}
            className="text-rose-700 hover:underline font-medium cursor-pointer"
          >
            Dismiss
          </button>
        </div>
      )}

      {workbench.validation_errors?.length > 0 && (
        <div className="cb-card p-4 text-xs text-[var(--cb-text)]">
          <div className="flex items-center gap-2 font-semibold mb-1.5">
            <ShieldAlert className="w-4 h-4 text-amber-600" />
            <span>Items to Check ({workbench.validation_errors.length})</span>
          </div>
          <ul className="list-disc pl-5 space-y-0.5 text-[var(--cb-text-secondary)]">
            {workbench.validation_errors.slice(0, 6).map((msg, idx) => (
              <li key={idx}>{msg}</li>
            ))}
          </ul>
        </div>
      )}

      {completeFormMode ? (
        <CompleteFormPreparationMode
          workbench={workbench}
          onExitToStudio={() => setCompleteFormMode(false)}
          onInspectInStudio={(fld) => {
            setSelectedEvidenceField(fld)
            if (fld.schedule_id) setActiveScheduleId(fld.schedule_id)
            setShowSourcePanel(true)
            setShowOfficialPanel(true)
            setCompleteFormMode(false)
          }}
          onEditField={openCorrectionModal}
          onQuickVerify={handleQuickVerify}
          onDownloadPrepPdf={handleDownloadPrepPdf}
          prepPdfDownloading={prepPdfDownloading}
          onDownloadFilingWorksheetPdf={handleDownloadFilingWorksheetPdf}
          worksheetPdfDownloading={worksheetPdfDownloading}
          onDownloadExcel={handleDownloadExcel}
          excelDownloading={excelDownloading}
          onOpenPrintModal={() => setShowPrintModal(true)}
        />
      ) : (
        /* Main 3-Panel Side-by-Side Workbench (Left Proof | Center Extracted Fields & Governance | Right Official ITR Form) */
        <div className="grid grid-cols-1 xl:grid-cols-12 gap-4 items-start" data-testid="workbench-3panel-grid">
        {showSourcePanel && (
          <div className="xl:col-span-3 xl:sticky xl:top-4">
            <WorkbenchSourceViewer
              documents={activeClientDocs}
              selectedField={selectedEvidenceField}
              onClosePanel={() => setShowSourcePanel(false)}
            />
          </div>
        )}

        <div
          className={
            showSourcePanel && showOfficialPanel
              ? 'xl:col-span-5 space-y-4'
              : showSourcePanel
              ? 'xl:col-span-9 space-y-5'
              : showOfficialPanel
              ? 'xl:col-span-8 space-y-5'
              : 'xl:col-span-12 space-y-5'
          }
        >
          <div className={showSourcePanel && showOfficialPanel ? 'space-y-4' : 'grid grid-cols-1 lg:grid-cols-12 gap-5 items-start'}>
            {/* Schedule Navigation + Computation Summary */}
            <div className={showSourcePanel && showOfficialPanel ? 'space-y-4' : 'lg:col-span-4 space-y-5'}>
              <div className="bg-white rounded-2xl border border-[#E2E8F0] shadow-xs p-4">
                <div className="flex items-center justify-between mb-3">
                  <h3 className="text-xs font-bold uppercase tracking-wider text-[#10243E]">
                    ITR Sections ({workbench.schedules.length})
                  </h3>
                  <span className="text-[10.5px] font-medium text-[#64748B]">Click to check</span>
                </div>
                <div
                  className={showSourcePanel && showOfficialPanel ? 'flex flex-wrap gap-1.5' : 'space-y-2'}
                  role="tablist"
                  aria-label="ITR Schedules"
                >
              {workbench.schedules.map((sch) => {
                const isActive = activeSchedule?.schedule_id === sch.schedule_id
                return (
                  <button
                    key={sch.schedule_id}
                    type="button"
                    role="tab"
                    aria-selected={isActive}
                    data-testid={`schedule-tab-${sch.schedule_id}`}
                    onClick={() => setActiveScheduleId(sch.schedule_id)}
                    className={`w-full text-left p-3 rounded-xl border transition-colors cursor-pointer ${
                      isActive
                        ? 'bg-[#10243E] text-white border-[#10243E]'
                        : 'bg-white hover:bg-[#F5F7FB] text-[#172B45] border-[#E2E8F0]'
                    }`}
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="text-xs font-bold">{sch.title}</span>
                    </div>
                    <div
                      className={`text-[11px] mt-0.5 ${
                        isActive ? 'text-slate-300' : 'text-slate-500'
                      }`}
                    >
                      {sch.statutory_section}
                    </div>
                    <div className="flex flex-wrap items-center gap-1.5 mt-2 text-[10px] font-medium">
                      <span
                        className={`px-1.5 py-0.5 rounded ${
                          isActive
                            ? 'bg-emerald-500/20 text-emerald-200'
                            : 'bg-emerald-50 text-emerald-700'
                        }`}
                      >
                        {sch.populated_count} populated
                      </span>
                      {sch.missing_count > 0 && (
                        <span
                          className={`px-1.5 py-0.5 rounded ${
                            isActive
                              ? 'bg-rose-500/20 text-rose-200'
                              : 'bg-rose-50 text-rose-700'
                          }`}
                        >
                          {sch.missing_count} missing
                        </span>
                      )}
                      {sch.review_count > 0 && (
                        <span
                          className={`px-1.5 py-0.5 rounded ${
                            isActive
                              ? 'bg-amber-500/20 text-amber-200'
                              : 'bg-amber-50 text-amber-800'
                          }`}
                        >
                          {sch.review_count} review
                        </span>
                      )}
                      {sch.corrected_count > 0 && (
                        <span
                          className={`px-1.5 py-0.5 rounded ${
                            isActive ? 'bg-slate-700 text-slate-100' : 'bg-slate-100 text-slate-700'
                          }`}
                        >
                          {sch.corrected_count} edited
                        </span>
                      )}
                    </div>
                  </button>
                )
              })}
            </div>
          </div>

          {/* Live Canonical Computation Summary */}
          <div className="bg-white rounded-xl border border-slate-200 shadow-xs p-4 space-y-3" data-testid="workbench-computation-summary">
            <div className="flex items-center justify-between">
              <h3 className="text-xs font-bold uppercase tracking-wider text-slate-500">
                Computation Summary
              </h3>
              <span className="text-[11px] font-semibold text-slate-700">
                {compSummary.is_corporate_preview
                  ? 'Corporate Preview'
                  : workbench.recommended_regime === 'OLD_REGIME'
                  ? 'Old Regime'
                  : 'New Regime (115BAC)'}
              </span>
            </div>

            <div className="space-y-1.5 text-xs border-t border-slate-100 pt-2.5">
              <div className="flex justify-between">
                <span className="text-slate-600">Net Salary Income</span>
                <span className="font-mono font-medium text-slate-900">
                  {formatINR(compSummary.salary_net ?? compSummary.income_summary?.income_salaries ?? 0)}
                </span>
              </div>
              <div className="flex justify-between">
                <span className="text-slate-600">House Property</span>
                <span className="font-mono font-medium text-slate-900">
                  {formatINR(compSummary.house_property_net ?? compSummary.income_summary?.income_house_property ?? 0)}
                </span>
              </div>
              <div className="flex justify-between">
                <span className="text-slate-600">Business / Profession</span>
                <span className="font-mono font-medium text-slate-900">
                  {formatINR(compSummary.business_net ?? compSummary.income_summary?.income_pgbp ?? 0)}
                </span>
              </div>
              <div className="flex justify-between">
                <span className="text-slate-600">Capital Gains</span>
                <span className="font-mono font-medium text-slate-900">
                  {formatINR(compSummary.capital_gains_total ?? compSummary.income_summary?.total_capital_gains ?? 0)}
                </span>
              </div>
              <div className="flex justify-between">
                <span className="text-slate-600">Other Sources</span>
                <span className="font-mono font-medium text-slate-900">
                  {formatINR(compSummary.other_sources_total ?? compSummary.income_summary?.total_other_sources ?? 0)}
                </span>
              </div>
              <div className="flex justify-between pt-2 border-t border-slate-100 font-semibold text-slate-900">
                <span>Gross Total Income</span>
                <span className="font-mono">
                  {formatINR(compSummary.gross_total_income ?? compSummary.income_summary?.gross_total_income ?? 0)}
                </span>
              </div>
              <div className="flex justify-between">
                <span className="text-slate-600">Chapter VI-A (Old Regime)</span>
                <span className="font-mono text-slate-800">
                  {formatINR(compSummary.chapter_vi_a_total || 0)}
                </span>
              </div>
              {compSummary.is_corporate_preview ? (
                <div className="p-2 rounded bg-amber-50 border border-amber-200 text-[11px] text-amber-900 font-medium">
                  Corporate Tax Liability (Sec 115BAA / MAT) pending CA adjustment; individual slab rates not applicable.
                </div>
              ) : (
                <>
                  <div className="flex justify-between">
                    <span className="text-slate-600">Old Regime Tax Liability</span>
                    <span className="font-mono text-slate-900">
                      {formatINR(compSummary.old_regime?.total_tax_liability || 0)}
                    </span>
                  </div>
                  <div className="flex justify-between">
                    <span className="text-slate-600">New Regime Tax Liability</span>
                    <span className="font-mono text-slate-900">
                      {formatINR(compSummary.new_regime?.total_tax_liability || 0)}
                    </span>
                  </div>
                </>
              )}
              <div className="flex justify-between">
                <span className="text-slate-600">Total Prepaid Taxes (TDS/TCS/Adv)</span>
                <span className="font-mono text-emerald-700 font-semibold">
                  {formatINR(compSummary.total_taxes_paid ?? compSummary.taxes_paid?.total_taxes_paid ?? 0)}
                </span>
              </div>
              {!compSummary.is_corporate_preview && (
                <div className="flex justify-between pt-2 border-t border-slate-200 font-bold text-slate-950">
                  <span>
                    {Number(activeRegimeMetrics.refund_amount || 0) > 0
                      ? 'Net Refund (u/s 288B)'
                      : 'Net Tax Payable (u/s 288B)'}
                  </span>
                  <span className="font-mono">
                    {Number(activeRegimeMetrics.refund_amount || 0) > 0
                      ? formatINR(activeRegimeMetrics.refund_amount)
                      : formatINR(activeRegimeMetrics.tax_due_amount || 0)}
                  </span>
                </div>
              )}
            </div>
          </div>
        </div>

        {/* Right Active Schedule Fields Table */}
        <div className={showSourcePanel && showOfficialPanel ? 'space-y-4' : 'lg:col-span-8 space-y-5'}>
          {activeSchedule && (
            <div className="bg-white rounded-xl border border-slate-200 shadow-xs overflow-hidden">
              <div className="px-5 py-4 border-b border-slate-200 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
                <div>
                  <div className="flex items-center gap-2">
                    <h3 className="text-sm font-bold text-slate-900">{activeSchedule.title}</h3>
                    <span className="text-[11px] font-mono px-2 py-0.5 rounded bg-slate-100 text-slate-700">
                      {activeSchedule.schedule_id}
                    </span>
                  </div>
                  <p className="text-xs text-slate-500 mt-0.5">{activeSchedule.statutory_section}</p>
                </div>

                <div className="flex flex-wrap items-center gap-1.5 text-[11px]">
                  {[
                    { key: 'ALL', label: 'All' },
                    { key: 'MISSING', label: 'Missing' },
                    { key: 'REQUIRES_REVIEW', label: 'Review' },
                    { key: 'CA_CORRECTED', label: 'CA Corrected' },
                  ].map((tab) => (
                    <button
                      key={tab.key}
                      type="button"
                      onClick={() => setStatusFilter(tab.key)}
                      className={`px-2.5 py-1 rounded-md font-medium cursor-pointer border ${
                        statusFilter === tab.key
                          ? 'bg-slate-900 text-white border-slate-900'
                          : 'bg-white text-slate-600 border-slate-200 hover:bg-slate-50'
                      }`}
                    >
                      {tab.label}
                    </button>
                  ))}
                </div>
              </div>

              {filteredFields.length === 0 ? (
                <div className="p-8 text-center text-xs text-slate-500">
                  No fields match the selected status filter inside {activeSchedule.title}.
                </div>
              ) : (
                <div className="divide-y divide-slate-100">
                  {filteredFields.map((field) => {
                    const statusBadge = STATUS_META[field.field_status] || STATUS_META.MISSING
                    const hasOriginalDiff =
                      field.original_value !== null &&
                      field.original_value !== undefined &&
                      field.corrected_value !== null &&
                      field.corrected_value !== undefined &&
                      String(field.original_value) !== String(field.corrected_value)
                    const excerptText =
                      field.source_citation?.excerpt ||
                      field.source_citation?.text_evidence ||
                      null

                    return (
                      <div
                        key={field.field_path}
                        data-testid={`field-row-${field.field_path}`}
                        onClick={() => setSelectedEvidenceField(field)}
                        className={`p-4 transition-colors cursor-pointer ${
                          selectedEvidenceField?.field_path === field.field_path
                            ? 'bg-amber-50/70 ring-1 ring-inset ring-amber-300'
                            : 'hover:bg-slate-50/70'
                        }`}
                      >
                        <div className="flex flex-col md:flex-row md:items-start justify-between gap-3">
                          <div className="space-y-1.5 min-w-0 flex-1">
                            <div className="flex flex-wrap items-center gap-2">
                              <span className="text-xs font-semibold text-slate-900">
                                {field.field_label}
                              </span>
                              {(field.official_field_number || field.official_field_id) && (
                                <span className="text-[10px] font-mono px-1.5 py-0.5 rounded bg-slate-100 text-slate-600">
                                  {field.official_field_number || field.official_field_id}
                                </span>
                              )}
                              <span
                                className={`text-[10px] font-semibold px-2 py-0.5 rounded-full border ${statusBadge.className}`}
                              >
                                {statusBadge.label}
                              </span>
                              {field.preparation_state && (
                                <span className="text-[9.5px] font-mono font-semibold px-1.5 py-0.5 rounded bg-slate-50 text-slate-600 border border-slate-200">
                                  {field.preparation_state}
                                </span>
                              )}
                              <span className="text-[10px] font-medium text-slate-400">
                                {field.requirement}
                              </span>
                            </div>

                            {/* Provenance / Source Document Citation */}
                            <div className="flex flex-wrap items-center gap-x-3 gap-y-1 text-[11px] text-slate-600">
                              {field.source_document_name || field.source_document_id ? (
                                <span className="inline-flex items-center gap-1 text-slate-700 font-medium">
                                  <FileText className="w-3.5 h-3.5 text-slate-400" />
                                  <span>
                                    {field.source_document_name || field.source_document_id}
                                    {field.source_page_number ? ` (Pg ${field.source_page_number})` : ''}
                                  </span>
                                </span>
                              ) : (
                                <span className="inline-flex items-center gap-1 text-slate-400">
                                  <Info className="w-3.5 h-3.5" />
                                  <span>No extracted document citation attached</span>
                                </span>
                              )}

                              {excerptText && (
                                <span className="text-[11px] text-slate-500 truncate max-w-md" title={excerptText}>
                                  “{excerptText}”
                                </span>
                              )}
                            </div>

                            {hasOriginalDiff && (
                              <div className="text-[11px] text-slate-600 bg-slate-100/80 border border-slate-200 rounded-md px-2.5 py-1 inline-flex flex-wrap items-center gap-x-2">
                                <span className="font-semibold text-slate-700">
                                  Original Extracted: {formatFieldDisplay(field.original_value, field.value_type)}
                                </span>
                                {field.correction_reason && (
                                  <span className="text-slate-600">
                                    • Reason: {field.correction_reason}
                                  </span>
                                )}
                                {field.corrected_by && (
                                  <span className="text-slate-500">
                                    • By {field.corrected_by}
                                  </span>
                                )}
                              </div>
                            )}

                            {field.validation_error && (
                              <div className="text-[11px] text-rose-700 flex items-center gap-1 font-medium">
                                <AlertTriangle className="w-3.5 h-3.5 shrink-0" />
                                <span>{field.validation_error}</span>
                              </div>
                            )}
                          </div>

                          {/* Effective Value + Action Buttons */}
                          <div className="flex flex-col sm:items-end gap-2 shrink-0">
                            <div className="text-sm font-bold font-mono text-slate-900">
                              {field.preparation_state === 'UNSUPPORTED'
                                ? 'UNSUPPORTED'
                                : field.preparation_state === 'MANUAL_INPUT_REQUIRED' && (field.effective_value === null || field.effective_value === undefined || field.effective_value === '')
                                ? 'MANUAL INPUT'
                                : field.field_status === 'MISSING' && (field.effective_value === null || field.effective_value === undefined || field.effective_value === '')
                                ? 'MISSING'
                                : formatFieldDisplay(field.effective_value, field.value_type)}
                            </div>
                            <div className="flex flex-wrap items-center gap-1.5">
                              <button
                                type="button"
                                onClick={(e) => handleCopyFieldValue(e, field)}
                                data-testid={`copy-field-${field.field_path}`}
                                title="Copy unformatted value for portal entry"
                                className="px-2 py-1 rounded-md border border-slate-200 bg-white hover:bg-slate-50 text-[11px] font-semibold text-slate-700 inline-flex items-center gap-1 cursor-pointer"
                              >
                                <Copy className="w-3 h-3" />
                                <span>{copiedFieldPath === field.field_path ? 'Copied' : 'Copy'}</span>
                              </button>
                              <button
                                type="button"
                                onClick={() => handleQuickVerify(field)}
                                disabled={verifyingPath === field.field_path}
                                data-testid={`verify-field-${field.field_path}`}
                                className="px-2.5 py-1 rounded-md border border-slate-200 bg-white hover:bg-emerald-50 hover:border-emerald-200 text-[11px] font-semibold text-slate-700 hover:text-emerald-800 inline-flex items-center gap-1 cursor-pointer disabled:opacity-50"
                              >
                                <Check className="w-3 h-3" />
                                <span>{verifyingPath === field.field_path ? 'Saving...' : 'Verify'}</span>
                              </button>

                              <button
                                type="button"
                                onClick={() => openCorrectionModal(field)}
                                data-testid={`correct-field-${field.field_path}`}
                                className="px-2.5 py-1 rounded-md border border-slate-200 bg-white hover:bg-slate-100 text-[11px] font-semibold text-slate-800 inline-flex items-center gap-1 cursor-pointer"
                              >
                                <Edit3 className="w-3 h-3" />
                                <span>Correct</span>
                              </button>

                              <button
                                type="button"
                                onClick={() => openClarificationModal(field)}
                                data-testid={`ask-client-${field.field_path}`}
                                className="px-2.5 py-1 rounded-md border border-slate-200 bg-white hover:bg-sky-50 hover:border-sky-200 text-[11px] font-semibold text-slate-700 hover:text-sky-800 inline-flex items-center gap-1 cursor-pointer"
                              >
                                <MessageSquarePlus className="w-3 h-3" />
                                <span>Ask Client</span>
                              </button>
                            </div>
                          </div>
                        </div>
                      </div>
                    )
                  })}
                </div>
              )}
            </div>
          )}

          {/* Missing Information & Client Clarifications Cards */}
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            {/* Missing Field Prompts */}
            <div className="bg-white rounded-xl border border-slate-200 shadow-xs p-4 space-y-3" data-testid="missing-prompts-card">
              <div className="flex items-center justify-between">
                <h4 className="text-xs font-bold text-slate-900 flex items-center gap-1.5">
                  <HelpCircle className="w-4 h-4 text-amber-600" />
                  <span>Missing Information Prompts ({workbench.missing_field_prompts?.length || 0})</span>
                </h4>
              </div>
              {!workbench.missing_field_prompts?.length ? (
                <p className="text-xs text-slate-500">
                  No missing mandatory information detected for {workbench.selected_itr_form}.
                </p>
              ) : (
                <div className="space-y-2.5 max-h-72 overflow-y-auto pr-1">
                  {workbench.missing_field_prompts.map((item) => (
                    <div
                      key={item.field_path}
                      className="p-3 rounded-lg border border-slate-200 bg-slate-50 space-y-1.5"
                    >
                      <div className="flex items-center justify-between gap-2">
                        <span className="text-xs font-semibold text-slate-900">{item.field_label}</span>
                        <span className="text-[10px] font-mono text-slate-500">{item.schedule_id}</span>
                      </div>
                      <p className="text-[11px] text-slate-600">{item.prompt}</p>
                      <button
                        type="button"
                        onClick={() => openClarificationModal(item)}
                        className="text-[11px] font-semibold text-slate-900 hover:underline inline-flex items-center gap-1 cursor-pointer"
                      >
                        <MessageSquarePlus className="w-3 h-3" />
                        <span>Send Question to Client Portal</span>
                      </button>
                    </div>
                  ))}
                </div>
              )}
            </div>

            {/* Client Clarification Tasks */}
            <div className="bg-white rounded-xl border border-slate-200 shadow-xs p-4 space-y-3" data-testid="ca-clarifications-card">
              <div className="flex items-center justify-between">
                <h4 className="text-xs font-bold text-slate-900 flex items-center gap-1.5">
                  <ShieldCheck className="w-4 h-4 text-slate-700" />
                  <span>Client Clarification Tasks ({workbench.clarifications?.length || 0})</span>
                </h4>
              </div>
              {!workbench.clarifications?.length ? (
                <p className="text-xs text-slate-500">
                  No clarification tasks issued yet. Use “Ask Client” on any schedule field to request confirmation.
                </p>
              ) : (
                <div className="space-y-2.5 max-h-72 overflow-y-auto pr-1">
                  {workbench.clarifications.map((clr) => (
                    <div
                      key={clr.id}
                      data-testid={`clarification-item-${clr.id}`}
                      className="p-3 rounded-lg border border-slate-200 bg-slate-50 space-y-1.5"
                    >
                      <div className="flex items-center justify-between gap-2">
                        <span className="text-xs font-semibold text-slate-900">{clr.question_title}</span>
                        <span
                          className={`text-[10px] font-semibold px-2 py-0.5 rounded-full border ${
                            clr.status === 'CA_ACCEPTED'
                              ? 'bg-emerald-50 text-emerald-700 border-emerald-200'
                              : clr.status === 'CLIENT_ANSWERED'
                              ? 'bg-sky-50 text-sky-700 border-sky-200'
                              : 'bg-amber-50 text-amber-800 border-amber-200'
                          }`}
                        >
                          {clr.status}
                        </span>
                      </div>
                      <p className="text-[11px] text-slate-600">{clr.question_prompt}</p>
                      {clr.client_response_text && (
                        <div className="p-2 rounded bg-white border border-slate-200 text-[11px] text-slate-800">
                          <span className="font-semibold">Client Answer: </span>
                          {clr.client_response_text}
                          {clr.client_submitted_value !== null && clr.client_submitted_value !== undefined && (
                            <span className="ml-2 font-mono font-bold text-slate-900">
                              (Value: {String(clr.client_submitted_value)})
                            </span>
                          )}
                        </div>
                      )}
                      {clr.ca_internal_notes && (
                        <div className="text-[10px] text-slate-500 italic">
                          Internal CA Note (hidden from client): {clr.ca_internal_notes}
                        </div>
                      )}
                      {clr.status === 'CLIENT_ANSWERED' && (
                        <button
                          type="button"
                          onClick={() => handleAcceptClarification(clr)}
                          disabled={acceptingClarId === clr.id}
                          data-testid={`accept-clarification-${clr.id}`}
                          className="px-2.5 py-1 rounded-md bg-slate-900 hover:bg-slate-800 text-white text-[11px] font-semibold cursor-pointer disabled:opacity-50"
                        >
                          {acceptingClarId === clr.id
                            ? 'Applying to Canonical Snapshot...'
                            : 'Accept into Canonical ITR'}
                        </button>
                      )}
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>

          {/* Field Audit Trail */}
          <div className="bg-white rounded-xl border border-slate-200 shadow-xs">
            <button
              type="button"
              onClick={() => setShowAuditHistory((prev) => !prev)}
              className="w-full px-5 py-3.5 flex items-center justify-between text-xs font-bold text-slate-800 hover:bg-slate-50 cursor-pointer"
            >
              <span className="inline-flex items-center gap-2">
                <History className="w-4 h-4 text-slate-500" />
                <span>Immutable Canonical Field Audit History ({workbench.recent_field_audits?.length || 0})</span>
              </span>
              <span className="text-slate-500 font-medium">{showAuditHistory ? 'Hide' : 'Show'}</span>
            </button>
            {showAuditHistory && (
              <div className="border-t border-slate-100 px-5 py-3 overflow-x-auto">
                {!workbench.recent_field_audits?.length ? (
                  <p className="text-xs text-slate-500 py-2">No field-level audit events recorded yet.</p>
                ) : (
                  <table className="w-full text-left text-[11px] border-collapse">
                    <thead>
                      <tr className="text-slate-500 border-b border-slate-200">
                        <th className="py-2 pr-3 font-semibold">Field</th>
                        <th className="py-2 pr-3 font-semibold">Action</th>
                        <th className="py-2 pr-3 font-semibold">Change</th>
                        <th className="py-2 pr-3 font-semibold">Actor</th>
                        <th className="py-2 font-semibold">Reason</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100">
                      {workbench.recent_field_audits.map((evt) => (
                        <tr key={evt.id}>
                          <td className="py-2 pr-3 font-mono text-slate-800">{evt.field_path}</td>
                          <td className="py-2 pr-3 font-semibold text-slate-700">{evt.action}</td>
                          <td className="py-2 pr-3 font-mono text-slate-600">
                            {evt.previous_value !== null && evt.previous_value !== undefined
                              ? `${String(evt.previous_value)} → `
                              : ''}
                            {evt.new_value !== null && evt.new_value !== undefined ? String(evt.new_value) : '—'}
                          </td>
                          <td className="py-2 pr-3 text-slate-700">
                            {evt.actor_name} ({evt.actor_role})
                          </td>
                          <td className="py-2 text-slate-600">{evt.reason || '—'}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                )}
              </div>
            )}
          </div>

          {/* PHASE 3 PANEL A: Official CBDT Draft-04 Schema & Arithmetic Validation */}
          <div
            data-testid="official-schema-validation-card"
            className="bg-white rounded-xl border border-slate-200 shadow-xs p-5 space-y-4"
          >
            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
              <div>
                <div className="flex items-center gap-2">
                  <FileCheck2 className="w-4 h-4 text-slate-700" />
                  <h3 className="text-sm font-bold text-slate-900">
                    Official ITR Schema &amp; Statutory Validation
                  </h3>
                  <span
                    className={`text-[10px] font-bold px-2 py-0.5 rounded-full border ${
                      isOfficialSchemaVerified
                        ? 'bg-emerald-50 text-emerald-700 border-emerald-200'
                        : activeValidationReport
                        ? 'bg-rose-50 text-rose-700 border-rose-200'
                        : 'bg-slate-100 text-slate-600 border-slate-200'
                    }`}
                  >
                    {isOfficialSchemaVerified
                      ? 'PASSED ✓'
                      : activeValidationReport
                      ? 'VALIDATION BLOCKED'
                      : 'NOT YET VALIDATED'}
                  </span>
                </div>
                <p className="text-xs text-slate-500 mt-1">
                  Validates canonical snapshot v{workbench.snapshot_version} against the exact official CBDT Draft-04 schema, mandatory enumerations, and cross-schedule arithmetic.
                </p>
              </div>
              <div className="flex flex-wrap items-center gap-2 shrink-0">
                {currentFormCode === 'ITR-1' && (
                  <button
                    type="button"
                    onClick={handlePrepareOfficialItr1Package}
                    disabled={preparingOfficialItr1}
                    data-testid="prepare-official-itr1-btn"
                    className="px-3.5 py-2 rounded-lg bg-[#2563EB] hover:bg-blue-700 text-white text-xs font-semibold inline-flex items-center gap-1.5 cursor-pointer disabled:opacity-50"
                  >
                    <FileCheck2 className="w-3.5 h-3.5" />
                    <span>{preparingOfficialItr1 ? 'Preparing ITR-1...' : 'Prepare Official ITR-1 Files'}</span>
                  </button>
                )}
                <button
                  type="button"
                  onClick={handleValidateOfficialSchema}
                  disabled={validatingSchema}
                  data-testid="validate-official-schema-btn"
                  className="px-3.5 py-2 rounded-lg bg-slate-900 hover:bg-slate-800 text-white text-xs font-semibold inline-flex items-center gap-1.5 cursor-pointer disabled:opacity-50 shrink-0"
                >
                  <ShieldCheck className="w-3.5 h-3.5" />
                  <span>{validatingSchema ? 'Validating Schema...' : 'Validate Official CBDT Schema'}</span>
                </button>
              </div>
            </div>

            {officialItr1Summary && (
              <div
                data-testid="official-itr1-prep-summary"
                className="p-3.5 rounded-xl bg-slate-50 border border-slate-200 space-y-2.5 text-xs"
              >
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className="font-bold text-slate-900">
                    Official AY {officialItr1Summary.assessment_year} ITR-1 Preparation Generated (542-Node Schema Inventory)
                  </span>
                  <span
                    className={`px-2 py-0.5 rounded font-mono text-[10px] font-bold border ${
                      officialItr1Summary.official_export_allowed
                        ? 'bg-emerald-50 text-emerald-800 border-emerald-200'
                        : 'bg-amber-50 text-amber-900 border-amber-300'
                    }`}
                  >
                    {officialItr1Summary.official_export_allowed ? 'EXPORT READY' : 'REVIEW / BLOCKERS ACTIVE'}
                  </span>
                </div>
                <div className="flex flex-wrap items-center gap-2">
                  <button
                    type="button"
                    data-testid="studio-dl-itr1-pdf"
                    onClick={async () => {
                      const res = await apiClient.downloadItr1PreparedPdf(workbench.client_id, workbench.case_id)
                      triggerBlobDownload(res.blob, res.filename)
                    }}
                    className="px-2.5 py-1.5 rounded-lg bg-[#2563EB] text-white font-semibold text-[11px] inline-flex items-center gap-1 cursor-pointer"
                  >
                    <Download className="w-3 h-3" /> Filled ITR-1 PDF
                  </button>
                  <button
                    type="button"
                    data-testid="studio-dl-itr1-json"
                    onClick={async () => {
                      const res = await apiClient.downloadItr1PreparationJson(workbench.client_id, workbench.case_id)
                      triggerBlobDownload(res.blob, res.filename)
                    }}
                    className="px-2.5 py-1.5 rounded-lg bg-white border border-slate-300 text-slate-800 font-semibold text-[11px] inline-flex items-center gap-1 cursor-pointer"
                  >
                    <FileCode2 className="w-3 h-3" /> ITR-1 Prep JSON
                  </button>
                  <button
                    type="button"
                    data-testid="studio-dl-itr1-xlsx"
                    onClick={async () => {
                      const res = await apiClient.downloadItr1WorksheetExcel(workbench.client_id, workbench.case_id)
                      triggerBlobDownload(res.blob, res.filename)
                    }}
                    className="px-2.5 py-1.5 rounded-lg bg-white border border-slate-300 text-slate-800 font-semibold text-[11px] inline-flex items-center gap-1 cursor-pointer"
                  >
                    <FileSpreadsheet className="w-3 h-3 text-emerald-700" /> ITR-1 Worksheet (.xlsx)
                  </button>
                  <button
                    type="button"
                    data-testid="studio-dl-itr1-val"
                    onClick={async () => {
                      const res = await apiClient.downloadItr1ValidationReport(workbench.client_id, workbench.case_id)
                      triggerBlobDownload(res.blob, res.filename)
                    }}
                    className="px-2.5 py-1.5 rounded-lg bg-white border border-slate-300 text-slate-800 font-semibold text-[11px] inline-flex items-center gap-1 cursor-pointer"
                  >
                    <ShieldCheck className="w-3 h-3 text-blue-700" /> ITR-1 Validation Report
                  </button>
                </div>
              </div>
            )}

            {(effectiveGovernance?.package_checksum || activeValidationReport) && (
              <div className="space-y-2">
                <div className="grid grid-cols-1 sm:grid-cols-3 gap-2.5 text-[11px] bg-slate-50 border border-slate-200 rounded-lg p-3">
                  <div>
                    <span className="text-slate-500 block">Package Version &amp; Checksum</span>
                    <span className="font-mono font-semibold text-slate-800 break-all">
                      {effectiveGovernance?.package_version || '—'} • {effectiveGovernance?.package_checksum?.slice(0, 14) || '—'}
                    </span>
                  </div>
                  <div>
                    <span className="text-slate-500 block">Official Schema SHA-256</span>
                    <span className="font-mono font-semibold text-slate-800">
                      {activeValidationReport?.official_schema_sha256?.slice(0, 16) || 'Verified on Registry'}
                    </span>
                  </div>
                  <div>
                    <span className="text-slate-500 block">Checks Summary</span>
                    <span className="font-semibold text-slate-800">
                      {activeValidationReport
                        ? `${activeValidationReport.schema_errors_count} schema • ${activeValidationReport.statutory_errors_count} statutory • ${activeValidationReport.arithmetic_errors_count} arithmetic`
                        : 'Run validation to inspect'}
                    </span>
                  </div>
                </div>
                {activeValidationReport && (
                  <div
                    data-testid="validation-scope-disclosure"
                    className="grid grid-cols-2 sm:grid-cols-4 gap-2 text-[10px] bg-slate-50/70 border border-slate-200 rounded-lg p-2.5 text-slate-700"
                  >
                    <div>
                      <span className="text-slate-500 block">Draft-04 Schema Structure</span>
                      <span className="font-bold">
                        {(activeValidationReport.schema_compliance_passed ?? activeValidationReport.official_schema_verified)
                          ? 'Passed'
                          : 'Failed / Unverified'}
                      </span>
                    </div>
                    <div>
                      <span className="text-slate-500 block">Category-A Rules (Local Engine)</span>
                      <span className="font-bold">
                        {(activeValidationReport.category_a_validation_passed ??
                          (Boolean(activeValidationReport.passed) && Number(activeValidationReport.arithmetic_errors_count || 0) === 0))
                          ? 'Local Rules Passed'
                          : 'Failed'}
                      </span>
                    </div>
                    <div>
                      <span className="text-slate-500 block">CBDT Vendor Software ID</span>
                      <span className="font-bold">
                        {activeValidationReport.software_id_registered ? 'Configured' : 'Unregistered Draft'}
                      </span>
                    </div>
                    <div>
                      <span className="text-slate-500 block">Live Portal Acceptance</span>
                      <span className="font-bold text-amber-800">
                        {activeValidationReport.portal_acceptance_verified ? 'Verified' : 'Not Tested by CI'}
                      </span>
                    </div>
                  </div>
                )}
              </div>
            )}

            {activeValidationReport && (
              <div className="space-y-2.5">
                <div
                  className={`p-3 rounded-lg border text-xs ${
                    activeValidationReport.passed
                      ? 'bg-emerald-50 border-emerald-200 text-emerald-900'
                      : 'bg-rose-50 border-rose-200 text-rose-900'
                  }`}
                >
                  <p className="font-semibold">{activeValidationReport.ca_readable_summary}</p>
                </div>

                {validationIssues.length > 0 && (
                  <div className="overflow-x-auto border border-slate-200 rounded-lg">
                    <table className="w-full text-left text-[11px] border-collapse">
                      <thead className="bg-slate-50 text-slate-600 border-b border-slate-200">
                        <tr>
                          <th className="py-2 px-3 font-semibold">Severity</th>
                          <th className="py-2 px-3 font-semibold">Schedule</th>
                          <th className="py-2 px-3 font-semibold">Field ID</th>
                          <th className="py-2 px-3 font-semibold">Issue</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-slate-100">
                        {validationIssues.map((iss, idx) => (
                          <tr key={`${iss.field_id}-${idx}`}>
                            <td className="py-2 px-3">
                              <span
                                className={`font-bold px-1.5 py-0.5 rounded text-[10px] ${
                                  iss.severity === 'ERROR'
                                    ? 'bg-rose-50 text-rose-700'
                                    : 'bg-amber-50 text-amber-800'
                                }`}
                              >
                                {iss.severity}
                              </span>
                            </td>
                            <td className="py-2 px-3 font-mono text-slate-800">{iss.schedule_id}</td>
                            <td className="py-2 px-3 font-mono text-slate-700">{iss.field_id}</td>
                            <td className="py-2 px-3 text-slate-700">{iss.message}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                )}
              </div>
            )}
          </div>

          {/* PHASE 3 PANEL B: CA Partner Approval Governance */}
          <div
            data-testid="partner-governance-card"
            className="bg-white rounded-xl border border-slate-200 shadow-xs p-5 space-y-4"
          >
            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
              <div>
                <h3 className="text-sm font-bold text-slate-900">CA Partner Approval Governance</h3>
                <p className="text-xs text-slate-500 mt-0.5">
                  Staff submits validated returns; only an authorized CA Partner can approve, return, or reject with mandatory remarks bound to the snapshot checksum.
                </p>
              </div>
              <div className="flex flex-wrap items-center gap-2 shrink-0">
                {(filingStatus === 'DRAFT' || filingStatus === 'VALIDATION_FAILED') && (
                  <button
                    type="button"
                    onClick={handleSubmitForPartnerReview}
                    disabled={partnerSubmitting}
                    data-testid="submit-for-review-btn"
                    className="px-3.5 py-2 rounded-lg bg-slate-900 hover:bg-slate-800 text-white text-xs font-semibold inline-flex items-center gap-1.5 cursor-pointer disabled:opacity-50"
                  >
                    <Send className="w-3.5 h-3.5" />
                    <span>{partnerSubmitting ? 'Submitting...' : 'Submit for Partner Review'}</span>
                  </button>
                )}

                {filingStatus === 'READY_FOR_CA_REVIEW' && isPartner && (
                  <>
                    <button
                      type="button"
                      onClick={() => {
                        setPartnerModalAction('APPROVE')
                        setPartnerRemarks('')
                      }}
                      data-testid="partner-approve-btn"
                      className="px-3.5 py-2 rounded-lg bg-emerald-700 hover:bg-emerald-800 text-white text-xs font-semibold inline-flex items-center gap-1.5 cursor-pointer"
                    >
                      <CheckCircle2 className="w-3.5 h-3.5" />
                      <span>Partner Approve &amp; Bind Checksum</span>
                    </button>
                    <button
                      type="button"
                      onClick={() => {
                        setPartnerModalAction('RETURN')
                        setPartnerRemarks('')
                      }}
                      data-testid="partner-return-btn"
                      className="px-3 py-2 rounded-lg bg-amber-50 hover:bg-amber-100 text-amber-900 border border-amber-300 text-xs font-semibold inline-flex items-center gap-1.5 cursor-pointer"
                    >
                      <RotateCcw className="w-3.5 h-3.5" />
                      <span>Return for Correction</span>
                    </button>
                    <button
                      type="button"
                      onClick={() => {
                        setPartnerModalAction('REJECT')
                        setPartnerRemarks('')
                      }}
                      data-testid="partner-reject-btn"
                      className="px-3 py-2 rounded-lg bg-rose-50 hover:bg-rose-100 text-rose-800 border border-rose-300 text-xs font-semibold inline-flex items-center gap-1.5 cursor-pointer"
                    >
                      <Ban className="w-3.5 h-3.5" />
                      <span>Reject Return</span>
                    </button>
                  </>
                )}
              </div>
            </div>

            {!isPartner && (
              <div
                data-testid="staff-partner-only-notice"
                className="p-3 rounded-lg bg-slate-50 border border-slate-200 text-xs text-slate-700 flex items-center gap-2"
              >
                <Lock className="w-4 h-4 text-slate-500 shrink-0" />
                <span>
                  Signed in as <strong>{sessionRole}</strong>. Preparers can edit/validate schedules and submit for review; final Approve / Return / Reject actions require a <strong>CA_PARTNER</strong>.
                </span>
              </div>
            )}

            {effectiveGovernance?.last_invalidated_approval && !effectiveGovernance?.approval_valid && (
              <div
                data-testid="approval-invalidated-alert"
                className="p-3.5 rounded-lg bg-amber-50 border border-amber-200 text-xs text-amber-950 space-y-1"
              >
                <div className="flex items-center gap-2 font-bold">
                  <AlertTriangle className="w-4 h-4 text-amber-700 shrink-0" />
                  <span>Previous CA Partner Approval Invalidated</span>
                </div>
                <p className="text-amber-900">
                  Prior approval by <strong>{effectiveGovernance.last_invalidated_approval.actor_name}</strong> on Snapshot v
                  {effectiveGovernance.last_invalidated_approval.snapshot_version} was invalidated:{' '}
                  {effectiveGovernance.last_invalidated_approval.invalidation_reason}. Re-validate the official schema and obtain fresh Partner approval.
                </p>
              </div>
            )}

            {effectiveGovernance?.approval_valid && effectiveGovernance?.active_approval && (
              <div
                data-testid="active-partner-approval-banner"
                className="p-3.5 rounded-lg bg-emerald-50 border border-emerald-200 text-xs text-emerald-950 grid grid-cols-1 sm:grid-cols-3 gap-3"
              >
                <div>
                  <span className="text-emerald-700 text-[10px] uppercase font-bold block">Approved By</span>
                  <span className="font-semibold">
                    {effectiveGovernance.active_approval.actor_name} ({effectiveGovernance.active_approval.actor_role})
                  </span>
                </div>
                <div>
                  <span className="text-emerald-700 text-[10px] uppercase font-bold block">Snapshot Binding</span>
                  <span className="font-mono">
                    v{effectiveGovernance.active_approval.snapshot_version} • {effectiveGovernance.active_approval.snapshot_hash?.slice(0, 10)}
                  </span>
                </div>
                <div>
                  <span className="text-emerald-700 text-[10px] uppercase font-bold block">Package SHA-256 Lock</span>
                  <span className="font-mono">{effectiveGovernance.active_approval.package_checksum?.slice(0, 16)}...</span>
                </div>
              </div>
            )}

            {effectiveGovernance?.approval_history?.length > 0 && (
              <div className="border-t border-slate-100 pt-2">
                <button
                  type="button"
                  onClick={() => setShowApprovalHistory((prev) => !prev)}
                  className="text-xs font-semibold text-slate-700 hover:text-slate-900 cursor-pointer"
                >
                  {showApprovalHistory ? 'Hide' : 'Show'} Approval History ({effectiveGovernance.approval_history.length})
                </button>
                {showApprovalHistory && (
                  <div className="mt-2 overflow-x-auto">
                    <table className="w-full text-left text-[11px] border-collapse">
                      <thead>
                        <tr className="text-slate-500 border-b border-slate-200">
                          <th className="py-1.5 pr-3">Action</th>
                          <th className="py-1.5 pr-3">Partner</th>
                          <th className="py-1.5 pr-3">Snapshot</th>
                          <th className="py-1.5 pr-3">Status</th>
                          <th className="py-1.5">Remarks / Invalidation</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-slate-100">
                        {effectiveGovernance.approval_history.map((a) => (
                          <tr key={a.id}>
                            <td className="py-1.5 pr-3 font-semibold text-slate-800">{a.action}</td>
                            <td className="py-1.5 pr-3 text-slate-700">{a.actor_name}</td>
                            <td className="py-1.5 pr-3 font-mono text-slate-600">
                              v{a.snapshot_version} ({a.package_checksum?.slice(0, 8)})
                            </td>
                            <td className="py-1.5 pr-3">
                              {a.is_active ? 'Active Lock' : a.invalidated_at ? 'Invalidated' : 'Historical'}
                            </td>
                            <td className="py-1.5 text-slate-600">{a.invalidation_reason || a.remarks}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                )}
              </div>
            )}
          </div>

          {/* PHASE 3 PANEL C: 11-State Statutory Filing Lifecycle & Offline Portal Workflow */}
          <div
            data-testid="filing-lifecycle-card"
            className="bg-white rounded-xl border border-slate-200 shadow-xs p-5 space-y-4"
          >
            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
              <div>
                <h3 className="text-sm font-bold text-slate-900">
                  Filing Lifecycle &amp; Government Portal Evidence Record
                </h3>
                <p className="text-xs text-slate-500 mt-0.5">
                  Exporting the filing package marks the case as EXPORTED_FOR_OFFLINE_UTILITY — portal filing &amp; e-verification must be manually reviewed and recorded with acknowledgement evidence (CA attestation is not automatic portal verification).
                </p>
              </div>
              <button
                type="button"
                onClick={handleRefreshLifecycle}
                disabled={lifecycleLoading}
                className="px-3 py-1.5 rounded-lg bg-white hover:bg-slate-50 border border-slate-300 text-xs font-semibold text-slate-700 inline-flex items-center gap-1.5 cursor-pointer disabled:opacity-50 shrink-0"
              >
                <RefreshCw className={`w-3.5 h-3.5 ${lifecycleLoading ? 'animate-spin' : ''}`} />
                <span>Refresh Lifecycle</span>
              </button>
            </div>

            {/* Visual 11-State Progression */}
            <div className="flex flex-wrap gap-1.5">
              {FILING_LIFECYCLE_STEPS.map((st) => {
                const isCurrent = filingStatus === st.key
                return (
                  <span
                    key={st.key}
                    className={`px-2 py-1 rounded-md text-[10px] font-semibold border ${
                      isCurrent
                        ? 'bg-slate-900 text-white border-slate-900'
                        : 'bg-slate-50 text-slate-500 border-slate-200'
                    }`}
                  >
                    {st.label}
                  </span>
                )
              })}
            </div>

            {/* State-Specific Lifecycle Actions */}
            <div className="flex flex-wrap items-center gap-2.5 pt-2 border-t border-slate-100">
              {filingStatus === 'CA_APPROVED' && (
                <button
                  type="button"
                  onClick={handleReleaseReadyForFiling}
                  disabled={lifecycleLoading}
                  data-testid="release-ready-for-filing-btn"
                  className="px-3.5 py-2 rounded-lg bg-slate-900 hover:bg-slate-800 text-white text-xs font-semibold inline-flex items-center gap-1.5 cursor-pointer disabled:opacity-50"
                >
                  <CheckCircle2 className="w-3.5 h-3.5" />
                  <span>Release to READY_FOR_FILING</span>
                </button>
              )}

              {(filingStatus === 'READY_FOR_FILING' || filingStatus === 'EXPORTED_FOR_OFFLINE_UTILITY') && (
                <button
                  type="button"
                  onClick={handleExportOfflineJson}
                  disabled={lifecycleLoading}
                  data-testid="export-offline-json-btn"
                  className="px-3.5 py-2 rounded-lg bg-slate-900 hover:bg-slate-800 text-white text-xs font-semibold inline-flex items-center gap-1.5 cursor-pointer disabled:opacity-50"
                >
                  <Download className="w-3.5 h-3.5" />
                  <span>Download Return File</span>
                </button>
              )}

              {filingStatus === 'EXPORTED_FOR_OFFLINE_UTILITY' && (
                <button
                  type="button"
                  onClick={() => setShowSubmissionModal(true)}
                  data-testid="open-record-submission-modal-btn"
                  className="px-3.5 py-2 rounded-lg bg-emerald-700 hover:bg-emerald-800 text-white text-xs font-semibold inline-flex items-center gap-1.5 cursor-pointer"
                >
                  <FileText className="w-3.5 h-3.5" />
                  <span>Record External Portal Submission</span>
                </button>
              )}

              {(filingStatus === 'EXTERNALLY_SUBMITTED' ||
                filingStatus === 'AWAITING_VERIFICATION' ||
                filingStatus === 'VERIFICATION_OVERDUE' ||
                filingStatus === 'CONDONATION_PENDING') && (
                <button
                  type="button"
                  onClick={() => setShowVerifyModal(true)}
                  data-testid="open-verification-modal-btn"
                  className="px-3.5 py-2 rounded-lg bg-emerald-700 hover:bg-emerald-800 text-white text-xs font-semibold inline-flex items-center gap-1.5 cursor-pointer"
                >
                  <ShieldCheck className="w-3.5 h-3.5" />
                  <span>Update e-Verification Outcome</span>
                </button>
              )}
            </div>

            {filingStatus === 'EXPORTED_FOR_OFFLINE_UTILITY' && (
              <div
                data-testid="offline-utility-handoff-checklist"
                className="bg-slate-50 border border-slate-200 rounded-xl p-4 space-y-2 text-xs text-slate-700"
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="font-bold text-slate-900">
                    External Portal Upload Checklist (Direct Type-2 ERI Disabled)
                  </span>
                  <span className="text-[11px] font-mono text-slate-500">
                    Snapshot v{effectiveGovernance?.snapshot_version || 1}
                  </span>
                </div>
                <ol className="list-decimal pl-5 space-y-1 text-[11px] leading-relaxed">
                  <li>
                    <strong>Primary Intended Handoff (Direct Portal Upload):</strong> Sign in on{' '}
                    <strong>incometax.gov.in</strong> (&ldquo;e-File &rarr; Income Tax Returns &rarr; File Income Tax Return &rarr; Offline&rdquo;) and upload the{' '}
                    <code className="font-mono">{normalizeFormCode(workbench?.selected_itr_form)}</code> package. Live acceptance requires a registered ERI / vendor{' '}
                    <code className="font-mono">SWCreatedBy</code> ID and has <strong>not</strong> been verified against the live government portal by CI.
                  </li>
                  <li>
                    <strong>Official Offline Desktop Utility Limitation:</strong> CBDT&apos;s <code className="font-mono">ITDe-Filing-2026</code> utility natively accepts{' '}
                    <strong>Download Pre-filled</strong>, <strong>Import Pre-filled JSON</strong>, or <strong>Import Draft ITR filled in Online Mode</strong>. Direct import of arbitrary third-party files into the desktop utility has <strong>not</strong> been tested.
                  </li>
                  <li>
                    After manual portal submission, obtain the genuine <strong>15-digit Acknowledgement Number</strong> &amp; ITR-V PDF receipt from incometax.gov.in.
                  </li>
                  <li>
                    Click <strong>Record External Portal Submission</strong>, upload the ITR-V PDF for PAN/AY/Ack cross-check, and record <strong>VERIFIED_ON_TIME</strong> (within 30 days) or <strong>VERIFIED_LATE</strong> (&gt;30 days with recorded consequences or condonation).
                  </li>
                </ol>
              </div>
            )}

            {/* External Submission & ITR-V Acknowledgement Proof */}
            {effectiveGovernance?.acknowledgement && (
              <div
                data-testid="recorded-acknowledgement-card"
                className="bg-slate-50 border border-slate-200 rounded-xl p-4 space-y-3 text-xs"
              >
                <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3">
                  <div>
                    <span className="text-slate-500 text-[10px] uppercase font-bold block">15-Digit Ack No</span>
                    <span className="font-mono font-bold text-slate-900 break-all">
                      {effectiveGovernance.acknowledgement.acknowledgement_number}
                    </span>
                  </div>
                  <div>
                    <span className="text-slate-500 text-[10px] uppercase font-bold block">Submission Date</span>
                    <span className="font-medium text-slate-800">
                      {effectiveGovernance.acknowledgement.submission_date}
                    </span>
                  </div>
                  <div>
                    <span className="text-slate-500 text-[10px] uppercase font-bold block">30-Day e-Verify Deadline</span>
                    <span
                      className={`font-medium ${
                        effectiveGovernance.is_verification_overdue ? 'text-rose-700 font-semibold' : 'text-slate-800'
                      }`}
                    >
                      {effectiveGovernance.acknowledgement.verification_deadline_date ||
                        effectiveGovernance.verification_deadline_date ||
                        '—'}
                      {effectiveGovernance.is_verification_overdue ? ' (Overdue)' : ''}
                    </span>
                  </div>
                  <div>
                    <span className="text-slate-500 text-[10px] uppercase font-bold block">Verification Status</span>
                    <span className="font-semibold text-slate-900">
                      {effectiveGovernance.acknowledgement.verification_status}
                      {effectiveGovernance.acknowledgement.verification_mode
                        ? ` (${effectiveGovernance.acknowledgement.verification_mode})`
                        : ''}
                    </span>
                  </div>
                  <div>
                    <span className="text-slate-500 text-[10px] uppercase font-bold block">Portal Txn / EVC ID</span>
                    <span className="font-mono text-slate-800">
                      {effectiveGovernance.acknowledgement.transaction_id || 'Pending'}
                    </span>
                  </div>
                  <div>
                    <span className="text-slate-500 text-[10px] uppercase font-bold block">ITR-V PDF Evidence</span>
                    <span className="font-mono text-slate-800">
                      {effectiveGovernance.acknowledgement.itrv_file_name || 'Pending PDF Upload'}
                    </span>
                  </div>
                </div>

                {(effectiveGovernance.acknowledgement.reviewed_by ||
                  effectiveGovernance.acknowledgement.evidence_checksum ||
                  effectiveGovernance.acknowledgement.late_filing_consequences ||
                  effectiveGovernance.acknowledgement.condonation_decision ||
                  effectiveGovernance.acknowledgement.pdf_cross_check) && (
                  <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-2.5 pt-2 border-t border-slate-200/80 text-[11px] text-slate-700">
                    <div>
                      <span className="text-slate-500 text-[10px] uppercase font-bold block">CA Attestation (Manual)</span>
                      <span className="font-medium text-slate-900">
                        {effectiveGovernance.acknowledgement.reviewed_by || 'Pending Review'}
                      </span>
                      {effectiveGovernance.acknowledgement.evidence_source && (
                        <span className="block text-[10px] font-mono text-slate-500">
                          {effectiveGovernance.acknowledgement.evidence_source}
                        </span>
                      )}
                    </div>
                    <div>
                      <span className="text-slate-500 text-[10px] uppercase font-bold block">Evidence Checksum &amp; PDF Match</span>
                      <span className="font-mono text-[10px] text-slate-800 block">
                        {effectiveGovernance.acknowledgement.evidence_checksum
                          ? `${effectiveGovernance.acknowledgement.evidence_checksum.slice(0, 18)}...`
                          : '—'}
                      </span>
                      {effectiveGovernance.acknowledgement.pdf_cross_check && (
                        <span className="block text-[10px] text-emerald-700 font-semibold">
                          PDF Check: {effectiveGovernance.acknowledgement.pdf_cross_check.status}
                        </span>
                      )}
                    </div>
                    {effectiveGovernance.acknowledgement.late_filing_consequences && (
                      <div>
                        <span className="text-amber-800 text-[10px] uppercase font-bold block">Late Verification Consequences</span>
                        <span className="text-amber-950 font-medium">
                          {effectiveGovernance.acknowledgement.late_filing_consequences}
                        </span>
                      </div>
                    )}
                    {effectiveGovernance.acknowledgement.condonation_decision && (
                      <div>
                        <span className="text-slate-500 text-[10px] uppercase font-bold block">Condonation u/s 119(2)(b)</span>
                        <span className="font-semibold text-slate-900">
                          {effectiveGovernance.acknowledgement.condonation_decision}
                          {effectiveGovernance.acknowledgement.condonation_decision_date
                            ? ` (${effectiveGovernance.acknowledgement.condonation_decision_date})`
                            : ''}
                        </span>
                        {effectiveGovernance.acknowledgement.condonation_evidence_ref && (
                          <span className="block text-[10px] font-mono text-slate-500">
                            Ref: {effectiveGovernance.acknowledgement.condonation_evidence_ref}
                          </span>
                        )}
                      </div>
                    )}
                  </div>
                )}

                <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 pt-2 border-t border-slate-200">
                  {effectiveGovernance.acknowledgement.itrv_file_sha256 ? (
                    <span className="font-mono text-[11px] text-emerald-700">
                      ITR-V SHA-256: {effectiveGovernance.acknowledgement.itrv_file_sha256.slice(0, 24)}...
                    </span>
                  ) : (
                    <span className="text-slate-600 text-[11px]">
                      Upload the signed ITR-V acknowledgement PDF downloaded from incometax.gov.in for SHA-256 archival.
                    </span>
                  )}
                  <div className="flex items-center gap-2 shrink-0">
                    {effectiveGovernance.acknowledgement.itrv_file_sha256 && (
                      <button
                        type="button"
                        onClick={async () => {
                          try {
                            const res = await apiClient.downloadAcknowledgementPdf(workbench.case_id)
                            const url = URL.createObjectURL(res.blob)
                            const link = document.createElement('a')
                            link.href = url
                            link.download = res.filename
                            link.click()
                            URL.revokeObjectURL(url)
                          } catch (err) {
                            setLifecycleError(err?.message || 'Unable to download ITR-V PDF receipt.')
                          }
                        }}
                        data-testid="download-itrv-pdf-btn"
                        className="px-3 py-1.5 rounded-lg bg-emerald-50 hover:bg-emerald-100 border border-emerald-200 text-[11px] font-semibold text-emerald-800 inline-flex items-center gap-1.5 cursor-pointer"
                      >
                        <Download className="w-3.5 h-3.5" />
                        <span>Download ITR-V</span>
                      </button>
                    )}
                    <label className="px-3 py-1.5 rounded-lg bg-white hover:bg-slate-100 border border-slate-300 text-[11px] font-semibold text-slate-800 inline-flex items-center gap-1.5 cursor-pointer">
                      <Upload className="w-3.5 h-3.5" />
                      <span>{uploadingAckPdf ? 'Uploading PDF...' : 'Attach ITR-V PDF'}</span>
                      <input
                        type="file"
                        accept=".pdf,application/pdf"
                        onChange={handleUploadAckPdf}
                        disabled={uploadingAckPdf}
                        data-testid="upload-itrv-pdf-input"
                        className="hidden"
                      />
                    </label>
                  </div>
                </div>
              </div>
            )}

            {effectiveGovernance?.lifecycle_events?.length > 0 && (
              <div className="border-t border-slate-100 pt-2">
                <button
                  type="button"
                  onClick={() => setShowLifecycleLog((prev) => !prev)}
                  className="text-xs font-semibold text-slate-700 hover:text-slate-900 cursor-pointer"
                >
                  {showLifecycleLog ? 'Hide' : 'Show'} Filing Lifecycle Event Log ({effectiveGovernance.lifecycle_events.length})
                </button>
                {showLifecycleLog && (
                  <div className="mt-2 overflow-x-auto">
                    <table className="w-full text-left text-[11px] border-collapse">
                      <thead>
                        <tr className="text-slate-500 border-b border-slate-200">
                          <th className="py-1.5 pr-3">Transition</th>
                          <th className="py-1.5 pr-3">Actor</th>
                          <th className="py-1.5 pr-3">Snapshot</th>
                          <th className="py-1.5">Remarks</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-slate-100">
                        {effectiveGovernance.lifecycle_events.map((ev) => (
                          <tr key={ev.id}>
                            <td className="py-1.5 pr-3 font-mono text-slate-800">
                              {ev.from_status || 'INIT'} → {ev.to_status}
                            </td>
                            <td className="py-1.5 pr-3 text-slate-700">{ev.actor_name}</td>
                            <td className="py-1.5 pr-3 font-mono text-slate-600">v{ev.snapshot_version}</td>
                            <td className="py-1.5 text-slate-600">{ev.remarks || '—'}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                )}
              </div>
            )}
          </div>
        </div>
      </div>
        </div>

        {showOfficialPanel && (
          <div className="xl:col-span-4 xl:sticky xl:top-4">
            <WorkbenchOfficialFormPanel
              workbench={workbench}
              activeScheduleId={activeSchedule?.schedule_id}
              selectedFieldPath={selectedEvidenceField?.field_path}
              onSelectField={(fld) => {
                setSelectedEvidenceField(fld)
                if (fld.schedule_id) setActiveScheduleId(fld.schedule_id)
              }}
              onSelectSchedule={(sid) => setActiveScheduleId(sid)}
              onDownloadPrepPdf={handleDownloadPrepPdf}
              prepPdfDownloading={prepPdfDownloading}
              onDownloadFilingWorksheetPdf={handleDownloadFilingWorksheetPdf}
              worksheetPdfDownloading={worksheetPdfDownloading}
              onDownloadExcel={handleDownloadExcel}
              excelDownloading={excelDownloading}
              onOpenPrintModal={() => setShowPrintModal(true)}
              onOpenCompleteFormMode={() => setCompleteFormMode(true)}
              onClosePanel={() => setShowOfficialPanel(false)}
            />
          </div>
        )}
      </div>
      )}

      {/* Modal: CA Field Correction (Mandatory Reason, Preserves Original Value) */}
      <Modal
        isOpen={Boolean(editingField)}
        onClose={() => setEditingField(null)}
        title={`Correct Field — ${editingField?.field_label || ''}`}
        subtitle={`Schedule ${editingField?.schedule_id || ''} • Preserves immutable extracted value`}
        maxWidth="max-w-lg"
      >
        {editingField && (
          <form onSubmit={handleSubmitCorrection} className="space-y-4 text-xs">
            <div className="bg-slate-50 border border-slate-200 rounded-lg p-3 space-y-1">
              <div className="flex justify-between">
                <span className="text-slate-500">Original Extracted Value:</span>
                <span className="font-mono font-semibold text-slate-900">
                  {formatFieldDisplay(editingField.original_value, editingField.value_type)}
                </span>
              </div>
              <div className="flex justify-between">
                <span className="text-slate-500">Source Reference:</span>
                <span className="font-medium text-slate-800">
                  {editingField.source_document_name || 'Not cited'}
                  {editingField.source_page_number ? ` (Pg ${editingField.source_page_number})` : ''}
                </span>
              </div>
            </div>

            <div>
              <label htmlFor="workbench-edit-value" className="block font-semibold text-slate-700 mb-1">
                Corrected Value {editingField.value_type === 'currency' ? '(INR)' : ''}
              </label>
              <input
                id="workbench-edit-value"
                type={editingField.value_type === 'currency' ? 'number' : 'text'}
                step={editingField.value_type === 'currency' ? 'any' : undefined}
                required
                value={editValue}
                onChange={(e) => setEditValue(e.target.value)}
                className="w-full bg-white border border-slate-300 rounded-lg px-3 py-2 text-xs font-mono text-slate-900 focus:outline-hidden"
              />
            </div>

            <div>
              <label htmlFor="workbench-edit-reason" className="block font-semibold text-slate-700 mb-1">
                Mandatory Audit Reason
              </label>
              <textarea
                id="workbench-edit-reason"
                rows={3}
                required
                value={editReason}
                onChange={(e) => setEditReason(e.target.value)}
                placeholder="e.g. Adjusted against employer revised Form 16 Part B and interest certificate."
                className="w-full bg-white border border-slate-300 rounded-lg px-3 py-2 text-xs text-slate-900 focus:outline-hidden"
              />
            </div>

            {editError && (
              <p className="text-rose-700 font-medium">{editError}</p>
            )}

            <div className="flex justify-end gap-2 pt-2 border-t border-slate-100">
              <button
                type="button"
                onClick={() => setEditingField(null)}
                className="px-3 py-1.5 rounded-lg text-slate-600 hover:bg-slate-100 cursor-pointer"
              >
                Cancel
              </button>
              <button
                type="submit"
                disabled={submittingEdit}
                data-testid="submit-correction-btn"
                className="px-4 py-1.5 rounded-lg bg-slate-900 hover:bg-slate-800 text-white font-semibold cursor-pointer disabled:opacity-50"
              >
                {submittingEdit ? 'Saving & Recalculating...' : 'Save Correction & Recalculate'}
              </button>
            </div>
          </form>
        )}
      </Modal>

      {/* Modal: Send Clarification Question to Client Portal */}
      <Modal
        isOpen={Boolean(clarTargetField)}
        onClose={() => setClarTargetField(null)}
        title="Ask Client Clarification"
        subtitle={`Field: ${clarTargetField?.field_label || clarTargetField?.field_path || ''}`}
        maxWidth="max-w-lg"
      >
        <form onSubmit={handleCreateClarification} className="space-y-4 text-xs">
          <div>
            <label htmlFor="clar-title-input" className="block font-semibold text-slate-700 mb-1">
              Question Title (Visible to Client)
            </label>
            <input
              id="clar-title-input"
              type="text"
              required
              value={clarTitle}
              onChange={(e) => setClarTitle(e.target.value)}
              className="w-full bg-white border border-slate-300 rounded-lg px-3 py-2 text-xs text-slate-900 focus:outline-hidden"
            />
          </div>

          <div>
            <label htmlFor="clar-prompt-input" className="block font-semibold text-slate-700 mb-1">
              Question / Request Instructions (Visible to Client)
            </label>
            <textarea
              id="clar-prompt-input"
              rows={3}
              required
              value={clarPrompt}
              onChange={(e) => setClarPrompt(e.target.value)}
              className="w-full bg-white border border-slate-300 rounded-lg px-3 py-2 text-xs text-slate-900 focus:outline-hidden"
            />
          </div>

          <div>
            <label htmlFor="clar-internal-notes" className="block font-semibold text-slate-700 mb-1">
              Internal CA Working Note (Strictly Hidden from Client Portal)
            </label>
            <textarea
              id="clar-internal-notes"
              rows={2}
              value={clarInternalNotes}
              onChange={(e) => setClarInternalNotes(e.target.value)}
              placeholder="Optional working paper reminder for CA Staff / Partner only."
              className="w-full bg-slate-50 border border-slate-300 rounded-lg px-3 py-2 text-xs text-slate-900 focus:bg-white focus:outline-hidden"
            />
          </div>

          {clarError && <p className="text-rose-700 font-medium">{clarError}</p>}

          <div className="flex justify-end gap-2 pt-2 border-t border-slate-100">
            <button
              type="button"
              onClick={() => setClarTargetField(null)}
              className="px-3 py-1.5 rounded-lg text-slate-600 hover:bg-slate-100 cursor-pointer"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={submittingClar}
              data-testid="submit-clarification-btn"
              className="px-4 py-1.5 rounded-lg bg-slate-900 hover:bg-slate-800 text-white font-semibold cursor-pointer disabled:opacity-50"
            >
              {submittingClar ? 'Sending...' : 'Send Clarification Task'}
            </button>
          </div>
        </form>
      </Modal>

      {/* Modal: Clean Human-Readable Return Schedule Summary (No Raw JSON) */}
      <Modal
        isOpen={Boolean(draftPreview)}
        onClose={() => setDraftPreview(null)}
        title={`ITR Return Summary Preview — ${workbench.selected_itr_form}`}
        subtitle={`Snapshot v${workbench.snapshot_version} • Prepared from verified database values`}
        maxWidth="max-w-3xl"
      >
        {draftPreview && (
          <div className="space-y-4 text-xs">
            <div className="flex flex-wrap items-center justify-between gap-2 bg-slate-50 border border-slate-200 rounded-xl p-3">
              <span className="text-slate-700 font-medium">
                Structured schedule summary compiled for CA review. Download the full Worksheet PDF or Excel Workbook below.
              </span>
              <div className="flex items-center gap-2">
                <button
                  type="button"
                  onClick={handleDownloadFilingWorksheetPdf}
                  className="px-3 py-1.5 rounded-lg bg-emerald-700 hover:bg-emerald-800 text-white font-semibold inline-flex items-center gap-1.5 cursor-pointer"
                >
                  <Download className="w-3.5 h-3.5" />
                  <span>Worksheet PDF</span>
                </button>
                <button
                  type="button"
                  onClick={handleDownloadExcel}
                  className="px-3 py-1.5 rounded-lg bg-slate-900 hover:bg-slate-800 text-white font-semibold inline-flex items-center gap-1.5 cursor-pointer"
                >
                  <FileSpreadsheet className="w-3.5 h-3.5" />
                  <span>Excel (.xlsx)</span>
                </button>
              </div>
            </div>

            <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
              <div className="p-3 rounded-xl border border-slate-200 bg-white">
                <span className="text-[10px] uppercase font-semibold text-slate-500 block">Selected ITR Form</span>
                <span className="text-sm font-bold text-slate-900">{draftPreview.selected_itr_form || workbench.selected_itr_form}</span>
              </div>
              <div className="p-3 rounded-xl border border-slate-200 bg-white">
                <span className="text-[10px] uppercase font-semibold text-slate-500 block">Assessment Year</span>
                <span className="text-sm font-bold text-slate-900">{draftPreview.assessment_year || workbench.assessment_year}</span>
              </div>
              <div className="p-3 rounded-xl border border-slate-200 bg-white">
                <span className="text-[10px] uppercase font-semibold text-slate-500 block">Chosen Regime</span>
                <span className="text-sm font-bold text-blue-700">{draftPreview.recommended_regime || workbench.recommended_regime || 'NEW'}</span>
              </div>
              <div className="p-3 rounded-xl border border-slate-200 bg-white">
                <span className="text-[10px] uppercase font-semibold text-slate-500 block">Filing Readiness</span>
                <span className="text-sm font-bold text-emerald-700">{Math.round(workbench.completeness_pct || 0)}% Populated</span>
              </div>
            </div>

            <div className="border border-slate-200 rounded-xl overflow-hidden">
              <table className="w-full text-left border-collapse text-xs">
                <thead>
                  <tr className="bg-slate-50 border-b border-slate-200 text-slate-500 uppercase text-[10px]">
                    <th className="py-2 px-3">Schedule</th>
                    <th className="py-2 px-3">Section Reference</th>
                    <th className="py-2 px-3 text-right">Prepared Fields</th>
                    <th className="py-2 px-3 text-right">Readiness</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {(workbench.schedules || []).map((sc) => (
                    <tr key={sc.schedule_id} className="hover:bg-slate-50">
                      <td className="py-2 px-3 font-semibold text-slate-900">{sc.title}</td>
                      <td className="py-2 px-3 text-slate-600">{sc.official_reference_section || sc.statutory_section || sc.schedule_id}</td>
                      <td className="py-2 px-3 text-right font-mono">{sc.populated_count}/{sc.applicable_count ?? sc.fields?.length ?? 0}</td>
                      <td className="py-2 px-3 text-right font-semibold text-emerald-700">{sc.completeness_pct ?? 0}%</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        )}
      </Modal>

      {/* Modal: Partner Governance Decision (Approve / Return / Reject) */}
      <Modal
        isOpen={Boolean(partnerModalAction)}
        onClose={() => setPartnerModalAction(null)}
        title={
          partnerModalAction === 'APPROVE'
            ? 'CA Partner Sign-Off — Bind to Package Checksum'
            : partnerModalAction === 'RETURN'
            ? 'Return Prepared Return for Correction'
            : 'Reject Prepared Return'
        }
        subtitle={`Snapshot v${workbench.snapshot_version} • Package ${effectiveGovernance?.package_checksum?.slice(0, 14) || 'Verified'}`}
        maxWidth="max-w-lg"
      >
        <form onSubmit={handlePartnerDecision} className="space-y-4 text-xs">
          <div>
            <label htmlFor="partner-remarks-input" className="block font-semibold text-slate-700 mb-1">
              Mandatory CA Partner Audit Remarks
            </label>
            <textarea
              id="partner-remarks-input"
              rows={3}
              required
              value={partnerRemarks}
              onChange={(e) => setPartnerRemarks(e.target.value)}
              placeholder="Enter Partner sign-off or correction remarks recorded in immutable audit history..."
              className="w-full bg-white border border-slate-300 rounded-lg px-3 py-2 text-xs text-slate-900 focus:outline-hidden"
            />
          </div>
          <div className="flex justify-end gap-2 pt-2 border-t border-slate-100">
            <button
              type="button"
              onClick={() => setPartnerModalAction(null)}
              className="px-3 py-1.5 rounded-lg text-slate-600 hover:bg-slate-100 cursor-pointer"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={partnerSubmitting}
              data-testid="confirm-partner-decision-btn"
              className={`px-4 py-1.5 rounded-lg text-white font-semibold cursor-pointer disabled:opacity-50 ${
                partnerModalAction === 'APPROVE'
                  ? 'bg-emerald-700 hover:bg-emerald-800'
                  : partnerModalAction === 'RETURN'
                  ? 'bg-amber-700 hover:bg-amber-800'
                  : 'bg-rose-700 hover:bg-rose-800'
              }`}
            >
              {partnerSubmitting
                ? 'Saving...'
                : partnerModalAction === 'APPROVE'
                ? 'Approve & Sign Package'
                : partnerModalAction === 'RETURN'
                ? 'Return for Correction'
                : 'Reject Return'}
            </button>
          </div>
        </form>
      </Modal>

      {/* Modal: Record External Portal Submission */}
      <Modal
        isOpen={showSubmissionModal}
        onClose={() => setShowSubmissionModal(false)}
        title="Record External Government Portal Submission"
        subtitle="Record official 15-digit Acknowledgement Number after uploading on incometax.gov.in"
        maxWidth="max-w-lg"
      >
        <form onSubmit={handleRecordExternalSubmission} className="space-y-3.5 text-xs">
          <div>
            <label htmlFor="ack-number-input" className="block font-semibold text-slate-700 mb-1">
              15-Digit CBDT Acknowledgement Number
            </label>
            <input
              id="ack-number-input"
              type="text"
              required
              minLength={15}
              maxLength={15}
              value={ackNumber}
              onChange={(e) => setAckNumber(e.target.value.replace(/\D/g, '').slice(0, 15))}
              placeholder="e.g. 881234560123456"
              className="w-full font-mono bg-white border border-slate-300 rounded-lg px-3 py-2 text-xs text-slate-900 focus:outline-hidden"
            />
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label htmlFor="sub-date-input" className="block font-semibold text-slate-700 mb-1">
                Submission Date
              </label>
              <input
                id="sub-date-input"
                type="date"
                max={new Date(Date.now() - new Date().getTimezoneOffset() * 60000).toISOString().split('T')[0]}
                required
                value={submissionDate}
                onChange={(e) => setSubmissionDate(e.target.value)}
                className="w-full bg-white border border-slate-300 rounded-lg px-3 py-2 text-xs text-slate-900 focus:outline-hidden"
              />
            </div>
            <div>
              <label htmlFor="sub-mode-select" className="block font-semibold text-slate-700 mb-1">
                Submission Mode
              </label>
              <select
                id="sub-mode-select"
                value={submissionMode}
                onChange={(e) => setSubmissionMode(e.target.value)}
                className="w-full bg-white border border-slate-300 rounded-lg px-3 py-2 text-xs text-slate-900 focus:outline-hidden"
              >
                <option value="INCOME_TAX_PORTAL_OFFLINE_JSON">Portal Offline JSON Utility</option>
                <option value="AUTHORIZED_ERI_API">Authorized Type-2 ERI API</option>
              </select>
            </div>
          </div>
          <div>
            <label htmlFor="sub-filing-type" className="block font-semibold text-slate-700 mb-1">
              Filing Type (Section)
            </label>
            <select
              id="sub-filing-type"
              value={filingType}
              onChange={(e) => setFilingType(e.target.value)}
              className="w-full bg-white border border-slate-300 rounded-lg px-3 py-2 text-xs text-slate-900 focus:outline-hidden"
            >
              <option value="ORIGINAL_139_1">Original u/s 139(1)</option>
              <option value="BELATED_139_4">Belated u/s 139(4)</option>
              <option value="REVISED_139_5">Revised u/s 139(5)</option>
            </select>
          </div>
          <div>
            <label htmlFor="sub-remarks-input" className="block font-semibold text-slate-700 mb-1">
              Portal Filing Remarks (Internal Audit Trail)
            </label>
            <input
              id="sub-remarks-input"
              type="text"
              value={submissionRemarks}
              onChange={(e) => setSubmissionRemarks(e.target.value)}
              placeholder="e.g. Uploaded verified JSON via taxpayer login; e-Verify pending."
              className="w-full bg-white border border-slate-300 rounded-lg px-3 py-2 text-xs text-slate-900 focus:outline-hidden"
            />
          </div>
          <label className="flex items-center gap-2 text-slate-700 cursor-pointer">
            <input
              type="checkbox"
              checked={moveAwaitingVer}
              onChange={(e) => setMoveAwaitingVer(e.target.checked)}
            />
            <span>Move immediately to AWAITING_VERIFICATION (e-Verify within 30 days)</span>
          </label>
          <div className="flex justify-end gap-2 pt-2 border-t border-slate-100">
            <button
              type="button"
              onClick={() => setShowSubmissionModal(false)}
              className="px-3 py-1.5 rounded-lg text-slate-600 hover:bg-slate-100 cursor-pointer"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={submittingExtPortal}
              data-testid="submit-external-submission-btn"
              className="px-4 py-1.5 rounded-lg bg-emerald-700 hover:bg-emerald-800 text-white font-semibold cursor-pointer disabled:opacity-50"
            >
              {submittingExtPortal ? 'Recording...' : 'Record Acknowledgement'}
            </button>
          </div>
        </form>
      </Modal>

      {/* Modal: Record e-Verification Status */}
      <Modal
        isOpen={showVerifyModal}
        onClose={() => setShowVerifyModal(false)}
        title="Update Return e-Verification Status"
        subtitle={`Ack No: ${effectiveGovernance?.acknowledgement?.acknowledgement_number || '—'} · 30-Day Deadline: ${
          effectiveGovernance?.verification_deadline_date ||
          effectiveGovernance?.acknowledgement?.verification_deadline_date ||
          '—'
        }`}
        maxWidth="max-w-lg"
      >
        <form onSubmit={handleRecordVerification} className="space-y-3.5 text-xs">
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label htmlFor="ver-outcome-select" className="block font-semibold text-slate-700 mb-1">
                Outcome
              </label>
              <select
                id="ver-outcome-select"
                value={verifyTargetStatus}
                onChange={(e) => setVerifyTargetStatus(e.target.value)}
                className="w-full bg-white border border-slate-300 rounded-lg px-3 py-2 text-xs text-slate-900 focus:outline-hidden"
              >
                <option value="VERIFIED_ON_TIME">VERIFIED_ON_TIME (&le; 30 Days)</option>
                <option value="VERIFIED_LATE">VERIFIED_LATE (&gt; 30 Days w/ Consequences/Condonation)</option>
                <option value="AWAITING_VERIFICATION">AWAITING_VERIFICATION</option>
                <option value="VERIFICATION_OVERDUE">VERIFICATION_OVERDUE (30 Days Elapsed)</option>
                <option value="CONDONATION_PENDING">CONDONATION_PENDING (Sec 119(2)(b) Request)</option>
                <option value="DEFECTIVE_RETURN">DEFECTIVE_RETURN (Sec 139(9) Notice)</option>
                <option value="INVALID_UNVERIFIED">INVALID_UNVERIFIED (Not Verified in 30 Days)</option>
                <option value="REJECTED">REJECTED (Superseded / Withdrawn)</option>
              </select>
            </div>
            <div>
              <label htmlFor="ver-mode-select" className="block font-semibold text-slate-700 mb-1">
                Verification Mode
              </label>
              <select
                id="ver-mode-select"
                value={verifyMode}
                onChange={(e) => setVerifyMode(e.target.value)}
                className="w-full bg-white border border-slate-300 rounded-lg px-3 py-2 text-xs text-slate-900 focus:outline-hidden"
              >
                <option value="AADHAAR_OTP">Aadhaar OTP</option>
                <option value="EVC_BANK">Pre-Validated Bank EVC</option>
                <option value="DSC">Digital Signature (DSC)</option>
                <option value="ITRV_CPC_POST">Signed ITR-V Sent to CPC</option>
              </select>
            </div>
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label htmlFor="ver-date-input" className="block font-semibold text-slate-700 mb-1">
                Verification / Status Date
              </label>
              <input
                id="ver-date-input"
                type="date"
                max={new Date(Date.now() - new Date().getTimezoneOffset() * 60000).toISOString().split('T')[0]}
                required
                value={verifyDate}
                onChange={(e) => setVerifyDate(e.target.value)}
                className="w-full bg-white border border-slate-300 rounded-lg px-3 py-2 text-xs text-slate-900 focus:outline-hidden"
              />
            </div>
            <div>
              <label htmlFor="ver-txid-input" className="block font-semibold text-slate-700 mb-1">
                Portal Txn / EVC ID {verifyTargetStatus === 'VERIFIED_ON_TIME' || verifyTargetStatus === 'VERIFIED_LATE' ? '*' : '(Optional)'}
              </label>
              <input
                id="ver-txid-input"
                type="text"
                data-testid="ver-transaction-id-input"
                required={verifyTargetStatus === 'VERIFIED_ON_TIME' || verifyTargetStatus === 'VERIFIED_LATE'}
                value={verifyTransactionId}
                onChange={(e) => setVerifyTransactionId(e.target.value)}
                placeholder="e.g. EVCAADHAR882104"
                className="w-full bg-white border border-slate-300 rounded-lg px-3 py-2 text-xs font-mono text-slate-900 focus:outline-hidden"
              />
            </div>
          </div>
          <div>
            <label htmlFor="ver-evidence-source-select" className="block font-semibold text-slate-700 mb-1">
              Reviewed Evidence Source
            </label>
            <select
              id="ver-evidence-source-select"
              value={verifyEvidenceSource}
              onChange={(e) => setVerifyEvidenceSource(e.target.value)}
              className="w-full bg-white border border-slate-300 rounded-lg px-3 py-2 text-xs text-slate-900 focus:outline-hidden"
            >
              <option value="CA_REVIEWED_ITRV_PDF_AND_PORTAL_RECEIPT">CA Reviewed ITR-V PDF &amp; Portal Receipt</option>
              <option value="CA_REVIEWED_PORTAL_RECEIPT">CA Reviewed Portal e-Verify Receipt</option>
              <option value="CPC_CONDONATION_ORDER">CPC / CIT Sec 119(2)(b) Order Record</option>
            </select>
          </div>
          {verifyTargetStatus === 'DEFECTIVE_RETURN' && (
            <div>
              <label htmlFor="ver-defect-ref-input" className="block font-semibold text-slate-700 mb-1">
                Sec 139(9) Defect Notice Reference *
              </label>
              <input
                id="ver-defect-ref-input"
                type="text"
                required
                value={verifyDefectNoticeRef}
                onChange={(e) => setVerifyDefectNoticeRef(e.target.value)}
                placeholder="e.g. CPC/2026-27/139(9)/998210"
                className="w-full bg-white border border-slate-300 rounded-lg px-3 py-2 text-xs font-mono text-slate-900 focus:outline-hidden"
              />
            </div>
          )}
          {verifyTargetStatus === 'VERIFIED_LATE' && (
            <div className="bg-amber-50 border border-amber-200 rounded-lg p-3 space-y-2">
              <label htmlFor="ver-late-conseq-input" className="block font-semibold text-amber-950 mb-1">
                Late-Filing Statutory Consequences / Portal Outcome *
              </label>
              <textarea
                id="ver-late-conseq-input"
                data-testid="ver-late-consequences-input"
                required
                rows={2}
                value={verifyLateConsequences}
                onChange={(e) => setVerifyLateConsequences(e.target.value)}
                placeholder="e.g. Verified on Day 31; verification date treated as date of furnishing u/s 139, late fee u/s 234F Rs 5,000 paid (or CPC condonation approved)."
                className="w-full bg-white border border-amber-300 rounded-lg px-3 py-2 text-xs text-slate-900 focus:outline-hidden"
              />
            </div>
          )}
          {(verifyTargetStatus === 'CONDONATION_PENDING' ||
            verifyTargetStatus === 'INVALID_UNVERIFIED' ||
            verifyTargetStatus === 'VERIFIED_LATE') && (
            <div className="bg-slate-50 border border-slate-200 rounded-lg p-3 space-y-2">
              {verifyTargetStatus === 'VERIFIED_LATE' && (
                <label className="flex items-start gap-2 text-slate-800 cursor-pointer">
                  <input
                    type="checkbox"
                    checked={verifyCondonationApproved}
                    onChange={(e) => setVerifyCondonationApproved(e.target.checked)}
                    className="mt-0.5"
                  />
                  <span>Separate Sec 119(2)(b) condonation was approved for this return</span>
                </label>
              )}
              <div className="grid grid-cols-2 gap-2">
                <div>
                  <label htmlFor="ver-cond-decision-select" className="block font-semibold text-slate-700 mb-1">
                    Condonation Decision {verifyTargetStatus === 'CONDONATION_PENDING' ? '' : '(Optional)'}
                  </label>
                  <select
                    id="ver-cond-decision-select"
                    value={verifyCondonationDecision}
                    onChange={(e) => setVerifyCondonationDecision(e.target.value)}
                    className="w-full bg-white border border-slate-300 rounded-lg px-2.5 py-1.5 text-xs text-slate-900"
                  >
                    <option value="">None / Not Requested</option>
                    <option value="PENDING">PENDING</option>
                    <option value="APPROVED">APPROVED</option>
                    <option value="REJECTED">REJECTED</option>
                  </select>
                </div>
                <div>
                  <label htmlFor="ver-cond-dec-date-input" className="block font-semibold text-slate-700 mb-1">
                    Condonation Decision Date
                  </label>
                  <input
                    id="ver-cond-dec-date-input"
                    type="date"
                    max={new Date(Date.now() - new Date().getTimezoneOffset() * 60000).toISOString().split('T')[0]}
                    value={verifyCondonationDecisionDate}
                    onChange={(e) => setVerifyCondonationDecisionDate(e.target.value)}
                    className="w-full bg-white border border-slate-300 rounded-lg px-2.5 py-1.5 text-xs text-slate-900"
                  />
                </div>
              </div>
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
                <div>
                  <label htmlFor="ver-cond-reason-input" className="block font-semibold text-slate-700 mb-1">
                    Condonation Reason / Application {verifyTargetStatus === 'CONDONATION_PENDING' ? '*' : '(Optional)'}
                  </label>
                  <input
                    id="ver-cond-reason-input"
                    type="text"
                    required={verifyTargetStatus === 'CONDONATION_PENDING'}
                    value={verifyCondonationReason}
                    onChange={(e) => setVerifyCondonationReason(e.target.value)}
                    placeholder="e.g. Medical / OTP delay request"
                    className="w-full bg-white border border-slate-300 rounded-lg px-3 py-2 text-xs text-slate-900 focus:outline-hidden"
                  />
                </div>
                <div>
                  <label htmlFor="ver-cond-ev-ref-input" className="block font-semibold text-slate-700 mb-1">
                    Condonation Evidence / Order Ref
                  </label>
                  <input
                    id="ver-cond-ev-ref-input"
                    type="text"
                    value={verifyCondonationEvidenceRef}
                    onChange={(e) => setVerifyCondonationEvidenceRef(e.target.value)}
                    placeholder="e.g. COND-119-2026-0091"
                    className="w-full bg-white border border-slate-300 rounded-lg px-3 py-2 text-xs font-mono text-slate-900 focus:outline-hidden"
                  />
                </div>
              </div>
            </div>
          )}
          {(verifyTargetStatus === 'VERIFIED_ON_TIME' || verifyTargetStatus === 'VERIFIED_LATE') && (
            <label className="flex items-start gap-2 bg-emerald-50/70 border border-emerald-200 rounded-lg p-2.5 text-emerald-950 cursor-pointer">
              <input
                type="checkbox"
                data-testid="ver-portal-confirmed-checkbox"
                checked={verifyPortalConfirmed}
                onChange={(e) => setVerifyPortalConfirmed(e.target.checked)}
                required
                className="mt-0.5"
              />
              <span>
                I confirm I manually verified the official incometax.gov.in outcome ({verifyTargetStatus}) against the recorded acknowledgement number, mode, and Txn ID (this CA evidence review is NOT automatic portal verification).
              </span>
            </label>
          )}
          <div>
            <label htmlFor="ver-remarks-input" className="block font-semibold text-slate-700 mb-1">
              Verification Notes
            </label>
            <input
              id="ver-remarks-input"
              type="text"
              value={verifyRemarks}
              onChange={(e) => setVerifyRemarks(e.target.value)}
              placeholder="e.g. e-Verified via client Aadhaar OTP; ITR-V archived."
              className="w-full bg-white border border-slate-300 rounded-lg px-3 py-2 text-xs text-slate-900 focus:outline-hidden"
            />
          </div>
          <div className="flex justify-end gap-2 pt-2 border-t border-slate-100">
            <button
              type="button"
              onClick={() => setShowVerifyModal(false)}
              className="px-3 py-1.5 rounded-lg text-slate-600 hover:bg-slate-100 cursor-pointer"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={submittingVerification}
              data-testid="submit-verification-btn"
              className="px-4 py-1.5 rounded-lg bg-emerald-700 hover:bg-emerald-800 text-white font-semibold cursor-pointer disabled:opacity-50"
            >
              {submittingVerification ? 'Updating...' : 'Save Verification Status'}
            </button>
          </div>
        </form>
      </Modal>

      {/* Modal: Printable CA Preparation Report Summary */}
      <Modal
        isOpen={showPrintModal}
        onClose={() => setShowPrintModal(false)}
        title={`Printable CA ITR Preparation Summary — ${workbench.client_name}`}
        subtitle={`INTERNAL CA PREPARATION REFERENCE — NOT AN OFFICIALLY FILED RETURN | ${workbench.selected_itr_form} (AY ${workbench.assessment_year})`}
        maxWidth="max-w-3xl"
      >
        <div className="space-y-4 text-xs print:p-0">
          <div className="p-3 rounded-lg bg-amber-50 border border-amber-200 text-amber-900 font-medium">
            INTERNAL CA PREPARATION REFERENCE — NOT AN OFFICIALLY FILED RETURN. Snapshot v{workbench.snapshot_version} ({workbench.snapshot_hash?.slice(0, 12)})
          </div>
          <div className="space-y-3 max-h-[55vh] overflow-y-auto pr-1">
            {(workbench.schedules || []).map((sch) => (
              <div key={sch.schedule_id} className="border border-slate-200 rounded-lg overflow-hidden">
                <div className="px-3 py-2 bg-slate-50 font-bold text-slate-900 border-b border-slate-200 flex justify-between">
                  <span>{sch.title}</span>
                  <span className="font-mono text-[10px] text-slate-500">{sch.schedule_id}</span>
                </div>
                <div className="divide-y divide-slate-100">
                  {(sch.fields || []).map((f) => (
                    <div key={f.field_path} className="px-3 py-1.5 flex items-center justify-between gap-2">
                      <span className="text-slate-700">
                        {f.official_field_number ? `[${f.official_field_number}] ` : ''}
                        {f.field_label}
                      </span>
                      <span className="font-mono font-bold text-slate-900">
                        {f.preparation_state === 'UNSUPPORTED'
                          ? 'UNSUPPORTED'
                          : f.effective_value === null || f.effective_value === undefined || f.effective_value === ''
                          ? 'MISSING / NOT PROVIDED'
                          : formatFieldDisplay(f.effective_value, f.value_type)}
                      </span>
                    </div>
                  ))}
                </div>
              </div>
            ))}
          </div>
          <div className="flex justify-end gap-2 pt-2 border-t border-slate-100 print:hidden">
            <button
              type="button"
              onClick={() => setShowPrintModal(false)}
              className="px-3 py-1.5 rounded-lg text-slate-600 hover:bg-slate-100 cursor-pointer"
            >
              Close
            </button>
            <button
              type="button"
              onClick={() => window.print()}
              className="px-4 py-1.5 rounded-lg bg-slate-900 hover:bg-slate-800 text-white font-semibold inline-flex items-center gap-1.5 cursor-pointer"
            >
              <Printer className="w-3.5 h-3.5" />
              <span>Print Summary</span>
            </button>
          </div>
        </div>
      </Modal>
    </div>
  )
}
