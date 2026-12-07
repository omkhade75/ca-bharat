import React, { useState, useRef, useEffect } from 'react'
import { createPortal } from 'react-dom'
import { useNavigate, useSearchParams } from 'react-router-dom'
import {
  FileCheck2,
  Upload,
  KeyRound,
  FileText,
  AlertTriangle,
  Eye,
  Sparkles,
  Layers,
  RefreshCw,
  Clock,
  ArrowRight,
  CheckCircle2,
  Send,
  MessageSquare,
  Mail,
  Trash2,
  ShieldCheck,
  Check,
  X,
  FileSpreadsheet,
  Building2,
  TrendingUp,
  Receipt,
  Home,
  Briefcase,
  HelpCircle,
  Link2,
  Copy,
  Search,
  Download,
} from 'lucide-react'
import { useApp } from '../../../context/AppContext'
import { formatDate, formatINR } from '../../../utils/formatters'
import Modal from '../../common/Modal'
import ClientTaxDiscoveryWorkspace from '../firm-clients/ClientTaxDiscoveryWorkspace'
import apiClient from '../../../services/apiClient'
import ExtractedDataReviewPanel from './ExtractedDataReviewPanel'
import FieldCorrectionModal from './FieldCorrectionModal'
import BackendAuthModal from '../../common/BackendAuthModal'
import WorkbenchSourceViewer from '../tax-reconciliation/WorkbenchSourceViewer'
import { resolveBackendCaseId } from '../../../utils/documentMapper'
import { triggerBlobDownload } from '../../../utils/downloadHelper'
import { getAdaptiveVaultDropzones } from '../../../utils/workflowHelper'
import { generateDynamicChecklist, DEFAULT_INTAKE_DISCOVERY } from '../../../data/intakeSchema'

// Cleanly defined Document Categories
export const DOCUMENT_CATEGORIES = {
  FORM_16: { id: 'FORM_16', label: 'Form 16 (Part A & B)', icon: FileText, color: 'teal' },
  FORM_26AS: { id: 'FORM_26AS', label: 'Form 26AS (TRACES)', icon: FileCheck2, color: 'blue' },
  AIS: { id: 'AIS', label: 'Annual Information Statement (AIS)', icon: Sparkles, color: 'purple' },
  TIS: { id: 'TIS', label: 'Taxpayer Information Summary (TIS)', icon: FileSpreadsheet, color: 'indigo' },
  BANK_STATEMENT: { id: 'BANK_STATEMENT', label: 'Bank Statements & Interest Certificates', icon: KeyRound, color: 'amber' },
  INVESTMENT_PROOF: { id: 'INVESTMENT_PROOF', label: 'Chapter VI-A Investment Proofs', icon: Receipt, color: 'emerald' },
  PROPERTY_DOCUMENT: { id: 'PROPERTY_DOCUMENT', label: 'Housing Loan & Property Proofs', icon: Home, color: 'rose' },
  CAPITAL_GAINS_STATEMENT: { id: 'CAPITAL_GAINS_STATEMENT', label: 'Broker P&L & Capital Gains Proofs', icon: TrendingUp, color: 'cyan' },
  BUSINESS_RECORD: { id: 'BUSINESS_RECORD', label: 'Sales Register & Stock / Business Financials', icon: Briefcase, color: 'orange' },
  GST_RETURN: { id: 'GST_RETURN', label: 'GST Returns (GSTR-3B / GSTR-1 / Udyam)', icon: Receipt, color: 'teal' },
  OTHER_PROOF: { id: 'OTHER_PROOF', label: 'Other Statutory Tax Documents', icon: FileText, color: 'slate' },
}

export default function DocumentIntelligenceModule() {
  const navigate = useNavigate()
  const {
    activeClient,
    activeTaxCase,
    activeClientDocs,
    activeDocBreakdown,
    activeAy,
    addDocument,
    updateDocumentReviewStatus,
    deleteDocument,
    requestMissingDocuments,
    isSimulatingExtraction,
    authSession,
    authError,
    extractionError,
    clearAuthError,
    clearExtractionError,
    extractClientDocuments,
    extractSingleDocument,
    correctDocumentField,
    verifyDocumentField,
    ensureClientSynced,
    runClientReconciliation,
    fetchClientDocumentsFromBackend,
    refreshClientArtifacts,
    backendTaxComparison,
    backendReconciliation,
    demoManifest,
    loadDemoSampleFileToCase,
    t,
  } = useApp()

  const [searchParams] = useSearchParams()
  const [activeTab, setActiveTab] = useState(() => {
    const tParam = (searchParams.get('tab') || '').toUpperCase()
    if (['VAULT', 'CHECKLIST', 'EXTRACTED_REVIEW', 'GST_LEDGER', 'VALIDATION', 'HISTORY'].includes(tParam)) {
      return tParam
    }
    return 'VAULT'
  })
  useEffect(() => {
    const tParam = (searchParams.get('tab') || '').toUpperCase()
    if (['VAULT', 'CHECKLIST', 'EXTRACTED_REVIEW', 'GST_LEDGER', 'VALIDATION', 'HISTORY'].includes(tParam)) {
      setActiveTab(tParam)
    }
  }, [searchParams])
  const [mergedToolbarEl, setMergedToolbarEl] = useState(null)
  useEffect(() => {
    setMergedToolbarEl(document.getElementById('cb-workspace-merged-actions'))
  }, [activeClient?.id])

  const [selectedDocForPreview, setSelectedDocForPreview] = useState(null)
  const [selectedCitationForInspection, setSelectedCitationForInspection] = useState(null)
  const [extractionStatusMsg, setExtractionStatusMsg] = useState(null)
  const [isDraggingFiles, setIsDraggingFiles] = useState(false)
  const [isTaxDiscoveryOpen, setIsTaxDiscoveryOpen] = useState(false)

  // Real upload state
  const [isUploading, setIsUploading] = useState(false)
  const [uploadError, setUploadError] = useState(null)
  const [uploadSuccessMsg, setUploadSuccessMsg] = useState(null)
  const fileInputRef = useRef(null)
  const [uploadCategoryTarget, setUploadCategoryTarget] = useState('OTHER_PROOF')
  const [uploadChecklistTarget, setUploadChecklistTarget] = useState([])
  const [rejectDuplicatesOnUpload, setRejectDuplicatesOnUpload] = useState(false)
  const [uploadDocPassword, setUploadDocPassword] = useState('')
  const [overridingDocId, setOverridingDocId] = useState(null)

  // Missing documents outreach modal state
  const [isOutreachModalOpen, setIsOutreachModalOpen] = useState(false)
  const [outreachDraftNotice, setOutreachDraftNotice] = useState(null)
  const [outreachCustomNotes, setOutreachCustomNotes] = useState('')
  const [selectedMissingItemIds, setSelectedMissingItemIds] = useState([])
  const [outreachChannelTab, setOutreachChannelTab] = useState('EMAIL') // 'EMAIL' or 'WHATSAPP'
  const [isGeneratingNotice, setIsGeneratingNotice] = useState(false)

  // Waive item modal state
  const [waiveModalItem, setWaiveModalItem] = useState(null)
  const [waiveReasonText, setWaiveReasonText] = useState('')
  const [showAuthModal, setShowAuthModal] = useState(false)
  const [correctionTarget, setCorrectionTarget] = useState(null)
  const [correctionModalError, setCorrectionModalError] = useState(null)
  const [isSubmittingCorrection, setIsSubmittingCorrection] = useState(false)

  // Client Upload Link state
  const [isUploadLinkModalOpen, setIsUploadLinkModalOpen] = useState(false)
  const [uploadLinkData, setUploadLinkData] = useState(null)
  const [uploadLinkLoading, setUploadLinkLoading] = useState(false)
  const [uploadLinkError, setUploadLinkError] = useState(null)
  const [copiedUploadLink, setCopiedUploadLink] = useState(false)

  // Shopkeeper GST Bills & Classified Retrieval State
  const [gstBillsData, setGstBillsData] = useState(null)
  const [gstBillsLoading, setGstBillsLoading] = useState(false)
  const [gstClassFilter, setGstClassFilter] = useState('ALL')
  const [gstPayFilter, setGstPayFilter] = useState('ALL')
  const [gstSearchQuery, setGstSearchQuery] = useState('')

  useEffect(() => {
    let mounted = true
    async function loadGstBills() {
      if (!authSession?.access_token || !activeClient?.id) {
        if (mounted) setGstBillsData(null)
        return
      }
      setGstBillsLoading(true)
      try {
        const res = await apiClient.getClassifiedGstBills(activeClient.id, {
          caseId: activeClient?.activeCaseId || activeTaxCase?.caseId || null,
          classification: gstClassFilter !== 'ALL' ? gstClassFilter : null,
          paymentMode: gstPayFilter !== 'ALL' ? gstPayFilter : null,
          q: gstSearchQuery.trim() || null,
        })
        if (mounted) setGstBillsData(res)
      } catch {
        if (mounted) setGstBillsData(null)
      } finally {
        if (mounted) setGstBillsLoading(false)
      }
    }
    loadGstBills()
    return () => {
      mounted = false
    }
  }, [authSession?.access_token, activeClient?.id, activeClient?.activeCaseId, activeTaxCase?.caseId, activeClientDocs?.length, gstClassFilter, gstPayFilter, gstSearchQuery])

  const handleOpenClientUploadLink = async () => {
    setIsUploadLinkModalOpen(true)
    setUploadLinkError(null)
    setCopiedUploadLink(false)
    if (!authSession?.access_token) {
      setUploadLinkError('Please Sign In first to generate a live client-isolated upload link.')
      return
    }
    setUploadLinkLoading(true)
    try {
      const syncedClientId = await ensureClientSynced(activeClient)
      const caseId = activeClient?.activeCaseId || activeTaxCase?.caseId || resolveBackendCaseId(syncedClientId, effectiveAy)
      const res = await apiClient.createClientUploadLink(syncedClientId, { caseId })
      setUploadLinkData(res)
    } catch (err) {
      setUploadLinkError(err?.message || 'Unable to generate client upload link.')
    } finally {
      setUploadLinkLoading(false)
    }
  }

  // Dynamic Assessment Year from client tax case rather than hardcoding
  const effectiveAy =
    activeTaxCase?.assessmentYear ||
    activeClient?.intakeDiscovery?.assessment_year ||
    activeClient?.activeAY ||
    activeAy ||
    'AY 2025-26'

  // Dynamic customer-specific checklist & upload slots (Salaried vs Kirana Store Sec 44AD vs Multi-Income)
  const dynamicChecklist = React.useMemo(() => {
    const generated = generateDynamicChecklist(
      activeClient,
      activeClient?.intakeDiscovery || DEFAULT_INTAKE_DISCOVERY,
      activeClientDocs
    )
    if (!generated.length && Array.isArray(activeClient?.dynamicChecklist)) {
      return activeClient.dynamicChecklist
    }
    return generated
  }, [activeClient, activeClientDocs])

  const adaptiveDropzones = React.useMemo(
    () => getAdaptiveVaultDropzones(activeClient, activeClientDocs),
    [activeClient, activeClientDocs]
  )

  const activeChecklistItems = dynamicChecklist.filter((i) => i.status !== 'WAIVED')
  const requiredCount = activeChecklistItems.length || adaptiveDropzones.length || 1
  const receivedCount = activeChecklistItems.filter((i) => i.status === 'RECEIVED').length

  const countLeafFields = (obj) => {
    if (!obj || typeof obj !== 'object') return 0
    return Object.entries(obj).reduce((sum, [k, v]) => {
      if (k.startsWith('_') || v === null || v === undefined || v === '') return sum
      if (typeof v === 'object' && !Array.isArray(v)) return sum + countLeafFields(v)
      return sum + 1
    }, 0)
  }

  const extractionSummaryStats = React.useMemo(() => {
    let totalExtractedFields = 0
    let validatedDocs = 0
    let reviewRequiredCount = 0
    const seenFingerprints = new Set()
    let duplicateLedgerCount = 0

    activeClientDocs.forEach((doc) => {
      const fCount = countLeafFields(doc.extractedData)
      totalExtractedFields += fCount
      const rev = String(doc.caReviewStatus || doc.ca_review_status || 'PENDING_REVIEW').toUpperCase()
      const proc = String(doc.processingStatus || doc.processing_status || 'UPLOADED').toUpperCase()
      if ((proc === 'PARSED' || proc === 'EXTRACTED') && !doc.requiresManualReview && rev === 'VERIFIED') {
        validatedDocs += 1
      }
      if (doc.requiresManualReview || proc === 'FAILED' || proc === 'OCR_REVIEW' || rev === 'PENDING_REVIEW') {
        reviewRequiredCount += 1
      }
      const fp = doc.ledgerFingerprint || doc.extractedData?._ledger_fingerprint
      if (fp) {
        if (seenFingerprints.has(fp)) duplicateLedgerCount += 1
        seenFingerprints.add(fp)
      }
    })

    const missingChecklistCount = activeChecklistItems.filter((i) => i.status !== 'RECEIVED').length
    return {
      totalExtractedFields,
      validatedDocs,
      missingChecklistCount,
      reviewRequiredCount,
      duplicateLedgerCount,
    }
  }, [activeClientDocs, activeChecklistItems])

  const resolveEffectiveCaseId = () =>
    activeClient?.activeCaseId ||
    activeTaxCase?.caseId ||
    activeTaxCase?.id ||
    resolveBackendCaseId(activeClient?.id, activeClient?.activeAY || effectiveAy)

  const handleStartExtraction = async () => {
    setUploadError(null)
    setUploadSuccessMsg(null)
    clearExtractionError?.()

    if (!authSession?.access_token) {
      setUploadError(
        'Backend session required (401). Please sign in before running document extraction.'
      )
      setShowAuthModal(true)
      return
    }

    setExtractionStatusMsg(`Running backend PDF/Excel/CSV parsers on ${activeClientDocs.length} document(s)...`)
    try {
      const synced = ensureClientSynced ? await ensureClientSynced(activeClient) : { clientId: activeClient.id, caseId: resolveEffectiveCaseId() }
      const extractedDocs = await extractClientDocuments(
        synced.clientId || activeClient.id,
        synced.caseId || resolveEffectiveCaseId()
      )
      setExtractionStatusMsg(null)
      setActiveTab('EXTRACTED_REVIEW')
      setUploadSuccessMsg(
        `Backend extraction complete for ${extractedDocs.length} document(s).`
      )
    } catch (err) {
      setExtractionStatusMsg(null)
      setUploadError(err?.message || 'Document extraction failed.')
    }
  }

  const handleExtractSingleDoc = async (docId) => {
    setUploadError(null)
    setUploadSuccessMsg(null)
    if (!authSession?.access_token) {
      setUploadError('Authentication required (401). Please sign in first.')
      setShowAuthModal(true)
      return
    }
    try {
      const updated = await extractSingleDocument(docId, resolveEffectiveCaseId())
      setUploadSuccessMsg(
        `Extracted "${updated.name}" (${updated.extractionEngine}).`
      )
    } catch (err) {
      setUploadError(err?.message || 'Single document extraction failed.')
    }
  }

  const handleOpenCorrectionModal = (target) => {
    if (!authSession?.access_token) {
      setUploadError('Authentication required (401). Sign in as CA staff or partner to make corrections.')
      setShowAuthModal(true)
      return
    }
    setCorrectionModalError(null)
    setCorrectionTarget(target)
  }

  const handleSubmitFieldCorrection = async ({ correctedValue, correctionReason }) => {
    if (!correctionTarget) return
    setCorrectionModalError(null)
    setIsSubmittingCorrection(true)
    try {
      const updated = await correctDocumentField(
        correctionTarget.docId,
        correctionTarget.fieldKey,
        {
          correctedValue,
          correctionReason,
          caseId: resolveEffectiveCaseId(),
        }
      )
      setCorrectionTarget(null)
      setUploadSuccessMsg(
        `Saved CA correction for "${correctionTarget.fieldLabel}" on ${updated.name}. Original extracted value preserved.`
      )
    } catch (err) {
      setCorrectionModalError(err?.message || 'Failed to save CA field correction.')
    } finally {
      setIsSubmittingCorrection(false)
    }
  }

  const handleVerifyFieldAction = async (docId, fieldKey) => {
    setUploadError(null)
    if (!authSession?.access_token) {
      setUploadError('Authentication required (401). Sign in as CA staff or partner to verify fields.')
      setShowAuthModal(true)
      return
    }
    try {
      const updated = await verifyDocumentField(docId, fieldKey, {
        caseId: resolveEffectiveCaseId(),
      })
      setUploadSuccessMsg(
        `Marked "${fieldKey}" as VERIFIED on ${updated.name}.`
      )
    } catch (err) {
      setUploadError(err?.message || 'Field verification failed.')
    }
  }

  // Trigger real file input for category
  const handleTriggerFileInput = (categoryKey, checklistItemIds = []) => {
    setUploadCategoryTarget(categoryKey)
    setUploadChecklistTarget(checklistItemIds)
    setUploadError(null)
    setUploadSuccessMsg(null)
    if (fileInputRef.current) {
      fileInputRef.current.value = ''
      fileInputRef.current.click()
    }
  }

  const uploadFileBatch = async (filesList, categoryKey = uploadCategoryTarget, checklistIds = uploadChecklistTarget) => {
    const validFiles = Array.from(filesList || []).filter(Boolean)
    if (!validFiles.length || !activeClient) return

    for (const file of validFiles) {
      if (file.size > 25 * 1024 * 1024) {
        setUploadError(`File '${file.name}' exceeds the 25MB maximum allowed limit.`)
        return
      }
    }

    if (!authSession?.access_token) {
      setUploadError('Authentication required (401). Please sign in before uploading documents.')
      setShowAuthModal(true)
      return
    }

    setIsUploading(true)
    setUploadError(null)
    setUploadSuccessMsg(null)
    clearAuthError?.()

    try {
      const synced = ensureClientSynced
        ? await ensureClientSynced(activeClient)
        : { clientId: activeClient.id, caseId: resolveEffectiveCaseId(), client: activeClient }

      const effectiveClientId = synced.clientId || activeClient.id
      const effectivePan = synced.client?.pan || activeClient.pan
      const effectiveCaseId = synced.caseId || resolveEffectiveCaseId()

      let parsedAny = false
      const uploadedNames = []
      for (const file of validFiles) {
        const result = await apiClient.uploadDocumentVault({
          file,
          clientId: effectiveClientId,
          clientPan: effectivePan,
          caseId: effectiveCaseId,
          assessmentYear: effectiveAy,
          category: categoryKey,
          checklistItemIds: checklistIds,
          rejectDuplicates: rejectDuplicatesOnUpload,
          documentPassword: uploadDocPassword.trim() || null,
        })
        addDocument(result)
        uploadedNames.push(file.name)
        if (result.processing_status === 'PARSED') parsedAny = true
      }
      if (fetchClientDocumentsFromBackend) {
        await fetchClientDocumentsFromBackend(effectiveClientId, effectiveCaseId).catch(() => {})
      }
      if (parsedAny && runClientReconciliation) {
        const ayClean = String(effectiveAy || '2026-27').replace(/^AY\s*/i, '')
        await runClientReconciliation(effectiveClientId, effectiveCaseId, ayClean).catch(() => null)
      }
      refreshClientArtifacts?.(effectiveClientId, effectiveCaseId)
      setUploadSuccessMsg(
        uploadedNames.length === 1
          ? `Uploaded and verified '${uploadedNames[0]}' in backend private storage.`
          : `Uploaded and processed ${uploadedNames.length} document(s): ${uploadedNames.join(', ')}.`
      )
    } catch (err) {
      setUploadError(err?.message || `Failed to upload file batch.`)
    } finally {
      setIsUploading(false)
    }
  }

  const handleManualDocClassification = async (docId, documentType) => {
    if (!docId || !documentType) return
    setOverridingDocId(docId)
    setUploadError(null)
    try {
      await apiClient.overrideDocumentClassification(docId, {
        documentType,
        documentPassword: uploadDocPassword.trim() || null,
      })
      const cid = activeClient?.id
      const caseId = resolveEffectiveCaseId()
      if (fetchClientDocumentsFromBackend && cid) {
        await fetchClientDocumentsFromBackend(cid, caseId)
      }
      if (runClientReconciliation && cid) {
        const ayClean = String(effectiveAy || '2026-27').replace(/^AY\s*/i, '')
        await runClientReconciliation(cid, caseId, ayClean).catch(() => null)
      }
      setUploadSuccessMsg(`Updated document classification to ${documentType}.`)
    } catch (err) {
      setUploadError(err?.message || 'Unable to override document classification.')
    } finally {
      setOverridingDocId(null)
    }
  }

  const handleDownloadOriginalDoc = async (doc) => {
    setUploadError(null)
    try {
      const res = await apiClient.downloadVaultDocument(doc.id)
      triggerBlobDownload(res.blob, res.filename || doc.originalFilename || doc.name)
    } catch (err) {
      setUploadError(err?.message || `Unable to download original file for ${doc.name}.`)
    }
  }

  const handleDownloadDocExtractedJson = async (doc) => {
    setUploadError(null)
    try {
      const res = await apiClient.downloadDocumentExtractedJson(doc.id)
      triggerBlobDownload(res.blob, res.filename || `${doc.name}.extracted.json`)
    } catch (err) {
      setUploadError(err?.message || `Extracted JSON unavailable for ${doc.name}. Run extraction first.`)
    }
  }

  const handleDownloadDocExtractedExcel = async (doc) => {
    setUploadError(null)
    try {
      const res = await apiClient.downloadDocumentExtractedExcel(doc.id)
      triggerBlobDownload(res.blob, res.filename || `${doc.name}.extracted.xlsx`)
    } catch (err) {
      setUploadError(err?.message || `Extracted Excel unavailable for ${doc.name}. Run extraction first.`)
    }
  }

  // Real file selection and upload (single or batch)
  const handleRealFileChange = async (e) => {
    await uploadFileBatch(e.target.files, uploadCategoryTarget, uploadChecklistTarget)
  }

  // Handle offline prototype sample fixture (never pretends to be real extraction)
  const handleSimulateDrop = (categoryKey, defaultFileName, checklistIds = []) => {
    const isProfessional = activeClient?.category?.includes('Professional')
    const sanitizedName = (activeClient?.name || 'Taxpayer').replace(/[^a-zA-Z0-9]/g, '_')
    const fileName = `${sanitizedName}_${isProfessional && categoryKey === 'FORM_16' ? 'Form16A_Receipts.pdf' : defaultFileName}`

    addDocument({
      name: fileName,
      category: categoryKey,
      subType: DOCUMENT_CATEGORIES[categoryKey]?.label || categoryKey,
      fileSize: '1.4 MB',
      fileSizeBytes: 1420000,
      fileHashSha256: 'local-demo-sample-fixture',
      pageCount: categoryKey === 'AIS' ? 7 : 3,
      checklistItemIds: checklistIds,
      processingStatus: 'UPLOADED',
      caReviewStatus: 'PENDING_REVIEW',
      extractionSupported: ['FORM_16', 'FORM_26AS', 'AIS', 'AIS / TIS'].includes(categoryKey),
      extractionEngine: 'DEMO_FIXTURE',
      evidenceScore: null,
      evidenceMethodology: 'COORDINATE_LOCALIZATION_RATIO',
      assessmentYear: effectiveAy,
      extractedData: {},
      citations: [],
      boundingCitations: [],
      isBackendSynced: false,
    })
    setUploadSuccessMsg(
      `Added local demo vault entry '${fileName}'. Upload a real PDF while signed in to run backend extraction.`
    )
  }

  // Open Missing Documents outreach dialog
  const handleOpenOutreachModal = () => {
    // Collect pending or requested items
    const pendingItems = dynamicChecklist.filter((i) => i.status !== 'RECEIVED' && i.status !== 'WAIVED')
    const itemIds = pendingItems.length > 0 ? pendingItems.map((i) => i.id) : ['salary-form16', 'tax-26as-traces']
    setSelectedMissingItemIds(itemIds)
    setOutreachCustomNotes('')
    generateOutreachPreview(itemIds, '')
    setIsOutreachModalOpen(true)
  }

  // Generate draft notice preview
  const generateOutreachPreview = async (itemIds, notes) => {
    setIsGeneratingNotice(true)
    setUploadError(null)
    try {
      const notice = await requestMissingDocuments(activeClient.id, itemIds, notes)
      setOutreachDraftNotice(notice)
    } catch (err) {
      setUploadError(err?.message || 'Failed generating missing-documents notice.')
      setIsOutreachModalOpen(false)
    } finally {
      setIsGeneratingNotice(false)
    }
  }

  // Confirm and record outreach
  const handleConfirmOutreach = () => {
    setIsOutreachModalOpen(false)
    setUploadSuccessMsg(
      `Draft outreach generated for ${activeClient?.name}. Checklist items marked as REQUESTED and logged to compliance audit trail.`
    )
  }

  // Handle Waive Item Action
  const handleConfirmWaive = async () => {
    if (!waiveModalItem || !waiveReasonText.trim()) return
    setUploadError(null)
    try {
      await updateDocumentReviewStatus(waiveModalItem.docId || 'sim-waive', 'WAIVED', '', waiveReasonText)
      setWaiveModalItem(null)
      setWaiveReasonText('')
      setUploadSuccessMsg(`Checklist item waived with reason recorded in compliance audit log.`)
    } catch (err) {
      setUploadError(err?.message || 'Unable to waive document.')
      setWaiveModalItem(null)
    }
  }

  const handleQuickVerifyDoc = async (docId) => {
    setUploadError(null)
    try {
      await updateDocumentReviewStatus(docId, 'VERIFIED', 'Verified against TRACES/ITR record')
      setUploadSuccessMsg('Document marked as VERIFIED.')
    } catch (err) {
      setUploadError(err?.message || 'Unable to verify document.')
    }
  }

  const handleDeleteDoc = async (docId) => {
    setUploadError(null)
    try {
      await deleteDocument(docId)
      setUploadSuccessMsg('Document removed from vault.')
    } catch (err) {
      setUploadError(err?.message || 'Unable to delete document.')
    }
  }

  if (!activeClient) {
    return (
      <>
        <div className="bg-white rounded-xl border border-slate-200 p-8 sm:p-10 max-w-xl mx-auto my-10 shadow-xs animate-in fade-in space-y-5 text-center">
          <div className="w-12 h-12 rounded-full bg-slate-100 flex items-center justify-center mx-auto text-slate-500">
            <FileText className="w-6 h-6" />
          </div>
          <div>
            <h3 className="text-base font-bold text-slate-900 mb-1.5">No Active Taxpayer Selected</h3>
            <p className="text-xs text-slate-600 leading-relaxed">
              The Document Vault stores tax PDFs separately for each customer. Choose or add a customer first before uploading Form 16, Form 26AS, AIS/TIS, or business statements.
            </p>
          </div>

          <div className="bg-slate-50 border border-slate-200 rounded-lg p-3.5 text-left text-xs text-slate-700 space-y-1.5">
            <p className="font-bold text-slate-900 text-[11px] uppercase tracking-wider">How to get started</p>
            <p>1. Click <strong>Sign In to Backend API</strong> to load saved clients, or open <strong>Firm &amp; Clients</strong> to select or add a customer.</p>
            <p>2. Return here to upload only the PDFs needed for that client&rsquo;s income profile.</p>
            <p>3. Run extraction to verify income and TDS numbers before reconciliation.</p>
          </div>

          <div className="flex flex-wrap items-center justify-center gap-2.5 pt-1">
            {!authSession?.access_token && (
              <button
                type="button"
                onClick={() => setShowAuthModal(true)}
                className="px-4 py-2 rounded-lg bg-slate-900 hover:bg-slate-800 text-white text-xs font-semibold shadow-xs transition-colors cursor-pointer"
              >
                Sign In to Backend API
              </button>
            )}
            <button
              type="button"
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

  const docActionsToolbar = (
    <div
      className={
        mergedToolbarEl
          ? 'px-3.5 sm:px-5 py-3 border-t border-[var(--cb-border)] bg-[var(--cb-bg-subtle)]/70 flex flex-col lg:flex-row lg:items-center justify-between gap-3'
          : 'bg-white dark:bg-[#1E151B] p-4 sm:p-5 rounded-2xl border border-[#E2E8F0] dark:border-[#382831] shadow-xs flex flex-col lg:flex-row lg:items-center justify-between gap-3'
      }
    >
      <div className="flex flex-wrap items-center gap-3 min-w-0">
        <span className="text-[11px] font-bold px-2.5 py-1 rounded-full bg-emerald-50 dark:bg-emerald-500/15 text-emerald-700 dark:text-emerald-300 border border-emerald-200 dark:border-emerald-500/30 cb-num shrink-0">
          {receivedCount} of {requiredCount} Received
        </span>
        <div className="w-28 bg-slate-200/80 dark:bg-[#291C24] rounded-full h-2 overflow-hidden shrink-0">
          <div
            className="bg-[#10B981] dark:bg-gradient-to-r dark:from-[#8B5CF6] dark:to-[#D8A47F] h-2 rounded-full transition-all duration-300"
            style={{ width: `${Math.min(100, Math.round((receivedCount / Math.max(1, requiredCount)) * 100))}%` }}
          />
        </div>
        <span className="text-xs text-[#64748B] dark:text-[#C8B8C1] truncate">
          Document checklist for <strong className="text-[#10243E] dark:text-[#FAF5F0]">{activeClient.name}</strong> (PDF, Excel, CSV, or photos)
        </span>
      </div>

      <div className="flex flex-wrap items-center gap-2 shrink-0">
        <button
          onClick={handleOpenClientUploadLink}
          data-testid="btn-client-upload-link"
          title="Generate a private shareable upload link so this client can upload documents directly into their isolated local folder"
          className="px-3 py-1.5 text-xs font-semibold rounded-lg bg-white dark:bg-[#291C24] border border-[#E2E8F0] dark:border-[#4D3744] hover:bg-[#F5F7FB] dark:hover:bg-[#35242E] text-[#172B45] dark:text-[#FAF5F0] shadow-2xs transition-colors flex items-center gap-1.5 cursor-pointer whitespace-nowrap shrink-0"
        >
          <Link2 className="w-3.5 h-3.5 text-[#0D9488] dark:text-[#D8A47F]" />
          <span>Client Upload Link</span>
        </button>

        <button
          onClick={handleOpenOutreachModal}
          title="Create a ready-to-send email or WhatsApp request for any missing client documents"
          className="px-3 py-1.5 text-xs font-semibold rounded-lg bg-white dark:bg-[#291C24] border border-[#E2E8F0] dark:border-[#4D3744] hover:bg-[#F5F7FB] dark:hover:bg-[#35242E] text-[#172B45] dark:text-[#FAF5F0] shadow-2xs transition-colors flex items-center gap-1.5 cursor-pointer whitespace-nowrap shrink-0"
        >
          <Send className="w-3.5 h-3.5 text-[#2563EB] dark:text-[#A78BFA]" />
          <span>{t('request_missing_docs')}</span>
        </button>

        <button
          onClick={() => setIsTaxDiscoveryOpen(true)}
          title="Update client income sources (Salary, Rent, Business, Capital Gains) to refresh checklist"
          className="px-3 py-1.5 text-xs font-semibold rounded-lg bg-white dark:bg-[#291C24] border border-[#E2E8F0] dark:border-[#4D3744] hover:bg-[#F5F7FB] dark:hover:bg-[#35242E] text-[#172B45] dark:text-[#FAF5F0] shadow-2xs transition-colors flex items-center gap-1.5 cursor-pointer whitespace-nowrap shrink-0"
        >
          <Sparkles className="w-3.5 h-3.5 text-[#0D9488] dark:text-[#D8A47F]" />
          <span>{t('intake_discovery')}</span>
        </button>

        <button
          onClick={handleStartExtraction}
          disabled={isSimulatingExtraction || activeClientDocs.length === 0}
          title="Read all uploaded client files and pull out income and TDS figures"
          className={`px-3.5 py-1.5 text-xs font-bold rounded-lg text-white transition-all flex items-center gap-1.5 shadow-xs whitespace-nowrap shrink-0 ${
            isSimulatingExtraction || activeClientDocs.length === 0
              ? 'bg-slate-400 dark:bg-[#3B2A34] cursor-not-allowed opacity-80'
              : 'bg-[#10243E] dark:bg-gradient-to-r dark:from-[#8B5CF6] dark:to-[#B87D56] hover:bg-[#17375B] dark:hover:opacity-95 cursor-pointer'
          }`}
        >
          <Sparkles className={`w-3.5 h-3.5 ${isSimulatingExtraction ? 'animate-spin' : 'text-[#2DD4BF] dark:text-white'}`} />
          <span>
            {isSimulatingExtraction ? 'Reading Files...' : t('run_doc_intelligence')}
          </span>
        </button>
      </div>
    </div>
  )

  return (
    <div className="space-y-5 animate-in fade-in duration-150">
      {/* Hidden multi-file input for real uploads */}
      <input
        type="file"
        multiple
        ref={fileInputRef}
        onChange={handleRealFileChange}
        accept=".pdf,.csv,.xlsx,.json,.png,.jpg,.jpeg"
        className="hidden"
      />

      {mergedToolbarEl ? createPortal(docActionsToolbar, mergedToolbarEl) : docActionsToolbar}

      {/* Upload Notification Alerts */}
      {!authSession?.access_token && (
        <div className="bg-slate-900 dark:bg-[#241920] text-slate-100 border border-slate-700 dark:border-[#382831] px-4 py-3 rounded-xl text-xs flex flex-col sm:flex-row sm:items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <AlertTriangle className="w-4 h-4 text-amber-400 shrink-0" />
            <span>
              Sign in to upload real PDF files and read client figures. Showing sample preview while signed out.
            </span>
          </div>
          <button
            type="button"
            onClick={() => setShowAuthModal(true)}
            className="px-3 py-1.5 rounded-lg bg-white text-slate-900 font-semibold hover:bg-slate-100 shrink-0 cursor-pointer"
          >
            Sign In
          </button>
        </div>
      )}

      {authError && authError !== uploadError && (
        <div role="alert" className="bg-rose-50 border border-rose-300 text-rose-800 px-4 py-3 rounded-xl text-xs flex items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <AlertTriangle className="w-4 h-4 text-rose-600 shrink-0" />
            <span>{authError}</span>
          </div>
          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={() => setShowAuthModal(true)}
              className="px-2.5 py-1 rounded bg-rose-700 text-white font-semibold hover:bg-rose-800 cursor-pointer"
            >
              Sign In
            </button>
            <button
              type="button"
              onClick={() => clearAuthError?.()}
              aria-label="Dismiss auth error"
              className="text-rose-600 hover:text-rose-900 cursor-pointer"
            >
              <X className="w-4 h-4" />
            </button>
          </div>
        </div>
      )}

      {uploadError && (
        <div role="alert" className="bg-rose-50 border border-rose-300 text-rose-800 px-4 py-3 rounded-xl text-xs flex items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <AlertTriangle className="w-4 h-4 text-rose-600 shrink-0" />
            <span>{uploadError}</span>
          </div>
          <div className="flex items-center gap-2 shrink-0">
            {uploadError.toLowerCase().includes('pan') && uploadError.toLowerCase().includes('invalid') && (
              <button
                type="button"
                onClick={() => navigate('/firm-clients')}
                className="px-2.5 py-1 rounded bg-rose-700 text-white font-semibold hover:bg-rose-800 cursor-pointer"
              >
                Update PAN in Client List
              </button>
            )}
            <button onClick={() => setUploadError(null)} className="text-rose-600 hover:text-rose-900 cursor-pointer">
              <X className="w-4 h-4" />
            </button>
          </div>
        </div>
      )}

      {uploadSuccessMsg && (
        <div className="bg-emerald-50 border border-emerald-300 text-emerald-800 px-4 py-3 rounded-xl text-xs flex items-center justify-between">
          <div className="flex items-center gap-2">
            <CheckCircle2 className="w-4 h-4 text-emerald-600 shrink-0" />
            <span>{uploadSuccessMsg}</span>
          </div>
          <button onClick={() => setUploadSuccessMsg(null)} className="text-emerald-600 hover:text-emerald-900 cursor-pointer">
            <X className="w-4 h-4" />
          </button>
        </div>
      )}

      {/* Reading Status Banner (When Active) */}
      {(isSimulatingExtraction || extractionStatusMsg) && (
        <div className="bg-white dark:bg-[#1E151B] rounded-xl p-4 border border-[#2563EB]/40 dark:border-[#8B5CF6]/40 shadow-sm flex items-center justify-between gap-4">
          <div className="flex items-center gap-2.5">
            <RefreshCw className="w-4 h-4 text-[#2563EB] dark:text-[#A78BFA] animate-spin shrink-0" />
            <div>
              <p className="text-xs font-bold text-[#142B4A] dark:text-[#FAF5F0]">
                Reading Uploaded Documents...
              </p>
              <p className="text-[11px] text-slate-600 dark:text-[#C8B8C1] mt-0.5">
                {extractionStatusMsg || `Checking and reading ${activeClientDocs.length} uploaded file(s)`}
              </p>
            </div>
          </div>
          <span className="text-[11px] font-semibold px-2.5 py-1 rounded bg-blue-50 dark:bg-[#8B5CF6]/20 text-[#2563EB] dark:text-[#E9D5FF] border border-blue-200 dark:border-[#A78BFA]/40">
            In Progress
          </span>
        </div>
      )}

      {/* Simple Summary Strip */}
      {activeClientDocs.length > 0 && (
        <div
          data-testid="post-extraction-summary-strip"
          className="grid grid-cols-2 sm:grid-cols-5 gap-2.5 bg-white dark:bg-[#1E151B] rounded-xl p-3.5 border border-slate-200 dark:border-[#382831] shadow-xs"
        >
          <div className="px-3 py-2 rounded-lg bg-[#F5F7FB] dark:bg-[#291C24] border border-slate-200 dark:border-[#4D3744]">
            <span className="text-[10px] font-bold uppercase text-slate-500 dark:text-[#C8B8C1] block">Figures Found</span>
            <span className="text-base font-bold text-[#142B4A] dark:text-[#FAF5F0]">{extractionSummaryStats.totalExtractedFields}</span>
          </div>
          <div className="px-3 py-2 rounded-lg bg-emerald-50/70 dark:bg-emerald-500/10 border border-emerald-200 dark:border-emerald-500/30">
            <span className="text-[10px] font-bold uppercase text-emerald-800 dark:text-emerald-300 block">Checked Files</span>
            <span className="text-base font-bold text-[#10B981]">{extractionSummaryStats.validatedDocs}/{activeClientDocs.length}</span>
          </div>
          <div className="px-3 py-2 rounded-lg bg-amber-50/70 dark:bg-[#D8A47F]/15 border border-amber-200 dark:border-[#D8A47F]/35">
            <span className="text-[10px] font-bold uppercase text-amber-800 dark:text-[#F0C9A4] block">Pending Docs</span>
            <span className="text-base font-bold text-[#F59E0B]">{extractionSummaryStats.missingChecklistCount}</span>
          </div>
          <div className="px-3 py-2 rounded-lg bg-rose-50/60 dark:bg-rose-500/10 border border-rose-200 dark:border-rose-500/30">
            <span className="text-[10px] font-bold uppercase text-rose-800 dark:text-rose-300 block">Needs CA Check</span>
            <span className="text-base font-bold text-[#DC2626]">{extractionSummaryStats.reviewRequiredCount}</span>
          </div>
          <div className="px-3 py-2 rounded-lg bg-indigo-50/60 dark:bg-[#8B5CF6]/15 border border-indigo-200 dark:border-[#A78BFA]/30">
            <span className="text-[10px] font-bold uppercase text-indigo-800 dark:text-[#DDD6FE] block">Duplicate Files</span>
            <span className="text-base font-bold text-[#6366F1] dark:text-[#C4B5FD]">{extractionSummaryStats.duplicateLedgerCount}</span>
          </div>
        </div>
      )}

      {/* Simple 3-Step Guide */}
      <div className="bg-slate-50 dark:bg-[#1E151B] border border-slate-200 dark:border-[#382831] rounded-xl px-4 py-3 text-xs text-slate-700 dark:text-[#E6DBD5] flex flex-col lg:flex-row lg:items-center justify-between gap-2">
        <div className="flex flex-wrap items-center gap-x-4 gap-y-1">
          <span>
            <strong className="text-slate-900 dark:text-[#FAF5F0]">1. Upload:</strong> Add Form 16, 26AS, AIS, or bank files below.
          </span>
          <span className="hidden sm:inline text-slate-300 dark:text-[#533C4A]">→</span>
          <span>
            <strong className="text-slate-900 dark:text-[#FAF5F0]">2. Read:</strong> Click <strong>Read Documents</strong> to pull out amounts and page proofs.
          </span>
          <span className="hidden sm:inline text-slate-300 dark:text-[#533C4A]">→</span>
          <span>
            <strong className="text-slate-900 dark:text-[#FAF5F0]">3. Reconcile:</strong> Click <strong>Continue to Match 26AS &amp; Tax Calculation</strong>.
          </span>
        </div>
        <span className="text-[11px] font-medium text-slate-500 dark:text-[#C8B8C1] shrink-0">
          {activeClientDocs.length === 0
            ? 'Next: Upload client documents below'
            : activeClientDocs.some((d) => d.processingStatus !== 'PARSED')
            ? 'Next: Click Read Documents'
            : 'Ready for Reconciliation ✓'}
        </span>
      </div>

      {/* Tabs */}
      <div className="flex items-center gap-2 border-b border-slate-200 dark:border-[#382831] overflow-x-auto">
        <button
          onClick={() => setActiveTab('VAULT')}
          className={`pb-3 px-3 text-xs font-semibold border-b-2 transition-colors cursor-pointer flex items-center gap-2 whitespace-nowrap shrink-0 ${
            activeTab === 'VAULT'
              ? 'border-blue-600 text-blue-700 dark:border-[#A78BFA] dark:text-[#C4B5FD]'
              : 'border-transparent text-slate-500 hover:text-slate-800 dark:text-[#C8B8C1] dark:hover:text-[#FAF5F0]'
          }`}
        >
          <Layers className="w-4 h-4 shrink-0" />
          <span>{t('tab_upload_vault')} ({activeClientDocs.length} Files)</span>
        </button>

        <button
          onClick={() => setActiveTab('CHECKLIST')}
          className={`pb-3 px-3 text-xs font-semibold border-b-2 transition-colors cursor-pointer flex items-center gap-2 whitespace-nowrap shrink-0 ${
            activeTab === 'CHECKLIST'
              ? 'border-blue-600 text-blue-700 dark:border-[#A78BFA] dark:text-[#C4B5FD]'
              : 'border-transparent text-slate-500 hover:text-slate-800 dark:text-[#C8B8C1] dark:hover:text-[#FAF5F0]'
          }`}
        >
          <FileCheck2 className="w-4 h-4 shrink-0" />
          <span>{t('tab_checklist')} ({dynamicChecklist.length} Items)</span>
        </button>

        <button
          onClick={() => setActiveTab('EXTRACTED_REVIEW')}
          className={`pb-3 px-3 text-xs font-semibold border-b-2 transition-colors cursor-pointer flex items-center gap-2 whitespace-nowrap shrink-0 ${
            activeTab === 'EXTRACTED_REVIEW'
              ? 'border-blue-600 text-blue-700 dark:border-[#A78BFA] dark:text-[#C4B5FD]'
              : 'border-transparent text-slate-500 hover:text-slate-800 dark:text-[#C8B8C1] dark:hover:text-[#FAF5F0]'
          }`}
        >
          <Sparkles className={`w-4 h-4 shrink-0 ${activeTab === 'EXTRACTED_REVIEW' ? 'text-blue-600 dark:text-[#A78BFA]' : ''}`} />
          <span>{t('tab_extracted_review')}</span>
        </button>

        <button
          onClick={() => setActiveTab('GST_LEDGER')}
          data-testid="tab-gst-bills-ledger"
          className={`pb-3 px-3 text-xs font-semibold border-b-2 transition-colors cursor-pointer flex items-center gap-2 whitespace-nowrap shrink-0 ${
            activeTab === 'GST_LEDGER'
              ? 'border-blue-600 text-blue-700 dark:border-[#A78BFA] dark:text-[#C4B5FD]'
              : 'border-transparent text-slate-500 hover:text-slate-800 dark:text-[#C8B8C1] dark:hover:text-[#FAF5F0]'
          }`}
        >
          <Receipt className={`w-4 h-4 shrink-0 ${activeTab === 'GST_LEDGER' ? 'text-blue-600 dark:text-[#A78BFA]' : ''}`} />
          <span>GST Bills &amp; Ledger</span>
        </button>

        <button
          onClick={() => setActiveTab('VALIDATION')}
          className={`pb-3 px-3 text-xs font-semibold border-b-2 transition-colors cursor-pointer flex items-center gap-2 whitespace-nowrap shrink-0 ${
            activeTab === 'VALIDATION'
              ? 'border-blue-600 text-blue-700 dark:border-[#A78BFA] dark:text-[#C4B5FD]'
              : 'border-transparent text-slate-500 hover:text-slate-800 dark:text-[#C8B8C1] dark:hover:text-[#FAF5F0]'
          }`}
        >
          <ShieldCheck className={`w-4 h-4 shrink-0 ${activeTab === 'VALIDATION' ? 'text-blue-600 dark:text-[#A78BFA]' : ''}`} />
          <span>Data Checks</span>
        </button>

        <button
          onClick={() => setActiveTab('HISTORY')}
          className={`pb-3 px-3 text-xs font-semibold border-b-2 transition-colors cursor-pointer flex items-center gap-2 whitespace-nowrap shrink-0 ${
            activeTab === 'HISTORY'
              ? 'border-blue-600 text-blue-700 dark:border-[#A78BFA] dark:text-[#C4B5FD]'
              : 'border-transparent text-slate-500 hover:text-slate-800 dark:text-[#C8B8C1] dark:hover:text-[#FAF5F0]'
          }`}
        >
          <Clock className="w-4 h-4 shrink-0" />
          <span>{t('tab_history')}</span>
        </button>
      </div>

      {/* TAB 1: SMART UPLOAD VAULT WITH ADAPTIVE CUSTOMER-SPECIFIC DROPZONES */}
      {activeTab === 'VAULT' && (
        <div className="space-y-6">
          {/* Synthetic Demo Journey Real-File Loader (only in Investor Demo Sandbox) */}
          {activeClient?.isSyntheticDemo && demoManifest?.files && (() => {
            const caseKey = activeClient.syntheticCaseKey || ''
            const matchingSamples = demoManifest.files.filter((f) => {
              const rel = String(f.file || '')
              return (
                (!caseKey || rel.startsWith(caseKey)) &&
                /\.(pdf|csv|xlsx|png|jpg|jpeg)$/i.test(rel)
              )
            })
            const inferCategory = (rel) => {
              const low = String(rel || '').toLowerCase()
              if (low.includes('form16')) return 'FORM_16'
              if (low.includes('26as')) return 'FORM_26AS'
              if (low.includes('ais') || low.includes('tis')) return 'AIS'
              if (low.includes('gst')) return 'GST_RETURN'
              if (low.includes('bank') || low.includes('interest') || low.includes('loan') || low.includes('transfer')) return 'BANK_STATEMENT'
              if (low.includes('rent') || low.includes('municipal')) return 'PROPERTY_DOCUMENT'
              if (
                low.includes('sales') ||
                low.includes('profit') ||
                low.includes('expense') ||
                low.includes('ledger') ||
                low.includes('pl_') ||
                low.includes('balance') ||
                low.includes('invoice')
              ) {
                return 'BUSINESS_RECORD'
              }
              return 'OTHER_PROOF'
            }
            const handleDemoUpload = async (sample) => {
              setIsUploading(true)
              setUploadError(null)
              setUploadSuccessMsg(null)
              try {
                const up = await loadDemoSampleFileToCase(
                  sample.file,
                  inferCategory(sample.file),
                  activeClient
                )
                if (up?.processing_status === 'PARSED' && runClientReconciliation) {
                  const ayClean = String(effectiveAy || '2026-27').replace(/^AY\s*/i, '')
                  await runClientReconciliation(activeClient.id, resolveEffectiveCaseId(), ayClean).catch(() => null)
                }
                setUploadSuccessMsg(`Uploaded & extracted demo source '${sample.file}' through live pipeline.`)
              } catch (err) {
                setUploadError(err?.message || `Failed to load demo source '${sample.file}'.`)
              } finally {
                setIsUploading(false)
              }
            }
            if (!matchingSamples.length) return null
            return (
              <div className="bg-slate-50 dark:bg-[#1E151B] border border-slate-200 dark:border-[#382831] rounded-xl p-4 space-y-3">
                <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
                  <div>
                    <h4 className="text-xs font-bold text-slate-900 dark:text-[#FAF5F0]">
                      Sample Client Documents — {activeClient.name}
                    </h4>
                    <p className="text-[11px] text-slate-500 dark:text-[#C8B8C1]">
                      Click any sample file below to add and read it right away.
                    </p>
                  </div>
                  <div className="flex flex-wrap items-center gap-2 shrink-0">
                    {matchingSamples.some((s) => s.phase === 'gst_sample') && (
                      <button
                        type="button"
                        disabled={isUploading}
                        data-testid="load-gst-sample-bills-btn"
                        onClick={async () => {
                          const gstSamples = matchingSamples.filter((s) => s.phase === 'gst_sample' && !s.duplicate_of)
                          for (const s of gstSamples) {
                            await handleDemoUpload(s)
                          }
                        }}
                        className="px-3 py-1.5 rounded-lg bg-indigo-600 hover:bg-indigo-700 text-white text-xs font-semibold shrink-0 disabled:opacity-60 cursor-pointer"
                      >
                        Load GST Bills
                      </button>
                    )}
                    <button
                      type="button"
                      disabled={isUploading}
                      data-testid="load-all-initial-demo-docs"
                      onClick={async () => {
                        const initials = matchingSamples.filter(
                          (s) =>
                            !s.duplicate_of &&
                            s.phase !== 'follow_up' &&
                            s.phase !== 'gst_sample' &&
                            !String(s.file || '').toLowerCase().includes('follow_up') &&
                            !String(s.file || '').toLowerCase().includes('followup')
                        )
                        for (const s of initials) {
                          await handleDemoUpload(s)
                        }
                      }}
                      className="px-3 py-1.5 rounded-lg bg-slate-900 dark:bg-[#8B5CF6] hover:bg-slate-800 dark:hover:bg-[#7C3AED] text-white text-xs font-semibold shrink-0 disabled:opacity-60 cursor-pointer"
                    >
                      Upload All Sample Docs
                    </button>
                  </div>
                </div>
                <div className="flex flex-wrap gap-2">
                  {matchingSamples.map((sample) => {
                    const fname = String(sample.file || '').split('/').pop()
                    const isFollowup =
                      sample.phase === 'follow_up' ||
                      String(sample.file || '').toLowerCase().includes('follow_up') ||
                      String(sample.file || '').toLowerCase().includes('followup')
                    const isGstSample = sample.phase === 'gst_sample'
                    return (
                      <button
                        key={sample.file}
                        type="button"
                        disabled={isUploading}
                        onClick={() => handleDemoUpload(sample)}
                        className={`px-2.5 py-1.5 rounded-lg border text-[11px] font-medium inline-flex items-center gap-1.5 transition-colors cursor-pointer disabled:opacity-50 ${
                          isFollowup
                            ? 'bg-amber-50 border-amber-200 text-amber-900 hover:bg-amber-100'
                            : isGstSample
                            ? 'bg-indigo-50 border-indigo-200 text-indigo-900 hover:bg-indigo-100'
                            : 'bg-white border-slate-200 text-slate-700 hover:bg-slate-100'
                        }`}
                      >
                        <Upload className="w-3 h-3" />
                        <span>{fname}</span>
                        {isFollowup && <span className="text-[9px] font-bold uppercase px-1 rounded bg-amber-200/70">Follow-up</span>}
                        {isGstSample && <span className="text-[9px] font-bold uppercase px-1 rounded bg-indigo-200/70">GST</span>}
                      </button>
                    )
                  })}
                </div>
              </div>
            )
          })()}

          {/* Drag-and-Drop Multi-File Batch Dropzone */}
          <div
            onDragOver={(e) => {
              e.preventDefault()
              setIsDraggingFiles(true)
            }}
            onDragLeave={() => setIsDraggingFiles(false)}
            onDrop={async (e) => {
              e.preventDefault()
              setIsDraggingFiles(false)
              if (e.dataTransfer?.files?.length) {
                await uploadFileBatch(e.dataTransfer.files, uploadCategoryTarget || 'OTHER_PROOF', [])
              }
            }}
            className={`rounded-xl border-2 border-dashed p-4 space-y-3 transition-colors ${
              isDraggingFiles
                ? 'border-[#2563EB] bg-blue-50/80'
                : 'border-slate-300 bg-white hover:border-[#2563EB]/60'
            }`}
          >
            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
              <div className="flex items-center gap-3">
                <div className="w-9 h-9 rounded-lg bg-[#F5F7FB] border border-slate-200 flex items-center justify-center text-[#2563EB] shrink-0">
                  <Upload className="w-4 h-4" />
                </div>
                <div>
                  <p className="text-xs font-bold text-[#142B4A]">
                    Drag &amp; Drop Financial Documents Here (Batch Multi-File Upload)
                  </p>
                  <p className="text-[11px] text-slate-500">
                    Accepts Form 16/16A, 26AS, AIS/TIS, Bank Statements, Interest Certs, FD Advice, Salary Slips, GPF, or Invoices (PDF, Excel, CSV, Image).
                  </p>
                </div>
              </div>
              <button
                type="button"
                disabled={isUploading}
                data-testid="browse-batch-upload-btn"
                onClick={() => handleTriggerFileInput(uploadCategoryTarget || 'OTHER_PROOF', [])}
                className="px-3.5 py-2 rounded-lg bg-[#2563EB] hover:bg-blue-700 text-white text-xs font-semibold shrink-0 cursor-pointer disabled:opacity-60"
              >
                {isUploading ? 'Uploading...' : 'Browse & Batch Upload'}
              </button>
            </div>
            <div className="flex flex-wrap items-center gap-3 pt-2 border-t border-slate-100 text-[11px]">
              <label className="flex items-center gap-1.5 text-slate-700 font-medium">
                <span>Upload Category:</span>
                <select
                  aria-label="Select Upload Category"
                  data-testid="vault-upload-category-select"
                  value={uploadCategoryTarget}
                  onChange={(e) => setUploadCategoryTarget(e.target.value)}
                  className="bg-slate-50 border border-slate-200 rounded-md px-2 py-1 text-xs font-semibold text-slate-800"
                >
                  {Object.values(DOCUMENT_CATEGORIES).map((cat) => (
                    <option key={cat.id} value={cat.id}>
                      {cat.label}
                    </option>
                  ))}
                </select>
              </label>
              <label className="flex items-center gap-1.5 text-slate-700">
                <span>PDF Password (Optional):</span>
                <input
                  type="password"
                  value={uploadDocPassword}
                  onChange={(e) => setUploadDocPassword(e.target.value)}
                  placeholder="If encrypted"
                  className="bg-slate-50 border border-slate-200 rounded-md px-2 py-1 text-xs w-28"
                />
              </label>
              <label className="inline-flex items-center gap-1.5 text-slate-700 cursor-pointer">
                <input
                  type="checkbox"
                  checked={rejectDuplicatesOnUpload}
                  onChange={(e) => setRejectDuplicatesOnUpload(e.target.checked)}
                  className="accent-blue-600"
                />
                <span>Reject exact SHA-256 duplicates</span>
              </label>
            </div>
          </div>

          {activeChecklistItems.some((item) => item.status !== 'RECEIVED') && (
            <div
              data-testid="vault-missing-requirements-banner"
              className="bg-amber-50/70 border border-amber-200 rounded-xl px-4 py-3 text-xs space-y-2"
            >
              <div className="flex items-center justify-between gap-2">
                <span className="font-bold text-amber-950">
                  Missing Document Requirements ({activeChecklistItems.filter((i) => i.status !== 'RECEIVED').length} pending)
                </span>
                <span className="text-[11px] text-amber-800">
                  Files stored permanently in client&apos;s local AY directory upon upload
                </span>
              </div>
              <div className="flex flex-wrap gap-1.5">
                {activeChecklistItems
                  .filter((i) => i.status !== 'RECEIVED')
                  .map((item) => (
                    <button
                      key={item.id}
                      type="button"
                      onClick={() => handleTriggerFileInput(item.uploadCategory || 'OTHER_PROOF', [item.id])}
                      className="px-2.5 py-1 rounded-md bg-white border border-amber-300 hover:bg-amber-100/70 text-amber-950 text-[11px] font-medium cursor-pointer"
                    >
                      + {item.title}
                    </button>
                  ))}
              </div>
            </div>
          )}

          {/* Compact Customer-Specific Document Checklist (No redundant giant upload cards) */}
          <div className="bg-white rounded-xl border border-slate-200 px-4 py-3 space-y-2.5">
            <div className="flex items-center justify-between gap-2">
              <span className="text-[11px] font-bold uppercase tracking-wider text-slate-600">
                Expected Documents for {activeClient.name}
              </span>
              <span className="text-[11px] text-slate-500">
                Click any item below or drag &amp; drop all files above
              </span>
            </div>
            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-2.5">
              {adaptiveDropzones.map((slot) => {
                const IconComp = DOCUMENT_CATEGORIES[slot.category]?.icon || FileText
                return (
                  <button
                    key={slot.id}
                    type="button"
                    data-testid={`dropzone-${slot.category}`}
                    onClick={() => handleTriggerFileInput(slot.category, slot.checklistItemIds)}
                    disabled={isUploading}
                    title={slot.description}
                    className={`text-left rounded-lg border px-3 py-2.5 transition-all flex items-start justify-between gap-2 cursor-pointer disabled:opacity-60 ${
                      slot.isPresent
                        ? 'border-emerald-200 bg-emerald-50/40 hover:bg-emerald-50'
                        : 'border-slate-200 bg-slate-50/60 hover:border-blue-300 hover:bg-blue-50/30'
                    }`}
                  >
                    <div className="min-w-0">
                      <div className="flex items-center gap-1.5 mb-1">
                        <IconComp
                          className={`w-3.5 h-3.5 shrink-0 ${
                            slot.isPresent ? 'text-emerald-600' : 'text-slate-400'
                          }`}
                        />
                        <span
                          className={`text-[10px] font-bold uppercase tracking-wider px-1.5 py-0.5 rounded border ${
                            slot.isPresent
                              ? 'bg-emerald-100 text-emerald-800 border-emerald-200'
                              : slot.isMandatory
                              ? 'bg-slate-900 text-white border-slate-900'
                              : 'bg-slate-100 text-slate-600 border-slate-200'
                          }`}
                        >
                          {slot.isPresent ? 'Present ✓' : slot.badge}
                        </span>
                      </div>
                      <p className="text-xs font-semibold text-slate-800 leading-snug truncate">
                        {slot.title}
                      </p>
                    </div>
                  </button>
                )
              })}
            </div>
          </div>

          {/* Primary Next-Step CTA Bar after uploading documents */}
          {activeClientDocs.length > 0 && (
            <div className="bg-slate-50 border border-slate-200 rounded-xl p-4 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
              <div className="text-xs text-slate-700">
                <p className="font-bold text-slate-900">
                  {activeClientDocs.length} document(s) staged in Vault for {activeClient.name}
                </p>
                <p className="text-[11px] text-slate-500 mt-0.5">
                  Figures from your client&apos;s documents are verified and organized automatically before tax computation.
                </p>
              </div>
              <div className="flex flex-wrap items-center gap-2 shrink-0">
                <button
                  type="button"
                  onClick={() => {
                    if (authSession?.access_token) {
                      handleStartExtraction()
                    } else {
                      setActiveTab('EXTRACTED_REVIEW')
                    }
                  }}
                  disabled={isSimulatingExtraction}
                  className="px-3.5 py-2 rounded-lg bg-white hover:bg-slate-100 text-slate-800 border border-slate-300 text-xs font-semibold flex items-center gap-1.5 cursor-pointer"
                >
                  <Sparkles className="w-3.5 h-3.5 text-blue-600" />
                  <span>Inspect Extracted Data</span>
                </button>
                <button
                  type="button"
                  onClick={async () => {
                    if (authSession?.access_token && ensureClientSynced && runClientReconciliation) {
                      const synced = await ensureClientSynced(activeClient).catch(() => null)
                      const cid = synced?.clientId || activeClient.id
                      const caseId = synced?.caseId || resolveEffectiveCaseId()
                      const ayClean = String(effectiveAy || '2025-26').replace(/^AY\s*/i, '')
                      await runClientReconciliation(cid, caseId, ayClean).catch(() => null)
                    }
                    navigate('/tax-reconciliation')
                  }}
                  className="px-4 py-2 rounded-lg bg-slate-900 hover:bg-slate-800 text-white text-xs font-bold flex items-center gap-1.5 shadow-xs cursor-pointer"
                >
                  <span>Proceed to Tax & 3-Way Reconciliation</span>
                  <ArrowRight className="w-3.5 h-3.5" />
                </button>
              </div>
            </div>
          )}

          {/* Active Client's Uploaded Files Table */}
          <div className="bg-white rounded-xl border border-slate-200 shadow-xs overflow-hidden">
            <div className="p-4 border-b border-slate-100 flex items-center justify-between bg-slate-50/50">
              <div>
                <h3 className="text-sm font-bold text-slate-900">
                  Document Vault for {activeClient.name} ({activeClient.pan})
                </h3>
                <p className="text-xs text-slate-500">
                  {activeClientDocs.length} client document(s) stored and ready for review
                </p>
              </div>
              <span className="text-xs font-semibold px-2.5 py-1 rounded bg-blue-50 text-blue-800 border border-blue-200">
                Assessment Year: {effectiveAy}
              </span>
            </div>

            <div className="overflow-x-auto">
              <table className="w-full text-left border-collapse text-xs">
                <thead>
                  <tr className="bg-slate-50/80 border-b border-slate-200 text-slate-500 font-semibold uppercase text-[10px] tracking-wider">
                    <th className="py-2.5 px-4">Document Name</th>
                    <th className="py-2.5 px-3">Document Type</th>
                    <th className="py-2.5 px-3">Upload &amp; Checksum</th>
                    <th className="py-2.5 px-3">Extraction Status</th>
                    <th className="py-2.5 px-3">Validation Status</th>
                    <th className="py-2.5 px-3 text-center">Extracted Fields</th>
                    <th className="py-2.5 px-3 text-center">Review Issues</th>
                    <th className="py-2.5 px-4 text-right">Actions</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {activeClientDocs.length === 0 ? (
                    <tr>
                      <td colSpan={8} className="py-10 px-6 text-center text-slate-600">
                        <FileText className="w-7 h-7 mx-auto mb-2 text-slate-400" />
                        <p className="font-bold text-slate-900 text-sm">No documents uploaded yet for {activeClient.name}</p>
                        <p className="text-xs text-slate-500 mt-1 max-w-lg mx-auto leading-relaxed">
                          Upload required PDFs using the matching category cards above (tailored automatically to this customer&rsquo;s income profile).
                          {activeDocBreakdown?.missingMandatoryCategories?.length > 0 && (
                            <>
                              {' '}
                              <strong className="text-slate-700">
                                {activeDocBreakdown.missingMandatoryCategories.length} mandatory category upload(s) pending.
                              </strong>
                            </>
                          )}
                        </p>
                      </td>
                    </tr>
                  ) : (
                    activeClientDocs.map((doc) => {
                      const reviewStatus = doc.caReviewStatus || doc.ca_review_status || 'PENDING_REVIEW'
                      const procStatus = doc.processingStatus || doc.processing_status || 'UPLOADED'
                      const extractedCount = countLeafFields(doc.extractedData)
                      const reviewIssuesCount =
                        (doc.requiresManualReview ? 1 : 0) +
                        (['FAILED', 'OCR_REVIEW', 'UNSUPPORTED_FORMAT'].includes(String(procStatus).toUpperCase()) ? 1 : 0) +
                        (reviewStatus === 'PENDING_REVIEW' ? 1 : 0)

                      return (
                        <tr key={doc.id} className="hover:bg-slate-50 transition-colors">
                          <td className="py-3 px-4">
                            <div className="flex items-center gap-2.5">
                              <FileText className="w-4 h-4 text-[#2563EB] shrink-0" />
                              <div>
                                <div className="flex items-center gap-1.5">
                                  <p className="font-semibold text-slate-900 truncate max-w-xs" title={doc.originalFilename || doc.name}>
                                    {doc.originalFilename || doc.name}
                                  </p>
                                  <span className="text-[10px] font-mono px-1.5 py-0.2 rounded bg-slate-100 text-slate-600 border border-slate-200">
                                    v{doc.versionNumber || 1}
                                  </span>
                                  {doc.isDuplicate && (
                                    <span
                                      data-testid={`doc-duplicate-badge-${doc.id}`}
                                      title={doc.duplicateOfDocId ? `Duplicate of ${doc.duplicateOfDocId}` : 'Duplicate file'}
                                      className="text-[9.5px] font-bold px-1.5 py-0.2 rounded bg-amber-100 text-amber-900 border border-amber-300"
                                    >
                                      DUPLICATE
                                    </span>
                                  )}
                                </div>
                                <p className="text-[11px] text-slate-400 font-mono">
                                  {doc.fileSize || '—'} • {doc.pageCount || 1} pg • {formatDate(doc.uploadDate || doc.uploaded_at, true)}
                                </p>
                              </div>
                            </div>
                          </td>

                          <td className="py-3 px-3">
                            <div className="space-y-1">
                              <span className="font-semibold text-slate-800 bg-slate-100 px-2 py-0.5 rounded border border-slate-200 inline-block">
                                {DOCUMENT_CATEGORIES[doc.category]?.label || doc.category}
                              </span>
                              {doc.detectedDocumentType && (
                                <div className="flex items-center gap-1 text-[10px] text-slate-500 font-mono">
                                  <span>Detected: {doc.detectedDocumentType}</span>
                                  {doc.isBackendSynced && (doc.classificationUncertain || doc.detectedDocumentType === 'UNCLASSIFIED') && (
                                    <select
                                      aria-label={`Override classification for ${doc.name}`}
                                      disabled={overridingDocId === doc.id}
                                      defaultValue=""
                                      onChange={(e) => handleManualDocClassification(doc.id, e.target.value)}
                                      className="ml-1 border border-amber-300 bg-amber-50 text-amber-900 rounded px-1 py-0.5 text-[10px]"
                                    >
                                      <option value="" disabled>Set type...</option>
                                      <option value="FORM_16_PART_A">Form 16 Part A</option>
                                      <option value="FORM_16_PART_B">Form 16 Part B</option>
                                      <option value="FORM_16A">Form 16A</option>
                                      <option value="FORM_26AS">Form 26AS</option>
                                      <option value="AIS">AIS</option>
                                      <option value="TIS">TIS</option>
                                      <option value="BANK_STATEMENT">Bank Statement</option>
                                      <option value="BANK_INTEREST_CERTIFICATE">Interest Cert</option>
                                      <option value="FIXED_DEPOSIT_ADVICE">FD Advice</option>
                                      <option value="SALARY_SLIP">Salary Slip</option>
                                      <option value="GPF_STATEMENT">GPF Statement</option>
                                      <option value="SUPPORTING_CERTIFICATE">Supporting Cert</option>
                                    </select>
                                  )}
                                </div>
                              )}
                            </div>
                          </td>

                          <td className="py-3 px-3 font-mono text-[10px] text-slate-600">
                            <span className="inline-block px-2 py-0.5 rounded bg-emerald-50 text-emerald-800 border border-emerald-200 font-sans font-bold mr-1">
                              STORED
                            </span>
                            {doc.isDuplicate && (
                              <span className="inline-block px-1.5 py-0.5 rounded bg-amber-50 text-amber-800 border border-amber-200 font-sans font-semibold mr-1">
                                Dup
                              </span>
                            )}
                            {doc.fileHashSha256 ? `${doc.fileHashSha256.substring(0, 8)}…` : 'Vault'}
                          </td>

                          <td className="py-3 px-3">
                            <span
                              className={`text-[10px] font-bold px-2 py-0.5 rounded border ${
                                procStatus === 'PARSED' || procStatus === 'EXTRACTED'
                                  ? 'bg-emerald-50 text-emerald-800 border-emerald-200'
                                  : procStatus === 'FAILED' || procStatus === 'OCR_REVIEW'
                                  ? 'bg-rose-50 text-rose-800 border-rose-200'
                                  : 'bg-amber-50 text-amber-800 border-amber-200'
                              }`}
                            >
                              {procStatus}
                            </span>
                          </td>

                          <td className="py-3 px-3">
                            <div className="flex items-center gap-1.5">
                              <span
                                className={`text-[10px] font-bold px-2 py-0.5 rounded border ${
                                  reviewStatus === 'VERIFIED'
                                    ? 'bg-emerald-100 text-emerald-800 border-emerald-300'
                                    : reviewStatus === 'WAIVED'
                                    ? 'bg-slate-100 text-slate-700 border-slate-300'
                                    : reviewStatus === 'REJECTED'
                                    ? 'bg-rose-100 text-rose-800 border-rose-300'
                                    : 'bg-amber-100 text-amber-900 border-amber-300'
                                }`}
                              >
                                {reviewStatus}
                              </span>
                              {reviewStatus !== 'VERIFIED' && (
                                <button
                                  onClick={() => handleQuickVerifyDoc(doc.id)}
                                  title="Mark as Verified by CA"
                                  className="p-1 rounded hover:bg-emerald-50 text-emerald-700 border border-transparent hover:border-emerald-200 cursor-pointer"
                                >
                                  <Check className="w-3 h-3" />
                                </button>
                              )}
                            </div>
                          </td>

                          <td className="py-3 px-3 text-center font-mono font-bold text-[#142B4A]">
                            {extractedCount}
                          </td>

                          <td className="py-3 px-3 text-center">
                            <span
                              className={`text-[11px] font-bold px-2 py-0.5 rounded-full ${
                                reviewIssuesCount > 0
                                  ? 'bg-amber-100 text-amber-900'
                                  : 'bg-emerald-100 text-emerald-800'
                              }`}
                            >
                              {reviewIssuesCount}
                            </span>
                          </td>

                          <td className="py-3 px-4 text-right">
                            <div className="inline-flex items-center gap-1.5">
                              <button
                                type="button"
                                onClick={() => setSelectedDocForPreview(doc)}
                                className="px-2.5 py-1 rounded bg-slate-100 hover:bg-slate-200 text-slate-700 font-semibold text-[11px] transition-colors inline-flex items-center gap-1 cursor-pointer"
                              >
                                <Eye className="w-3 h-3" />
                                <span>Preview</span>
                              </button>
                              {doc.isBackendSynced && (
                                <button
                                  type="button"
                                  title="Download original uploaded file from local vault"
                                  onClick={() => handleDownloadOriginalDoc(doc)}
                                  className="px-2 py-1 rounded bg-white border border-slate-200 hover:bg-slate-50 text-slate-700 font-semibold text-[11px] inline-flex items-center gap-1 cursor-pointer"
                                >
                                  <Download className="w-3 h-3" />
                                  <span>Original</span>
                                </button>
                              )}
                              <button
                                onClick={() => handleDeleteDoc(doc.id)}
                                title="Delete document from vault"
                                className="p-1.5 rounded hover:bg-rose-50 text-slate-400 hover:text-rose-600 transition-colors cursor-pointer"
                              >
                                <Trash2 className="w-3.5 h-3.5" />
                              </button>
                            </div>
                          </td>
                        </tr>
                      )
                    })
                  )}
                </tbody>
              </table>
            </div>
          </div>
        </div>
      )}

      {/* TAB 2: PERSONALISED DYNAMIC CHECKLIST TABLE */}
      {activeTab === 'CHECKLIST' && (
        <div className="bg-white rounded-xl border border-slate-200 shadow-xs overflow-hidden">
          <div className="p-4 border-b border-slate-100 flex flex-col sm:flex-row sm:items-center justify-between gap-3 bg-slate-50/50">
            <div>
              <h3 className="text-sm font-bold text-slate-900">
                Personalised Document Checklist ({dynamicChecklist.length} Requirements)
              </h3>
              <p className="text-xs text-slate-500">
                Generated from client's intake discovery answers. Statuses: Required, Requested, Received, Under Review, Waived.
              </p>
            </div>
            <div className="flex items-center gap-2">
              <button
                onClick={handleOpenOutreachModal}
                className="px-3 py-1.5 rounded-lg bg-blue-600 hover:bg-blue-500 text-white text-xs font-semibold shadow-xs transition-colors flex items-center gap-1.5 cursor-pointer"
              >
                <Send className="w-3.5 h-3.5" />
                <span>Request Pending ({dynamicChecklist.filter((i) => i.status !== 'RECEIVED' && i.status !== 'WAIVED').length})</span>
              </button>
            </div>
          </div>

          <div className="overflow-x-auto">
            <table className="w-full text-left border-collapse text-xs">
              <thead>
                <tr className="bg-slate-50/80 border-b border-slate-200 text-slate-500 font-semibold uppercase text-[10px] tracking-wider">
                  <th className="py-2.5 px-4">Requirement / Document Title</th>
                  <th className="py-2.5 px-3">Tax Head / Category</th>
                  <th className="py-2.5 px-3">Statutory Justification (Why Needed)</th>
                  <th className="py-2.5 px-3">Checklist Status</th>
                  <th className="py-2.5 px-4 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {dynamicChecklist.length === 0 ? (
                  <tr>
                    <td colSpan={5} className="py-8 text-center text-slate-500">
                      <FileCheck2 className="w-6 h-6 mx-auto mb-2 text-slate-400" />
                      <p className="font-semibold text-slate-800">Checklist not yet generated</p>
                      <p className="text-[11px] text-slate-400 mt-0.5">
                        Open Client Tax Discovery to answer the 5 income head questionnaire and compile the checklist.
                      </p>
                      <button
                        onClick={() => setIsTaxDiscoveryOpen(true)}
                        className="mt-3 px-3 py-1.5 rounded-lg bg-blue-600 text-white text-xs font-semibold"
                      >
                        Open Tax Discovery
                      </button>
                    </td>
                  </tr>
                ) : (
                  dynamicChecklist.map((item) => (
                    <tr key={item.id} className="hover:bg-slate-50 transition-colors">
                      <td className="py-3 px-4">
                        <div className="flex items-center gap-2">
                          <span className={`w-2 h-2 rounded-full ${item.status === 'RECEIVED' ? 'bg-emerald-500' : item.status === 'WAIVED' ? 'bg-slate-400' : 'bg-amber-500'}`} />
                          <div>
                            <p className="font-bold text-slate-900">{item.title}</p>
                            {item.mandatory && (
                              <span className="text-[10px] text-rose-600 font-semibold">Mandatory for ITR Filing</span>
                            )}
                          </div>
                        </div>
                      </td>

                      <td className="py-3 px-3">
                        <span className="font-semibold text-slate-700 bg-slate-100 px-2 py-0.5 rounded border border-slate-200">
                          {item.head || item.category || 'Statutory'}
                        </span>
                      </td>

                      <td className="py-3 px-3 text-slate-600 max-w-sm">
                        <p className="leading-snug text-[11px]">{item.whyNeeded || 'Statutory tax return verification'}</p>
                        {item.waiveReason && (
                          <p className="text-[10px] text-slate-500 italic mt-0.5">Waive Reason: {item.waiveReason}</p>
                        )}
                      </td>

                      <td className="py-3 px-3">
                        <span
                          className={`text-[10px] font-bold px-2.5 py-0.5 rounded-full border ${
                            item.status === 'RECEIVED'
                              ? 'bg-emerald-100 text-emerald-800 border-emerald-300'
                              : item.status === 'REQUESTED'
                              ? 'bg-blue-100 text-blue-800 border-blue-300'
                              : item.status === 'UNDER_REVIEW'
                              ? 'bg-purple-100 text-purple-800 border-purple-300'
                              : item.status === 'WAIVED'
                              ? 'bg-slate-100 text-slate-700 border-slate-300'
                              : 'bg-amber-100 text-amber-900 border-amber-300'
                          }`}
                        >
                          {item.status || 'REQUIRED'}
                        </span>
                      </td>

                      <td className="py-3 px-4 text-right">
                        <div className="inline-flex items-center gap-1.5">
                          {item.status !== 'RECEIVED' && (
                            <button
                              onClick={() => handleTriggerFileInput(item.uploadCategory || 'OTHER_PROOF', [item.id])}
                              className="px-2.5 py-1 rounded bg-blue-50 hover:bg-blue-100 text-blue-800 font-semibold text-[11px] transition-colors cursor-pointer"
                            >
                              Upload
                            </button>
                          )}
                          {item.status !== 'WAIVED' && (
                            <button
                              onClick={() => setWaiveModalItem({ docId: item.id, title: item.title })}
                              className="px-2 py-1 rounded hover:bg-slate-100 text-slate-600 font-medium text-[11px] transition-colors cursor-pointer"
                            >
                              Waive
                            </button>
                          )}
                        </div>
                      </td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* TAB 3: EXTRACTED DATA REVIEW & EVIDENCE CITATIONS */}
      {activeTab === 'EXTRACTED_REVIEW' && (
        <ExtractedDataReviewPanel
          documents={activeClientDocs}
          authSession={authSession}
          isExtracting={isSimulatingExtraction}
          extractionError={extractionError}
          onExtractAll={handleStartExtraction}
          onExtractSingle={handleExtractSingleDoc}
          onOpenCorrection={handleOpenCorrectionModal}
          onVerifyField={handleVerifyFieldAction}
          onInspectCitation={(doc, citation, correction) =>
            setSelectedCitationForInspection({ doc, citation, correction })
          }
          onDownloadExtractedJson={handleDownloadDocExtractedJson}
          onDownloadExtractedExcel={handleDownloadDocExtractedExcel}
          onDownloadOriginal={handleDownloadOriginalDoc}
          onPreviewDoc={(doc) => setSelectedDocForPreview(doc)}
          onOpenAuthModal={() => setShowAuthModal(true)}
          onGoToVault={() => setActiveTab('VAULT')}
          onProceedToRecon={() => setActiveTab('VALIDATION')}
        />
      )}

      {/* TAB 4: FINANCIAL & DOCUMENT VALIDATION STAGE */}
      {activeTab === 'VALIDATION' && (
        <div data-testid="stage-validation-panel" className="bg-white rounded-xl border border-slate-200 shadow-xs p-5 space-y-4">
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 border-b border-slate-100 pb-3">
            <div>
              <h3 className="text-sm font-bold text-[#142B4A]">
                Automated Financial &amp; Extraction Validation Checks
              </h3>
              <p className="text-xs text-slate-500">
                Verifies structural extraction completeness, duplicate ledgers, and missing mandatory evidence prior to 3-way reconciliation.
              </p>
            </div>
            <button
              type="button"
              onClick={() => navigate('/tax-reconciliation?tab=RECONCILIATION&stage=5')}
              className="px-3.5 py-2 rounded-lg bg-[#2563EB] hover:bg-blue-700 text-white text-xs font-semibold flex items-center gap-1.5 cursor-pointer"
            >
              Continue to Reconciliation <ArrowRight className="w-3.5 h-3.5" />
            </button>
          </div>

          {/* Unreadable / Review-Needed Document Graceful Fallback Notice */}
          {activeClientDocs.some((d) => ['FAILED', 'OCR_REVIEW', 'UNSUPPORTED_FORMAT'].includes(String(d.processingStatus || '').toUpperCase())) && (
            <div className="bg-rose-50 border border-rose-200 rounded-xl p-4 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
              <div className="text-xs text-rose-900">
                <p className="font-bold">Partial or Unreadable Extraction Detected</p>
                <p className="text-[11px] mt-0.5">
                  One or more files could not be automatically parsed cleanly. Inspect extracted data to correct fields manually or upload a cleaner digital statement.
                </p>
              </div>
              <button
                type="button"
                onClick={() => setActiveTab('EXTRACTED_REVIEW')}
                className="px-3 py-1.5 rounded-lg bg-white border border-rose-300 text-rose-800 text-xs font-semibold shrink-0 cursor-pointer"
              >
                Manual Review &amp; Correction
              </button>
            </div>
          )}

          {(() => {
            const valFindings =
              backendTaxComparison?.financialValidation?.findings ||
              backendReconciliation?.validationSummary?.findings ||
              []
            if (Array.isArray(valFindings) && valFindings.length > 0) {
              return (
                <div className="space-y-2.5">
                  {valFindings.map((vf, i) => {
                    const st = String(vf.status || vf.classification || 'REVIEW').toUpperCase()
                    const isOk = st === 'PASSED'
                    const isBlock = st === 'BLOCKING_ISSUE' || st === 'MISMATCH' || st === 'MISSING_INFORMATION'
                    return (
                      <div
                        key={vf.finding_code || vf.id || i}
                        className={`rounded-xl border p-3.5 flex flex-col sm:flex-row sm:items-center justify-between gap-3 ${
                          isOk
                            ? 'bg-emerald-50/50 border-emerald-200'
                            : isBlock
                            ? 'bg-rose-50/60 border-rose-200'
                            : 'bg-amber-50/60 border-amber-200'
                        }`}
                      >
                        <div className="text-xs">
                          <div className="flex items-center gap-2">
                            <span
                              className={`px-2 py-0.5 rounded font-mono text-[10px] font-bold ${
                                isOk
                                  ? 'bg-emerald-100 text-emerald-800'
                                  : isBlock
                                  ? 'bg-rose-100 text-rose-800'
                                  : 'bg-amber-200 text-amber-900'
                              }`}
                            >
                              {vf.finding_code || vf.id || `VAL-${i + 1}`} • {st}
                            </span>
                            <strong className="text-slate-900">{vf.title || vf.summary}</strong>
                          </div>
                          <p className="text-slate-600 text-[11.5px] mt-1">{vf.explanation || vf.detail}</p>
                        </div>
                        {vf.recommended_action && (
                          <span className="text-[11px] font-semibold text-[#142B4A] bg-white px-2.5 py-1 rounded border border-slate-200 shrink-0">
                            {vf.recommended_action}
                          </span>
                        )}
                      </div>
                    )
                  })}
                </div>
              )
            }
            return (
              <div className="p-4 rounded-xl bg-[#F5F7FB] border border-slate-200 text-xs text-slate-700 flex flex-wrap items-center justify-between gap-3">
                <p className="font-semibold text-[#142B4A]">
                  {activeClientDocs.length === 0
                    ? 'Awaiting documents in Vault before structural validation runs.'
                    : `${extractionSummaryStats.totalExtractedFields} field(s) extracted across ${activeClientDocs.length} document(s); ${extractionSummaryStats.duplicateLedgerCount} duplicate(s) flagged; ${extractionSummaryStats.missingChecklistCount} checklist item(s) pending.`}
                </p>
                {activeClientDocs.length > 0 && authSession?.access_token && (
                  <button
                    type="button"
                    onClick={async () => {
                      const ayClean = String(effectiveAy || '2026-27').replace(/^AY\s*/i, '')
                      await runClientReconciliation?.(activeClient.id, resolveEffectiveCaseId(), ayClean).catch(() => null)
                    }}
                    className="px-3 py-1.5 rounded-lg bg-[#10243E] text-white text-xs font-semibold cursor-pointer"
                  >
                    Run Financial Validation Now
                  </button>
                )}
              </div>
            )
          })()}
        </div>
      )}

      {/* TAB 4: AUDIT & INGESTION TRAIL */}
      {activeTab === 'HISTORY' && (
        <div className="bg-white rounded-xl border border-slate-200 shadow-xs p-5">
          <div className="flex items-center justify-between mb-4">
            <div>
              <h3 className="text-sm font-bold text-slate-900 mb-0.5">
                Document Vault Audit & Ingestion Trail — {activeClient.name}
              </h3>
              <p className="text-xs text-slate-500">
                Immutable DPDP compliance audit log for {activeClient.pan} • Case: {activeTaxCase?.caseId || 'Active Case'}
              </p>
            </div>
            <span className="text-xs font-semibold px-2.5 py-0.5 rounded bg-slate-100 text-slate-700">
              {activeClientDocs.length} Document(s) in Vault
            </span>
          </div>

          <div className="space-y-3 text-xs">
            {activeClientDocs.length === 0 ? (
              <div className="p-6 text-center text-slate-500 bg-slate-50 rounded-lg border border-slate-200">
                <Clock className="w-6 h-6 text-slate-400 mx-auto mb-1.5" />
                <p className="font-semibold text-slate-700">No Ingestion Events Logged</p>
                <p className="text-[11px] text-slate-500 mt-0.5">
                  Upload documents in Document Vault to initiate in-memory OCR parsing for {activeClient.name}.
                </p>
              </div>
            ) : (
              activeClientDocs.map((doc) => (
                <div
                  key={doc.id}
                  className="p-3.5 bg-slate-50 rounded-lg border border-slate-200 flex flex-col sm:flex-row sm:items-start justify-between gap-2"
                >
                  <div>
                    <div className="flex items-center gap-2">
                      <span className="font-bold text-slate-800">
                        Ingested: {doc.name}
                      </span>
                      <span className="text-[10px] px-1.5 py-0.2 rounded bg-slate-200 text-slate-700 font-semibold">
                        {DOCUMENT_CATEGORIES[doc.category]?.label || doc.category}
                      </span>
                    </div>
                    <p className="text-slate-600 mt-1">
                      Case ownership verified for PAN {activeClient.pan}. File saved to private storage with SHA-256 integrity hash.
                    </p>
                    <div className="text-[10px] font-mono text-slate-400 mt-1 flex flex-wrap gap-2">
                      <span>Size: {doc.fileSize}</span>
                      <span>• Pages: {doc.pageCount || 1}</span>
                      <span>• CA Review: {doc.caReviewStatus || 'PENDING_REVIEW'}</span>
                      {doc.fileHashSha256 && <span>• Checksum: {doc.fileHashSha256.substring(0, 16)}...</span>}
                    </div>
                  </div>
                  <span className="text-[11px] font-semibold px-2 py-0.5 rounded border shrink-0 text-emerald-700 bg-emerald-50 border-emerald-200">
                    VERIFIED INGESTION ✓
                  </span>
                </div>
              ))
            )}
          </div>
        </div>
      )}

      {/* TAB: SHOPKEEPER GST BILLS, CLASSIFICATION & RETRIEVAL LEDGER */}
      {activeTab === 'GST_LEDGER' && (() => {
        const summary = gstBillsData?.summary || {
          total_documents_classified: 0,
          outward_sales_taxable: 0,
          inward_purchases_taxable: 0,
          expense_bills_taxable: 0,
          eligible_itc_total: 0,
          digital_upi_share_pct: 0,
          sec_40a3_cash_alerts: 0,
        }
        const bills = gstBillsData?.bills || []
        return (
          <div className="space-y-4" data-testid="gst-bills-ledger-panel">
            {/* KPI Summary */}
            <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-2.5">
              <div className="p-3 rounded-xl bg-white border border-slate-200">
                <span className="text-[10px] font-bold uppercase text-slate-500 block">Classified Docs</span>
                <span className="text-lg font-bold font-mono text-slate-900">{summary.total_documents_classified}</span>
              </div>
              <div className="p-3 rounded-xl bg-white border border-slate-200">
                <span className="text-[10px] font-bold uppercase text-slate-500 block">Outward Sales</span>
                <span className="text-base sm:text-lg font-bold font-mono text-slate-900">{formatINR(summary.outward_sales_taxable)}</span>
              </div>
              <div className="p-3 rounded-xl bg-white border border-slate-200">
                <span className="text-[10px] font-bold uppercase text-slate-500 block">Inward Purchases</span>
                <span className="text-base sm:text-lg font-bold font-mono text-slate-900">{formatINR(summary.inward_purchases_taxable)}</span>
              </div>
              <div className="p-3 rounded-xl bg-emerald-50/70 border border-emerald-200">
                <span className="text-[10px] font-bold uppercase text-emerald-800 block">Eligible ITC</span>
                <span className="text-base sm:text-lg font-bold font-mono text-emerald-700">{formatINR(summary.eligible_itc_total)}</span>
              </div>
              <div className="p-3 rounded-xl bg-blue-50/70 border border-blue-200">
                <span className="text-[10px] font-bold uppercase text-blue-800 block">Digital / UPI %</span>
                <span className="text-base sm:text-lg font-bold font-mono text-blue-700">{summary.digital_upi_share_pct}%</span>
              </div>
              <div className={`p-3 rounded-xl border ${summary.sec_40a3_cash_alerts > 0 ? 'bg-rose-50 border-rose-200' : 'bg-white border-slate-200'}`}>
                <span className="text-[10px] font-bold uppercase text-slate-500 block">40A(3) Cash Alerts</span>
                <span className={`text-lg font-bold font-mono ${summary.sec_40a3_cash_alerts > 0 ? 'text-rose-700' : 'text-slate-900'}`}>
                  {summary.sec_40a3_cash_alerts}
                </span>
              </div>
            </div>

            {/* Search & Classification Filter Bar */}
            <div className="bg-white rounded-xl border border-slate-200 p-3.5 flex flex-col md:flex-row md:items-center justify-between gap-3">
              <div className="relative flex-1 min-w-0">
                <Search className="w-4 h-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2 pointer-events-none" />
                <input
                  type="text"
                  value={gstSearchQuery}
                  onChange={(e) => setGstSearchQuery(e.target.value)}
                  placeholder="Search by GSTIN, invoice #, supplier name, HSN, or expense category..."
                  className="w-full pl-9 pr-3 py-2 rounded-lg border border-slate-200 bg-slate-50 text-xs focus:bg-white focus:outline-hidden focus:ring-2 focus:ring-blue-500/20"
                />
              </div>
              <div className="flex flex-wrap items-center gap-2">
                <select
                  aria-label="Filter by Bill Classification"
                  value={gstClassFilter}
                  onChange={(e) => setGstClassFilter(e.target.value)}
                  className="px-2.5 py-2 rounded-lg border border-slate-200 bg-slate-50 text-xs font-semibold cursor-pointer"
                >
                  <option value="ALL">All Classifications</option>
                  <option value="GST_PURCHASE_BILL">Purchase Bills (ITC)</option>
                  <option value="GST_SALES_INVOICE">Outward Sales Invoices</option>
                  <option value="GST_EXPENSE_BILL">Expense Bills</option>
                  <option value="GSTR_3B_SUMMARY">GSTR-3B Summary</option>
                </select>
                <select
                  aria-label="Filter by Payment Mode"
                  value={gstPayFilter}
                  onChange={(e) => setGstPayFilter(e.target.value)}
                  className="px-2.5 py-2 rounded-lg border border-slate-200 bg-slate-50 text-xs font-semibold cursor-pointer"
                >
                  <option value="ALL">All Payment Modes</option>
                  <option value="DIGITAL">Digital / UPI / NEFT (6%)</option>
                  <option value="CASH">Cash (8% / 40A(3))</option>
                </select>
              </div>
            </div>

            {gstBillsLoading ? (
              <div className="bg-white rounded-xl border border-slate-200 p-8 text-center text-xs text-slate-500">
                Retrieving &amp; classifying GST bills from local vault...
              </div>
            ) : bills.length === 0 ? (
              <div className="bg-white rounded-xl border border-slate-200 p-8 text-center text-xs text-slate-500 space-y-2">
                <Receipt className="w-6 h-6 text-slate-400 mx-auto" />
                <p className="font-semibold text-slate-800">No Classified GST Bills Match Filter</p>
                <p>Upload GST purchase bills, B2B sales invoices, expense bills, or GSTR-3B PDFs in Upload Vault to classify and retrieve them here.</p>
              </div>
            ) : (
              <>
                {/* Mobile Native Card View */}
                <div className="grid grid-cols-1 gap-3 md:hidden">
                  {bills.map((b) => (
                    <div key={b.doc_id} className="bg-white rounded-xl border border-slate-200 p-3.5 space-y-2 text-xs">
                      <div className="flex items-start justify-between gap-2">
                        <div className="min-w-0">
                          <span className="text-[10px] font-bold uppercase px-1.5 py-0.5 rounded bg-indigo-50 text-indigo-800 border border-indigo-200">
                            {b.bill_classification.replace(/_/g, ' ')}
                          </span>
                          <p className="font-bold text-slate-900 mt-1 truncate">{b.supplier_name !== '—' ? b.supplier_name : b.filename}</p>
                          <p className="text-[11px] font-mono text-slate-500">{b.supplier_gstin} • Inv: {b.invoice_number}</p>
                        </div>
                        <span className="font-mono font-bold text-slate-900 shrink-0">{formatINR(b.grand_total)}</span>
                      </div>
                      <div className="flex flex-wrap items-center justify-between gap-2 pt-2 border-t border-slate-100 text-[11px]">
                        <span className="text-slate-600">{b.expense_category} • {b.payment_mode}</span>
                        <span className={b.sec_40a3_cash_violation ? 'font-bold text-rose-700' : 'font-semibold text-emerald-700'}>
                          {b.sec_40a3_cash_violation ? 'Cash > ₹10k Alert!' : `ITC: ${formatINR(b.itc_eligible_amount)}`}
                        </span>
                      </div>
                    </div>
                  ))}
                </div>

                {/* Desktop Table View */}
                <div className="hidden md:block bg-white rounded-xl border border-slate-200 shadow-xs overflow-x-auto">
                  <table className="w-full text-left border-collapse text-xs">
                    <thead>
                      <tr className="bg-slate-50 border-b border-slate-200 text-[11px] font-bold uppercase text-slate-600">
                        <th className="py-2.5 px-3">Classification &amp; File</th>
                        <th className="py-2.5 px-3">Supplier / Counterparty &amp; GSTIN</th>
                        <th className="py-2.5 px-3">Invoice / HSN</th>
                        <th className="py-2.5 px-3">Category &amp; Mode</th>
                        <th className="py-2.5 px-3 text-right">Taxable</th>
                        <th className="py-2.5 px-3 text-right">Total GST</th>
                        <th className="py-2.5 px-3 text-right">Grand Total</th>
                        <th className="py-2.5 px-3 text-right">ITC / Audit</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100">
                      {bills.map((b) => (
                        <tr key={b.doc_id} className="hover:bg-slate-50/70">
                          <td className="py-2.5 px-3">
                            <span className="text-[10px] font-bold uppercase px-1.5 py-0.5 rounded bg-indigo-50 text-indigo-800 border border-indigo-200 block w-fit">
                              {b.bill_classification.replace(/_/g, ' ')}
                            </span>
                            <span className="text-[11px] text-slate-500 mt-0.5 block truncate max-w-[160px]">{b.filename}</span>
                          </td>
                          <td className="py-2.5 px-3">
                            <span className="font-semibold text-slate-900 block">{b.supplier_name}</span>
                            <span className="text-[11px] font-mono text-slate-500">{b.supplier_gstin}</span>
                          </td>
                          <td className="py-2.5 px-3">
                            <span className="font-mono text-slate-800 block">{b.invoice_number}</span>
                            <span className="text-[10px] text-slate-500">{b.invoice_date} {b.hsn_sac_codes?.length ? `• HSN ${b.hsn_sac_codes.join(',')}` : ''}</span>
                          </td>
                          <td className="py-2.5 px-3">
                            <span className="text-slate-800 block">{b.expense_category}</span>
                            <span className="text-[10px] font-semibold text-slate-500">{b.payment_mode}</span>
                          </td>
                          <td className="py-2.5 px-3 text-right font-mono text-slate-800">{formatINR(b.taxable_value)}</td>
                          <td className="py-2.5 px-3 text-right font-mono text-slate-600">{formatINR(b.total_gst)}</td>
                          <td className="py-2.5 px-3 text-right font-mono font-bold text-slate-900">{formatINR(b.grand_total)}</td>
                          <td className="py-2.5 px-3 text-right">
                            {b.sec_40a3_cash_violation ? (
                              <span className="text-[10px] font-bold px-2 py-0.5 rounded bg-rose-100 text-rose-800 border border-rose-200">
                                40A(3) Cash Risk
                              </span>
                            ) : (
                              <span className="text-[11px] font-mono font-semibold text-emerald-700">
                                {formatINR(b.itc_eligible_amount)}
                              </span>
                            )}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </>
            )}
          </div>
        )
      })()}

      {/* MODAL: REQUEST MISSING DOCUMENTS DRAFT NOTICE */}
      {isOutreachModalOpen && (
        <Modal
          isOpen={isOutreachModalOpen}
          onClose={() => setIsOutreachModalOpen(false)}
          title={`Draft Client Outreach: Request Missing Documents`}
          subtitle={`Recipient: ${activeClient.name} (${activeClient.pan}) • ${effectiveAy}`}
          maxWidth="max-w-2xl"
        >
          <div className="space-y-4 text-xs">
            {/* Disclaimer Alert */}
            <div className="p-3 bg-amber-50 border border-amber-300 rounded-lg flex items-start gap-2 text-amber-900">
              <AlertTriangle className="w-4 h-4 text-amber-600 shrink-0 mt-0.5" />
              <div>
                <span className="font-bold">Demonstration Draft Notice:</span>
                <p className="text-[11px] text-amber-800 mt-0.5">
                  This generates a compliant draft communication and records a regulatory audit trail event. No actual external SMS or email dispatch is performed.
                </p>
              </div>
            </div>

            {/* Checklist items to request */}
            <div>
              <label className="font-bold text-slate-800 block mb-1.5">Pending Documents to Request:</label>
              <div className="space-y-1.5 max-h-40 overflow-y-auto p-2.5 rounded-lg border border-slate-200 bg-slate-50">
                {dynamicChecklist.filter((i) => i.status !== 'RECEIVED' && i.status !== 'WAIVED').map((item) => (
                  <label key={item.id} className="flex items-center gap-2 cursor-pointer text-slate-700">
                    <input
                      type="checkbox"
                      checked={selectedMissingItemIds.includes(item.id)}
                      onChange={(e) => {
                        const newIds = e.target.checked
                          ? [...selectedMissingItemIds, item.id]
                          : selectedMissingItemIds.filter((id) => id !== item.id)
                        setSelectedMissingItemIds(newIds)
                        generateOutreachPreview(newIds, outreachCustomNotes)
                      }}
                      className="rounded border-slate-300 text-blue-600"
                    />
                    <span className="font-semibold">{item.title}</span>
                    <span className="text-[10px] text-slate-400">({item.head || item.category})</span>
                  </label>
                ))}
              </div>
            </div>

            {/* Custom CA Note */}
            <div>
              <label className="font-bold text-slate-800 block mb-1">Custom Note from Chartered Accountant (Optional):</label>
              <input
                type="text"
                value={outreachCustomNotes}
                onChange={(e) => {
                  setOutreachCustomNotes(e.target.value)
                  generateOutreachPreview(selectedMissingItemIds, e.target.value)
                }}
                placeholder="e.g., Please provide the SBI housing loan certificate before Friday."
                className="w-full px-3 py-2 rounded-lg border border-slate-300 text-xs focus:ring-1 focus:ring-blue-500"
              />
            </div>

            {/* Channel Tabs */}
            <div className="flex items-center gap-2 border-b border-slate-200 pt-1">
              <button
                onClick={() => setOutreachChannelTab('EMAIL')}
                className={`pb-2 px-3 text-xs font-semibold border-b-2 flex items-center gap-1.5 cursor-pointer ${
                  outreachChannelTab === 'EMAIL' ? 'border-blue-600 text-blue-700' : 'border-transparent text-slate-500'
                }`}
              >
                <Mail className="w-3.5 h-3.5" />
                <span>Draft Email Preview</span>
              </button>
              <button
                onClick={() => setOutreachChannelTab('WHATSAPP')}
                className={`pb-2 px-3 text-xs font-semibold border-b-2 flex items-center gap-1.5 cursor-pointer ${
                  outreachChannelTab === 'WHATSAPP' ? 'border-blue-600 text-blue-700' : 'border-transparent text-slate-500'
                }`}
              >
                <MessageSquare className="w-3.5 h-3.5" />
                <span>Draft WhatsApp Preview</span>
              </button>
            </div>

            {/* Preview Box */}
            {isGeneratingNotice ? (
              <div className="p-6 text-center text-slate-400">
                <RefreshCw className="w-5 h-5 animate-spin mx-auto mb-2 text-blue-600" />
                <span>Formatting draft notice...</span>
              </div>
            ) : outreachDraftNotice ? (
              <div className="p-4 rounded-xl border border-slate-300 bg-slate-50 font-mono text-xs whitespace-pre-wrap leading-relaxed max-h-56 overflow-y-auto">
                {outreachChannelTab === 'EMAIL' ? (
                  <>
                    <div className="text-slate-500 border-b pb-2 mb-2 font-sans">
                      <p><strong>To:</strong> {outreachDraftNotice.recipient_email}</p>
                      <p><strong>Subject:</strong> {outreachDraftNotice.subject}</p>
                    </div>
                    {outreachDraftNotice.email_body}
                  </>
                ) : (
                  <>
                    <div className="text-slate-500 border-b pb-2 mb-2 font-sans">
                      <p><strong>To WhatsApp:</strong> {outreachDraftNotice.recipient_mobile}</p>
                    </div>
                    {outreachDraftNotice.whatsapp_body}
                  </>
                )}
              </div>
            ) : null}

            <div className="flex justify-end gap-2 pt-2">
              <button
                onClick={() => setIsOutreachModalOpen(false)}
                className="px-4 py-2 rounded-lg bg-slate-100 hover:bg-slate-200 text-slate-700 font-medium cursor-pointer"
              >
                Cancel
              </button>
              <button
                onClick={handleConfirmOutreach}
                className="px-4 py-2 rounded-lg bg-blue-600 hover:bg-blue-500 text-white font-semibold flex items-center gap-1.5 cursor-pointer"
              >
                <Check className="w-3.5 h-3.5" />
                <span>Confirm & Log Draft Request</span>
              </button>
            </div>
          </div>
        </Modal>
      )}

      {/* MODAL: WAIVE REASON INPUT */}
      {waiveModalItem && (
        <Modal
          isOpen={!!waiveModalItem}
          onClose={() => setWaiveModalItem(null)}
          title={`Waive Requirement: ${waiveModalItem.title}`}
          subtitle={`Mandatory CA Reason Required for Compliance Audit Trail`}
          maxWidth="max-w-md"
        >
          <div className="space-y-4 text-xs">
            <p className="text-slate-600 leading-relaxed">
              In accordance with ICAI Documentation Standards, waiving a statutory tax document requirement requires a documented professional justification.
            </p>

            <div>
              <label className="font-bold text-slate-800 block mb-1">Waive Justification / Reason:</label>
              <textarea
                rows={3}
                value={waiveReasonText}
                onChange={(e) => setWaiveReasonText(e.target.value)}
                placeholder="e.g., Client confirms no interest received exceeding statutory threshold; verified against 26AS Part IV."
                className="w-full px-3 py-2 rounded-lg border border-slate-300 text-xs focus:ring-1 focus:ring-blue-500"
              />
            </div>

            <div className="flex justify-end gap-2 pt-2">
              <button
                onClick={() => setWaiveModalItem(null)}
                className="px-3.5 py-1.5 rounded-lg bg-slate-100 hover:bg-slate-200 text-slate-700 font-medium cursor-pointer"
              >
                Cancel
              </button>
              <button
                disabled={!waiveReasonText.trim()}
                onClick={handleConfirmWaive}
                className="px-3.5 py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 text-white font-semibold disabled:opacity-50 cursor-pointer"
              >
                Confirm Waive
              </button>
            </div>
          </div>
        </Modal>
      )}

      {/* MODAL: DOCUMENT PREVIEW (REAL BACKEND PAGE & SPREADSHEET VIEWER) */}
      {selectedDocForPreview && (
        <Modal
          isOpen={!!selectedDocForPreview}
          onClose={() => setSelectedDocForPreview(null)}
          title={`Document Preview: ${selectedDocForPreview.originalFilename || selectedDocForPreview.name}`}
          subtitle={`${DOCUMENT_CATEGORIES[selectedDocForPreview.category]?.label || selectedDocForPreview.category} • ${selectedDocForPreview.fileSize || '—'} • ${effectiveAy}`}
          maxWidth="max-w-4xl"
        >
          <div className="space-y-4 text-xs" data-testid="doc-preview-original-sheet">
            {selectedDocForPreview.isBackendSynced ? (
              <div className="max-h-[540px] overflow-hidden rounded-xl border border-slate-200">
                <WorkbenchSourceViewer documents={[selectedDocForPreview]} selectedField={null} />
              </div>
            ) : (
              <div className="p-5 bg-slate-50 rounded-xl border border-slate-200 text-center text-slate-600">
                Sign in and upload this document to the local vault to inspect its rendered PDF pages and source tables.
              </div>
            )}

            <div className="flex flex-wrap items-center justify-between gap-2 pt-2 border-t border-slate-100">
              <div className="flex flex-wrap items-center gap-2">
                {selectedDocForPreview.isBackendSynced && (
                  <>
                    <button
                      type="button"
                      onClick={() => handleDownloadOriginalDoc(selectedDocForPreview)}
                      className="px-3 py-1.5 rounded-lg bg-slate-900 hover:bg-slate-800 text-white font-semibold inline-flex items-center gap-1.5 cursor-pointer"
                    >
                      <Download className="w-3.5 h-3.5" />
                      <span>Download Original</span>
                    </button>
                    <button
                      type="button"
                      onClick={() => handleDownloadDocExtractedJson(selectedDocForPreview)}
                      className="px-3 py-1.5 rounded-lg border border-slate-300 bg-white hover:bg-slate-50 text-slate-800 font-semibold cursor-pointer"
                    >
                      Extracted JSON
                    </button>
                    <button
                      type="button"
                      onClick={() => handleDownloadDocExtractedExcel(selectedDocForPreview)}
                      className="px-3 py-1.5 rounded-lg border border-slate-300 bg-white hover:bg-slate-50 text-slate-800 font-semibold cursor-pointer"
                    >
                      Extracted Excel
                    </button>
                  </>
                )}
              </div>
              <button
                onClick={() => setSelectedDocForPreview(null)}
                className="px-4 py-2 rounded-lg bg-slate-100 hover:bg-slate-200 text-slate-700 font-medium cursor-pointer"
              >
                Close Preview
              </button>
            </div>
          </div>
        </Modal>
      )}

      {/* MODAL: SOURCE EVIDENCE & BOUNDING BOX CITATION */}
      {selectedCitationForInspection && (() => {
        const { doc, citation, correction } = selectedCitationForInspection
        const citFieldName = citation.field_name || citation.field || 'Extracted Field'
        const citPage = citation.page_number ?? citation.page ?? 1
        const citBBox = citation.bounding_box || citation.bbox || null
        const citRawText = citation.raw_text || citation.rawText || ''
        const citEvidenceScore =
          typeof citation.evidence_score === 'number'
            ? citation.evidence_score
            : typeof citation.evidenceScore === 'number'
            ? citation.evidenceScore
            : null
        const citStatus = citation.evidence_status || citation.evidenceStatus || 'UNVERIFIED'
        const citDocName = citation.document_name || citation.documentName || doc.name || doc.filename

        return (
          <Modal
            isOpen={!!selectedCitationForInspection}
            onClose={() => setSelectedCitationForInspection(null)}
            title={`Source Evidence Citation: ${citFieldName}`}
            subtitle={`${citDocName} • Page ${citPage}`}
            maxWidth="max-w-xl"
          >
            <div className="space-y-4 text-xs">
              <div className="p-3 bg-slate-50 rounded-lg border border-slate-200 flex items-center justify-between gap-3">
                <div>
                  <span className="text-[10px] font-bold uppercase text-slate-500 block">
                    Original Extracted Value
                  </span>
                  <h4 className="text-base font-mono font-bold text-slate-900">
                    {correction?.original_value !== undefined
                      ? String(correction.original_value)
                      : citRawText || 'See snippet below'}
                  </h4>
                  {correction?.is_corrected && (
                    <p className="text-[11px] text-blue-700 mt-1 font-semibold">
                      CA Override Active: <span className="font-mono">{String(correction.corrected_value)}</span> (By {correction.corrected_by}: {correction.correction_reason})
                    </p>
                  )}
                </div>
                <div className="text-right shrink-0">
                  <span className="text-[10px] text-slate-500 block">Evidence Status</span>
                  <span className="font-bold text-emerald-700 text-xs font-mono">{citStatus}</span>
                  <span className="block text-[10px] text-slate-500 font-mono">
                    {citEvidenceScore !== null
                      ? `Score: ${citEvidenceScore.toFixed(2)} (${doc.evidenceMethodology || 'COORDINATE_LOCALIZATION_RATIO'})`
                      : 'Score: N/A'}
                  </span>
                </div>
              </div>

              <div className="cb-preserve-light border border-slate-200 rounded-lg bg-slate-100 p-4 space-y-2">
                <div className="flex items-center justify-between text-[11px] font-mono text-slate-600">
                  <span>Source: {citDocName} (Page {citPage})</span>
                  <span className="bg-white px-2 py-0.5 rounded border border-slate-200">
                    {Array.isArray(citBBox)
                      ? `BBox [x0:${citBBox[0]}, y0:${citBBox[1]}, x1:${citBBox[2]}, y1:${citBBox[3]}]`
                      : 'Coordinates not localized'}
                  </span>
                </div>
                <div className="bg-white p-3.5 rounded border border-slate-200 text-slate-800 font-mono text-[11px] leading-relaxed whitespace-pre-wrap break-words">
                  {citRawText || 'No raw text snippet stored for this citation.'}
                </div>
              </div>

              <div className="flex justify-end pt-2">
                <button
                  onClick={() => setSelectedCitationForInspection(null)}
                  className="px-4 py-2 rounded-lg bg-slate-900 hover:bg-slate-800 text-white font-semibold cursor-pointer transition-all"
                >
                  Done
                </button>
              </div>
            </div>
          </Modal>
        )
      })()}

      {/* MODAL: CA FIELD CORRECTION */}
      <FieldCorrectionModal
        target={correctionTarget}
        onClose={() => setCorrectionTarget(null)}
        onSubmit={handleSubmitFieldCorrection}
        isSubmitting={isSubmittingCorrection}
        serverError={correctionModalError}
      />

      {/* MODAL: BACKEND SESSION AUTH */}
      <BackendAuthModal
        isOpen={showAuthModal}
        onClose={() => setShowAuthModal(false)}
      />

      {/* STEP 1: DYNAMIC STATUTORY CHECKLIST & TAX DISCOVERY */}
      {activeClient && (
        <ClientTaxDiscoveryWorkspace
          client={activeClient}
          isOpen={isTaxDiscoveryOpen}
          onClose={() => setIsTaxDiscoveryOpen(false)}
        />
      )}

      {/* MODAL: SECURE SHAREABLE CLIENT UPLOAD LINK */}
      <Modal
        isOpen={isUploadLinkModalOpen}
        onClose={() => setIsUploadLinkModalOpen(false)}
        title={`Client Upload Link — ${activeClient?.name || 'Taxpayer'}`}
        subtitle="Share this private link with the client. Files upload directly into their isolated local vault folder."
        maxWidth="max-w-lg"
      >
        <div className="space-y-4 text-xs">
          {uploadLinkLoading ? (
            <div className="py-6 text-center text-slate-500">Generating client-isolated upload link...</div>
          ) : uploadLinkError ? (
            <div role="alert" className="p-3 rounded-lg bg-rose-50 border border-rose-200 text-rose-800">
              {uploadLinkError}
            </div>
          ) : uploadLinkData ? (
            <>
              <div className="p-3.5 rounded-xl bg-emerald-50 border border-emerald-200 text-emerald-900 space-y-1">
                <p className="font-bold">Isolated Local Vault Link Ready</p>
                <p className="text-[11px]">
                  Any Form 16, 16A, 26AS, AIS/TIS, or Bank Statement uploaded via this link is saved exclusively in{' '}
                  <strong>{uploadLinkData.client_name}&apos;s</strong> local folder and appears here automatically.
                </p>
              </div>
              <div className="p-3 rounded-lg bg-slate-100 border border-slate-200 font-mono text-[11px] break-all text-slate-800 select-all">
                {`${typeof window !== 'undefined' ? window.location.origin : ''}${uploadLinkData.upload_path}`}
              </div>
              <div className="flex items-center justify-end gap-2">
                <button
                  type="button"
                  onClick={() => {
                    const fullUrl = `${typeof window !== 'undefined' ? window.location.origin : ''}${uploadLinkData.upload_path}`
                    navigator.clipboard.writeText(fullUrl)
                    setCopiedUploadLink(true)
                    setTimeout(() => setCopiedUploadLink(false), 2000)
                  }}
                  className="px-4 py-2 rounded-lg bg-blue-600 hover:bg-blue-700 text-white font-semibold inline-flex items-center gap-1.5 cursor-pointer"
                >
                  {copiedUploadLink ? <Check className="w-3.5 h-3.5" /> : <Copy className="w-3.5 h-3.5" />}
                  <span>{copiedUploadLink ? 'Copied Link!' : 'Copy Client Upload Link'}</span>
                </button>
              </div>
            </>
          ) : null}
        </div>
      </Modal>
    </div>
  )
}
