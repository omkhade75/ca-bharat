import React, { createContext, useContext, useState, useEffect, useRef } from 'react'
import { INITIAL_CLIENTS, SAMPLE_STATUTORY_CLIENTS } from '../data/mockClients'
import { INITIAL_DOCUMENTS, SAMPLE_STATUTORY_DOCUMENTS } from '../data/mockDocuments'
import { INITIAL_TAX_CASES, SAMPLE_STATUTORY_TAX_CASES } from '../data/mockTaxCases'
import {
  CA_BHARAT_DEMO_CLIENTS,
  CA_BHARAT_DEMO_MANIFEST_FILES,
  buildDemoTaxCases,
} from '../data/demoDataset'
import { INITIAL_CONSENTS, SAMPLE_STATUTORY_CONSENTS } from '../data/mockConsents'
import { INITIAL_TEAM, FIRM_DETAILS } from '../data/mockTeam'
import { INITIAL_AUDIT_LOGS } from '../data/mockAuditLogs'
import { INITIAL_NOTIFICATIONS } from '../data/mockNotifications'
import { loadFromStorage, saveToStorage, STORAGE_KEYS, clearDemoStorage } from '../utils/storage'
import {
  getClientWorkflowStage,
  WORKFLOW_STATUS_META,
  getClientDocumentBreakdown,
  WORKFLOW_STAGES,
} from '../utils/workflowHelper'
import {
  getCategoryDetails,
  getRecommendedItr,
  getExpectedPan4thChar,
  validatePanStructure,
  computeRecommendedItr,
  LEGAL_TAXPAYER_ENTITIES,
  INDIVIDUAL_OCCUPATION_PROFILES,
} from '../data/statutoryTaxpayerTypes'
import { DEFAULT_INTAKE_DISCOVERY, createBlankDiscovery, generateDynamicChecklist } from '../data/intakeSchema'
import { translate } from '../i18n/translations'
import apiClient, { ApiError } from '../services/apiClient'
import {
  mapBackendDocumentToUi,
  mapBackendReconciliationToUi,
  mapBackendTaxComparisonToUi,
  mapBackendITRSelectionToUi,
  mapBackendFilingPackageToUi,
  mergeBackendClientsAndCases,
  resolveBackendCaseId,
} from '../utils/documentMapper'

export const AppContext = createContext(null)

export function AppProvider({ children }) {
  const hasInitialToken = Boolean(apiClient.getSession()?.access_token)
  // State with LocalStorage persistence (strictly avoid injecting offline sample INITIAL_* when backend session is active)
  const [clients, setClients] = useState(() => (hasInitialToken ? [] : loadFromStorage(STORAGE_KEYS.CLIENTS, INITIAL_CLIENTS)))
  const [documents, setDocuments] = useState(() => (hasInitialToken ? [] : loadFromStorage(STORAGE_KEYS.DOCUMENTS, INITIAL_DOCUMENTS)))
  const [taxCases, setTaxCases] = useState(() => (hasInitialToken ? [] : loadFromStorage(STORAGE_KEYS.TAX_CASES, INITIAL_TAX_CASES)))
  const [consents, setConsents] = useState(() => (hasInitialToken ? [] : loadFromStorage(STORAGE_KEYS.CONSENTS, INITIAL_CONSENTS)))
  const [team, setTeam] = useState(INITIAL_TEAM)
  const activeFetchSeqRef = useRef(0)
  const hasCompletedInitialSyncRef = useRef(!hasInitialToken)
  const syncInFlightRef = useRef({ key: null, promise: null })
  const lastSyncedKeyRef = useRef(null)
  const lastAutoClientFetchRef = useRef(null)
  const [language, setLanguageState] = useState(() => {
    try {
      return window.localStorage.getItem('ca_bharat_language') || 'en'
    } catch {
      return 'en'
    }
  })
  const setLanguage = (code) => {
    const safeCode = code || 'en'
    setLanguageState(safeCode)
    try {
      window.localStorage.setItem('ca_bharat_language', safeCode)
    } catch {
      // Ignore storage failures in test/private windows
    }
  }
  const t = (key) => translate(language, key)
  const [auditLogs, setAuditLogs] = useState(() => {
    const raw = loadFromStorage(STORAGE_KEYS.AUDIT_LOGS, INITIAL_AUDIT_LOGS)
    const seen = new Set()
    return raw.map((log, index) => {
      let id = log.id
      if (seen.has(id) || !id) {
        id = `log-${index}-${Date.now()}`
      }
      seen.add(id)
      return { ...log, id }
    })
  })
  const [notifications, setNotifications] = useState(() => loadFromStorage(STORAGE_KEYS.NOTIFICATIONS, INITIAL_NOTIFICATIONS))

  const [activeAy, setActiveAy] = useState(() => loadFromStorage(STORAGE_KEYS.ACTIVE_AY, 'AY 2026-27'))
  const [activeClientId, setActiveClientId] = useState(() => loadFromStorage(STORAGE_KEYS.ACTIVE_CLIENT_ID, ''))
  const [globalSearch, setGlobalSearch] = useState('')
  const [isSimulatingExtraction, setIsSimulatingExtraction] = useState(false)
  const [authSession, setAuthSession] = useState(() => apiClient.getSession())
  const [authError, setAuthError] = useState(null)
  const [isSyncingBackend, setIsSyncingBackend] = useState(false)
  const [extractionError, setExtractionError] = useState(null)
  const [backendReconciliation, setBackendReconciliation] = useState(null)
  const [backendTaxComparison, setBackendTaxComparison] = useState(null)
  const [isLoadingReconciliation, setIsLoadingReconciliation] = useState(false)
  const [reconciliationError, setReconciliationError] = useState(null)
  const [isComputingTax, setIsComputingTax] = useState(false)
  const [taxError, setTaxError] = useState(null)
  const [backendItrSelection, setBackendItrSelection] = useState(null)
  const [isLoadingItrSelection, setIsLoadingItrSelection] = useState(false)
  const [itrSelectionError, setItrSelectionError] = useState(null)
  const [backendFilingPackage, setBackendFilingPackage] = useState(null)
  const [isLoadingFilingPackage, setIsLoadingFilingPackage] = useState(false)
  const [filingPackageError, setFilingPackageError] = useState(null)
  const [clientArtifacts, setClientArtifacts] = useState([])
  const [backendInsightsSummary, setBackendInsightsSummary] = useState(null)
  const [firmProfile, setFirmProfile] = useState(null)
  const [firmUsers, setFirmUsers] = useState([])
  const [firmCases, setFirmCases] = useState([])
  const [operationsQueue, setOperationsQueue] = useState(null)
  const [isGuidedDemoOpen, setIsGuidedDemoOpen] = useState(false)
  const [showArchivedClients, setShowArchivedClients] = useState(false)
  const [investorDemoMode, setInvestorDemoMode] = useState(() => {
    try {
      return sessionStorage.getItem('ca_bharat_investor_demo_v1') === '1'
    } catch {
      return false
    }
  })
  const [demoManifest, setDemoManifest] = useState(() => {
    try {
      if (!apiClient.getSession()?.access_token && sessionStorage.getItem('ca_bharat_investor_demo_v1') === '1') {
        return { dataset_root: 'CA_Bharat_AI_Demo_Data', files: CA_BHARAT_DEMO_MANIFEST_FILES }
      }
    } catch {
      // ignore
    }
    return null
  })
  const [isBootstrappingDemo, setIsBootstrappingDemo] = useState(false)
  const [demoError, setDemoError] = useState(null)

  // Sync to storage on updates
  useEffect(() => { saveToStorage(STORAGE_KEYS.CLIENTS, clients) }, [clients])
  useEffect(() => { saveToStorage(STORAGE_KEYS.DOCUMENTS, documents) }, [documents])
  useEffect(() => { saveToStorage(STORAGE_KEYS.TAX_CASES, taxCases) }, [taxCases])
  useEffect(() => { saveToStorage(STORAGE_KEYS.CONSENTS, consents) }, [consents])
  useEffect(() => { saveToStorage(STORAGE_KEYS.TEAM, team) }, [team])
  useEffect(() => { saveToStorage(STORAGE_KEYS.AUDIT_LOGS, auditLogs) }, [auditLogs])
  useEffect(() => { saveToStorage(STORAGE_KEYS.NOTIFICATIONS, notifications) }, [notifications])
  useEffect(() => { saveToStorage(STORAGE_KEYS.ACTIVE_AY, activeAy) }, [activeAy])
  useEffect(() => { saveToStorage(STORAGE_KEYS.ACTIVE_CLIENT_ID, activeClientId) }, [activeClientId])

  // Computed active client & tax case
  const activeClient = clients.find((c) => c.id === activeClientId) || (clients.length > 0 ? clients[0] : null)
  const activeTaxCase = activeClient ? (taxCases.find((tc) => tc.clientId === activeClient.id) || null) : null
  const activeClientDocs = activeClient ? documents.filter((d) => d.clientId === activeClient.id) : []

  // Ensure activeClientId stays in sync if active client is auto-selected
  useEffect(() => {
    if (clients.length > 0 && (!activeClientId || !clients.some((c) => c.id === activeClientId))) {
      setActiveClientId(clients[0].id)
    } else if (clients.length === 0 && activeClientId && !isSyncingBackend && !apiClient.getAccessToken()) {
      setActiveClientId('')
    }
  }, [clients, activeClientId, isSyncingBackend])

  // Dynamic Case Workflow Stage for Active Client
  const activeWorkflowStage = activeClient
    ? getClientWorkflowStage(activeClient, activeTaxCase, activeClientDocs, isSimulatingExtraction)
    : WORKFLOW_STAGES.ONBOARDING
  const activeWorkflowMeta = WORKFLOW_STATUS_META[activeWorkflowStage] || WORKFLOW_STATUS_META[WORKFLOW_STAGES.ONBOARDING]
  const activeDocBreakdown = activeClient
    ? getClientDocumentBreakdown(activeClient, activeClientDocs)
    : { totalRequired: 0, uploadedCount: 0, isComplete: false, missingCategories: [] }

  // Helper to query stage for any client
  const getWorkflowStageForClient = (client) => {
    if (!client) return WORKFLOW_STAGES.ONBOARDING
    const clientDocs = documents.filter((d) => d.clientId === client.id)
    const matchingCase = taxCases.find((tc) => tc.clientId === client.id)
    return getClientWorkflowStage(client, matchingCase, clientDocs, false)
  }

  // Add audit log helper
  const addAuditLog = (action, details, clientName = activeClient?.name, pan = activeClient?.pan, category = 'General') => {
    const newLog = {
      id: `log-${Date.now()}-${Math.random().toString(36).substring(2, 7)}`,
      timestamp: new Date().toISOString(),
      actor: authSession?.actor_name
        ? `${authSession.actor_name} (${authSession.role})`
        : 'CA Rajesh Sharma (Demo Partner)',
      action,
      clientName: clientName || 'System',
      pan: pan || '—',
      details,
      ipAddress: authSession?.access_token ? 'Authenticated Session Token' : 'Local Prototype Session',
      category,
    }
    setAuditLogs((prev) => [newLog, ...prev])
  }

  const PAN_FORMAT_REGEX = /^[A-Z]{5}[0-9]{4}[A-Z]{1}$/

  const buildBackendClientPayload = (clientObj) => {
    const panClean = String(clientObj?.pan || '').trim().toUpperCase()
    const legalTypeVal = clientObj?.legalType || 'INDIVIDUAL'
    const occVal =
      legalTypeVal === 'INDIVIDUAL'
        ? clientObj?.occupationProfile || 'SALARIED'
        : null
    const rawItr = String(
      clientObj?.itrType || clientObj?.recommended_itr || 'ITR-1'
    ).trim()
    const normalizedItr =
      rawItr.length > 64 ? rawItr.slice(0, 64) : rawItr || 'ITR-1'
    const tanClean = String(clientObj?.tan || '')
      .trim()
      .toUpperCase()
      .replace(/[^A-Z0-9]/g, '')
      .slice(0, 10)
    return {
      id: clientObj.id,
      pan: panClean,
      name: String(clientObj?.name || 'Taxpayer').trim(),
      legal_type: legalTypeVal,
      occupation_profile: occVal,
      residential_status: clientObj?.residentialStatus || 'RESIDENT',
      category:
        clientObj?.category ||
        (legalTypeVal === 'INDIVIDUAL'
          ? `Individual - ${occVal}`
          : legalTypeVal),
      recommended_itr: normalizedItr,
      selected_itr_form: normalizedItr,
      itr_form_type: normalizedItr,
      assessment_year: String(
        clientObj?.assessmentYear || clientObj?.activeAY || activeAy || '2026-27'
      )
        .replace(/^AY\s*/i, '')
        .trim(),
      dob_or_doi: clientObj?.dobOrDoi || null,
      email: clientObj?.email ? String(clientObj.email).trim() : null,
      mobile: clientObj?.phone ? String(clientObj.phone).trim().slice(0, 20) : null,
      employer_or_trade_name: clientObj?.employer
        ? String(clientObj.employer).trim().slice(0, 128)
        : null,
      tan: tanClean || null,
      karta_name: clientObj?.kartaName || null,
      karta_pan: clientObj?.kartaPan
        ? String(clientObj.kartaPan).trim().toUpperCase().slice(0, 10)
        : null,
      huf_deed_date: clientObj?.hufDeedDate || null,
      entity_reg_no: clientObj?.entityRegNo || null,
      registered_office_address: clientObj?.registeredOffice || null,
      responsible_person_name: clientObj?.responsiblePersonName || null,
      responsible_person_pan: clientObj?.responsiblePersonPan
        ? String(clientObj.responsiblePersonPan).trim().toUpperCase().slice(0, 10)
        : null,
      responsible_person_designation:
        clientObj?.responsiblePersonDesignation || null,
      intake_discovery: clientObj?.intakeDiscovery || createBlankDiscovery(),
      advisory_tier: clientObj?.tier || 'Gold',
      workflow_status: 'CONSENT_PENDING',
      is_synthetic_demo: Boolean(clientObj?.isSyntheticDemo),
    }
  }

  const ensureClientSynced = async (targetClient, forceSync = false) => {
    const clientObj =
      typeof targetClient === 'string'
        ? clients.find((c) => c.id === targetClient)
        : targetClient
    if (!clientObj) {
      throw new ApiError(404, 'No active taxpayer client selected.')
    }
    if (!apiClient.getAccessToken()) {
      return { synced: false, clientId: clientObj.id, client: clientObj }
    }
    const existingCaseId =
      clientObj.activeCaseId ||
      taxCases.find((tc) => tc.clientId === clientObj.id)?.caseId ||
      resolveBackendCaseId(clientObj.id, clientObj.activeAY || activeAy)
    if (clientObj.isBackendSynced && !forceSync) {
      return {
        synced: true,
        clientId: clientObj.id,
        caseId: existingCaseId,
        client: clientObj,
      }
    }
    const panUpper = String(clientObj.pan || '').trim().toUpperCase()
    if (!PAN_FORMAT_REGEX.test(panUpper)) {
      throw new ApiError(
        400,
        `Cannot sync client "${clientObj.name}": PAN "${clientObj.pan || 'empty'}" is invalid. Indian PAN must be 10 characters (5 letters, 4 digits, 1 letter — e.g. ABCDE1234F). Please update the PAN in Firm & Clients.`
      )
    }

    const payload = buildBackendClientPayload({ ...clientObj, pan: panUpper })
    const saved = await apiClient.onboardTaxpayer(payload)
    const authoritativeId = saved?.id || clientObj.id
    const resolvedCaseId =
      saved?.active_case_id ||
      resolveBackendCaseId(
        authoritativeId,
        clientObj.activeAY || activeAy
      )

    setClients((prev) =>
      prev.map((c) =>
        c.id === clientObj.id || (c.pan || '').toUpperCase() === panUpper
          ? {
              ...c,
              id: authoritativeId,
              pan: panUpper,
              activeCaseId: resolvedCaseId,
              isBackendSynced: true,
            }
          : c
      )
    )
    setTaxCases((prev) =>
      prev.map((tc) =>
        tc.clientId === clientObj.id || (tc.pan || '').toUpperCase() === panUpper
          ? {
              ...tc,
              clientId: authoritativeId,
              pan: panUpper,
              caseId: saved?.active_case_id
                ? saved.active_case_id
                : tc.caseId?.startsWith('case-') && authoritativeId === clientObj.id
                ? tc.caseId
                : resolvedCaseId,
            }
          : tc
      )
    )
    setDocuments((prev) =>
      prev.map((d) =>
        d.clientId === clientObj.id
          ? { ...d, clientId: authoritativeId, caseId: resolvedCaseId }
          : d
      )
    )
    if (activeClientId === clientObj.id && authoritativeId !== clientObj.id) {
      setActiveClientId(authoritativeId)
    }

    return {
      synced: true,
      clientId: authoritativeId,
      caseId: resolvedCaseId,
      client: { ...clientObj, id: authoritativeId, pan: panUpper, isBackendSynced: true },
    }
  }

  // Build tailored blank initial Tax Discovery per taxpayer occupation/profile (no mock financial leakage)
  const buildProfileInitialDiscovery = (legalType, occupationProfile, cleanName) => {
    const base = createBlankDiscovery()
    if (legalType !== 'INDIVIDUAL') {
      base.salary = { ...base.salary, hasIncome: 'NO', employers: [] }
      if (legalType === 'COMPANY' || legalType === 'PARTNERSHIP_FIRM' || legalType === 'LLP') {
        base.businessProfession = {
          ...base.businessProfession,
          hasIncome: 'YES',
          businessName: cleanName || 'Business Entity',
          businessType: 'MERCANTILE',
          presumptiveElection: 'NONE',
        }
      }
      return base
    }
    if (occupationProfile === 'SALARIED' || occupationProfile === 'PENSIONER') {
      base.salary = { ...base.salary, hasIncome: 'YES', employers: [] }
      return base
    }
    if (occupationProfile === 'SHOPKEEPER_RETAIL' || occupationProfile === 'BUSINESS_OWNER') {
      base.salary = { ...base.salary, hasIncome: 'NO', employers: [] }
      base.businessProfession = {
        ...base.businessProfession,
        hasIncome: 'YES',
        businessName: cleanName || 'Retail Store / Proprietorship',
        businessType: 'TRADING',
        presumptiveElection: occupationProfile === 'SHOPKEEPER_RETAIL' ? '44AD' : 'NONE',
        caPresumptiveValidated: occupationProfile === 'SHOPKEEPER_RETAIL',
      }
      return base
    }
    if (occupationProfile === 'PROFESSIONAL' || occupationProfile === 'FREELANCER_PROFESSIONAL') {
      base.salary = { ...base.salary, hasIncome: 'NO', employers: [] }
      base.businessProfession = {
        ...base.businessProfession,
        hasIncome: 'YES',
        businessName: cleanName || 'Professional Practice',
        businessType: 'PROFESSION',
        presumptiveElection: '44ADA',
        caPresumptiveValidated: occupationProfile === 'PROFESSIONAL',
      }
      return base
    }
    if (occupationProfile === 'STUDENT') {
      base.salary = { ...base.salary, hasIncome: 'NO', employers: [] }
      base.businessProfession = {
        ...base.businessProfession,
        hasIncome: 'YES',
        businessName: cleanName || 'Part-Time Freelancing',
        businessType: 'PROFESSION',
        presumptiveElection: 'NONE',
        caPresumptiveValidated: false,
      }
      return base
    }
    if (occupationProfile === 'TRADER_INVESTOR') {
      base.capitalGains = {
        ...base.capitalGains,
        hasIncome: 'YES',
        tradedEquitiesOrMutualFunds: 'YES',
      }
      return base
    }
    return base
  }

  // Client Actions
  const addClient = async (clientData) => {
    const legalType = clientData.legalType || 'INDIVIDUAL'
    const occupationProfile = clientData.occupationProfile || 'SALARIED'
    const panUpper = String(clientData.pan || '').trim().toUpperCase()
    const cleanName = String(clientData.name || '').trim()
    const intakeDiscovery =
      clientData.intakeDiscovery || buildProfileInitialDiscovery(legalType, occupationProfile, cleanName)
    const recommendedItr = computeRecommendedItr(legalType, occupationProfile, intakeDiscovery)

    // Generate dynamic document checklist
    const initialChecklist = generateDynamicChecklist({ ...clientData, legalType, occupationProfile }, intakeDiscovery)
    const mandatoryCount = initialChecklist.filter((c) => c.mandatory).length

    const deterministicId = PAN_FORMAT_REGEX.test(panUpper)
      ? `client-${panUpper.toLowerCase()}`
      : `cli-${Date.now().toString(36)}`
    let newId = deterministicId
    let backendSynced = false

    const newClientBase = {
      ...clientData,
      id: newId,
      name: cleanName,
      pan: panUpper,
      status: clientData.dpdpConsentAccepted ? 'Documents Pending' : 'Consent Pending',
      tier: clientData.tier || 'Gold',
      activeAY: clientData.assessmentYear || activeAy,
      consentStatus: clientData.dpdpConsentAccepted ? 'Granted' : 'Pending',
      docsUploaded: 0,
      docsRequired: mandatoryCount || 4,
      refundExpected: 0,
      discrepancyCount: 0,
      legalType,
      occupationProfile: legalType === 'INDIVIDUAL' ? occupationProfile : null,
      residentialStatus: clientData.residentialStatus || 'RESIDENT',
      dobOrDoi: clientData.dobOrDoi || '',
      category: clientData.category || (legalType === 'INDIVIDUAL' ? `Individual - ${occupationProfile}` : legalType),
      itrType: recommendedItr,
      assignedTo: clientData.assignedPartner || 'CA Rajesh Sharma (Partner)',
      assignedPartner: clientData.assignedPartner || 'CA Rajesh Sharma (Partner)',
      requestedService: clientData.requestedService || 'REGULAR_ITR',
      isExistingClient: clientData.isExistingClient || false,
      avatar: 'https://images.unsplash.com/photo-1534528741775-53994a69daeb?w=150&auto=format&fit=crop&q=80',
      intakeDiscovery,
      dynamicChecklist: initialChecklist,
      isBackendSynced: false,
    }

    const wasDemoMode = investorDemoMode
    if (wasDemoMode) {
      setInvestorDemoMode(false)
      try {
        sessionStorage.setItem('ca_bharat_investor_demo_v1', '0')
      } catch {
        // ignore storage errors
      }
    }

    let backendActiveCaseId = null
    if (apiClient.getAccessToken() && PAN_FORMAT_REGEX.test(panUpper)) {
      const savedBackend = await apiClient.onboardTaxpayer(
        buildBackendClientPayload(newClientBase)
      )
      if (savedBackend?.id) {
        newId = savedBackend.id
        backendActiveCaseId = savedBackend.active_case_id || null
        backendSynced = true
      }
      refreshOperationsQueue(false)
    }

    const caseAy = clientData.assessmentYear || activeAy || 'AY 2026-27'
    const resolvedCaseIdForNewClient =
      backendActiveCaseId || resolveBackendCaseId(newId, caseAy)
    const newClient = {
      ...newClientBase,
      id: newId,
      activeAY: caseAy,
      activeCaseId: resolvedCaseIdForNewClient,
      isBackendSynced: backendSynced,
    }
    if (caseAy !== activeAy) {
      setActiveAy(caseAy)
    }

    const targetCaseId = resolvedCaseIdForNewClient

    const fyForAy = caseAy === 'AY 2026-27' ? 'FY 2025-26' : caseAy === 'AY 2025-26' ? 'FY 2024-25' : 'FY 2023-24'

    // Always start newly onboarded cases with empty extracted financial values
    const newCase = {
      caseId: targetCaseId,
      clientId: newId,
      clientName: newClient.name,
      pan: newClient.pan,
      assessmentYear: caseAy,
      financialYear: fyForAy,
      filingForm: recommendedItr,
      status: clientData.dpdpConsentAccepted ? 'Documents Pending' : 'Consent Pending',
      assignedCa: newClient.assignedPartner,
      reviewerNotes: `New taxpayer onboarding for ${newClient.category} (${legalType}). Initial recommended return: ${recommendedItr}. Empty initial financials awaiting document upload.`,
      checklist: {
        panIdentityVerified: true,
        form16Reconciled: false,
        bankAccountValidated: false,
        consentLogged: Boolean(clientData.dpdpConsentAccepted),
        discrepanciesResolved: false,
      },
      incomes: {
        salary: 0,
        houseProperty: 0,
        business: 0,
        capitalGainsLTCG: 0,
        capitalGainsSTCG: 0,
        otherSources: 0,
      },
      deductions: {
        sec80C: 0,
        sec80D: 0,
        sec80CCD1B: 0,
        sec24b: 0,
        sec80TTA: 0,
      },
      taxesPaid: {
        tdsSalary: 0,
        tdsDividend: 0,
        advanceTax: 0,
        selfAssessmentTax: 0,
        totalTds: 0,
      },
      reconciliationMatrix: [],
      caApproval: {
        isApproved: false,
        approvedBy: null,
        approvedAt: null,
        verificationChecklist: {
          panIdentityConfirmed: true,
          traces26asVerified: false,
          aisSftReconciled: false,
          bankValidated: false,
          deductionReceiptsAudited: false,
        },
      },
    }

    // Also create initial consent record
    const newConsent = {
      id: `cns-${Date.now()}`,
      clientId: newId,
      clientName: newClient.name,
      pan: newClient.pan,
      assessmentYear: caseAy,
      scope: `${newClient.category} Tax Return Filing & Statutory Verification`,
      status: backendSynced || clientData.dpdpConsentAccepted ? 'ACTIVE' : 'PENDING',
      ipAddress: 'Awaiting Client Digital Signature',
      userAgent: '—',
      timestamp: new Date().toISOString(),
      sessionIdHash: `cns-token-${newId}`,
      legalDeclaration: `Pending DPDP consent authorization for Sharma & Co. Chartered Accountants to process tax records for ${newClient.name} (${newClient.pan}).`,
      validUntil: '2027-03-31T23:59:59Z',
    }

    setClients((prev) => [newClient, ...(wasDemoMode ? prev.filter((c) => !c.isSyntheticDemo) : prev)])
    setTaxCases((prev) => [newCase, ...(wasDemoMode ? prev.filter((tc) => !tc.isSyntheticDemo) : prev)])
    setConsents((prev) => [newConsent, ...prev])
    setActiveClientId(newId)
    if (wasDemoMode && apiClient.getAccessToken()) {
      syncBackendWorkspace(null, { demoMode: false }).catch(() => {})
    }
    addAuditLog(
      'CLIENT_CREATED',
      `New taxpayer profile ${newClient.name} (${newClient.pan}) onboarded as ${legalType} (${newClient.category}) with recommended ${recommendedItr}.`,
      newClient.name,
      newClient.pan,
      'Intake'
    )
    return newClient
  }

  // Update client intake questionnaire discovery answers & recalculate checklist
  const updateClientIntake = async (clientId, intakeDiscovery) => {
    const target = clients.find((c) => c.id === clientId)
    const updatedPan = target?.pan || ''
    const updatedName = target?.name || ''
    const recommendedItr = target
      ? computeRecommendedItr(target.legalType || 'INDIVIDUAL', target.occupationProfile, intakeDiscovery)
      : 'ITR-1 (Sahaj)'

    setClients((prev) =>
      prev.map((c) => {
        if (c.id === clientId) {
          const recItr = computeRecommendedItr(c.legalType || 'INDIVIDUAL', c.occupationProfile, intakeDiscovery)
          const newChecklist = generateDynamicChecklist(c, intakeDiscovery)
          const mandatoryCount = newChecklist.filter((item) => item.mandatory && item.status !== 'WAIVED').length
          return {
            ...c,
            intakeDiscovery,
            itrType: recItr,
            dynamicChecklist: newChecklist,
            docsRequired: mandatoryCount,
          }
        }
        return c
      })
    )

    // Also update corresponding tax case with any updated figures
    setTaxCases((prev) =>
      prev.map((tc) => {
        if (tc.clientId === clientId) {
          return {
            ...tc,
            filingForm: recommendedItr,
            incomes: {
              ...tc.incomes,
              salary: intakeDiscovery.salary?.hasIncome === 'YES' ? (intakeDiscovery.salary.employers?.reduce((sum, e) => sum + (Number(e.grossSalary) || 0), 0) || 0) : 0,
              houseProperty: intakeDiscovery.houseProperty?.hasIncome === 'YES' ? (intakeDiscovery.houseProperty.properties?.reduce((sum, p) => sum + (Number(p.annualRentReceived) || 0), 0) || 0) : 0,
              capitalGainsLTCG: intakeDiscovery.capitalGains?.hasIncome === 'YES' ? (Number(intakeDiscovery.capitalGains.summary?.equityLtcg112A) || 0) : 0,
              capitalGainsSTCG: intakeDiscovery.capitalGains?.hasIncome === 'YES' ? (Number(intakeDiscovery.capitalGains.summary?.equityStcg111A) || 0) : 0,
              otherSources: intakeDiscovery.otherSources?.hasIncome === 'YES' ? ((Number(intakeDiscovery.otherSources.estimatedSavingsInterest) || 0) + (Number(intakeDiscovery.otherSources.estimatedDividends) || 0)) : 0,
            },
            deductions: {
              ...tc.deductions,
              sec80C: Number(intakeDiscovery.deductions?.claimed80C) || 0,
              sec80D: Number(intakeDiscovery.deductions?.claimed80DHealth) || 0,
              sec80CCD1B: Number(intakeDiscovery.deductions?.claimed80CCD1B_NPS) || 0,
            },
          }
        }
        return tc
      })
    )

    if (apiClient.getAccessToken() && target && PAN_FORMAT_REGEX.test(String(updatedPan).toUpperCase())) {
      try {
        const synced = await ensureClientSynced({ ...target, intakeDiscovery, itrType: recommendedItr })
        await apiClient.putClientIntake(updatedPan.toUpperCase(), intakeDiscovery)
        const resolvedCaseId = synced.caseId || resolveBackendCaseId(synced.clientId, target.activeAY || activeAy)
        const rawItr = await apiClient.getITRSelection(synced.clientId, resolvedCaseId).catch(() => null)
        if (rawItr) setBackendItrSelection(mapBackendITRSelectionToUi(rawItr))
      } catch (err) {
        console.warn('Backend intake discovery sync warning:', err?.message || err)
      }
    }

    addAuditLog(
      'INTAKE_DISCOVERY_UPDATED',
      `Updated 5-head income discovery and regenerated dynamic checklist for ${updatedName} (${updatedPan}). Form aligned to ${recommendedItr}.`,
      updatedName,
      updatedPan,
      'Intake'
    )
  }

  const deleteClient = async (id, { confirmPermanentDelete = true, forcePurgeFiled = false } = {}) => {
    const target = clients.find((c) => c.id === id)
    if (apiClient.getAccessToken()) {
      await apiClient.deleteClient(id, { confirmPermanentDelete, forcePurgeFiled })
      refreshOperationsQueue()
    }
    setClients((prev) => prev.filter((c) => c.id !== id))
    setDocuments((prev) => prev.filter((d) => d.clientId !== id))
    setTaxCases((prev) => prev.filter((tc) => tc.clientId !== id))
    setConsents((prev) => prev.filter((c) => c.clientId !== id))
    if (activeClientId === id) {
      const remaining = clients.filter((c) => c.id !== id)
      setActiveClientId(remaining.length > 0 ? remaining[0].id : '')
    }
    addAuditLog('CLIENT_PERMANENTLY_DELETED', `Permanently purged taxpayer profile ${target?.name || id} (${target?.pan || '—'}) and local vault data.`)
  }

  const archiveClient = async (id, reason = '') => {
    const target = clients.find((c) => c.id === id)
    if (apiClient.getAccessToken()) {
      await apiClient.archiveClient(id, reason)
      await syncBackendWorkspace(authSession, { force: true, includeArchived: showArchivedClients })
      refreshOperationsQueue()
    } else {
      setClients((prev) => prev.map((c) => (c.id === id ? { ...c, isArchived: true, archiveReason: reason } : c)))
    }
    addAuditLog('CLIENT_ARCHIVED', `Archived taxpayer ${target?.name || id} (${target?.pan || '—'}) cleanly while keeping all local files intact.`)
  }

  const restoreClient = async (id) => {
    const target = clients.find((c) => c.id === id)
    if (apiClient.getAccessToken()) {
      await apiClient.restoreClient(id)
      await syncBackendWorkspace(authSession, { force: true, includeArchived: showArchivedClients })
      refreshOperationsQueue()
    } else {
      setClients((prev) => prev.map((c) => (c.id === id ? { ...c, isArchived: false, archiveReason: null } : c)))
    }
    addAuditLog('CLIENT_RESTORED', `Restored archived taxpayer ${target?.name || id} (${target?.pan || '—'}) to active firm directory.`)
  }

  const clearAllClients = async () => {
    setClients([])
    setDocuments([])
    setTaxCases([])
    setConsents([])
    setActiveClientId('')
    setBackendReconciliation(null)
    setBackendTaxComparison(null)
    setBackendItrSelection(null)
    setBackendFilingPackage(null)
    setOperationsQueue((prev) =>
      prev
        ? {
            ...prev,
            summary: {
              ...(prev.summary || {}),
              total_customers: 0,
              total_cases: 0,
              active_tax_cases: 0,
              docs_awaiting_extraction: 0,
              cases_with_missing_docs: 0,
              cases_with_no_docs: 0,
              cases_with_partial_docs: 0,
              cases_requiring_doc_review_or_replacement: 0,
              cases_with_all_required_docs: 0,
              cases_with_recon_discrepancies: 0,
              cases_with_prepared_workpapers: 0,
              awaiting_partner_review: 0,
            },
            items: [],
          }
        : null
    )
    if (apiClient.getAccessToken()) {
      await apiClient.clearAllClients(investorDemoMode).catch(() => null)
      await refreshOperationsQueue()
    }
    addAuditLog('CLEAR_ALL_DATA', 'Removed all taxpayer profiles from firm workspace as per user direction.')
  }

  const seedStatutoryTaxpayers = () => {
    setClients(SAMPLE_STATUTORY_CLIENTS)
    setDocuments(SAMPLE_STATUTORY_DOCUMENTS)
    setTaxCases(SAMPLE_STATUTORY_TAX_CASES)
    setConsents(SAMPLE_STATUTORY_CONSENTS)
    setActiveClientId('cli-001')
    addAuditLog('SEED_STATUTORY_DATA', 'Loaded 7 real statutory Indian tax entity demonstration profiles across Section 2(31).')
  }

  const updateClient = async (id, updatedFields) => {
    const existing = clients.find((c) => c.id === id)
    const mergedClient = existing ? { ...existing, ...updatedFields } : null
    if (mergedClient?.pan) {
      mergedClient.pan = String(mergedClient.pan).trim().toUpperCase()
    }
    setClients((prev) =>
      prev.map((c) => (c.id === id ? { ...c, ...updatedFields, ...(mergedClient?.pan ? { pan: mergedClient.pan } : {}) } : c))
    )
    if (mergedClient?.pan) {
      setTaxCases((prev) =>
        prev.map((tc) =>
          tc.clientId === id
            ? { ...tc, clientName: mergedClient.name || tc.clientName, pan: mergedClient.pan }
            : tc
        )
      )
    }
    if (apiClient.getAccessToken() && mergedClient && PAN_FORMAT_REGEX.test(mergedClient.pan || '')) {
      try {
        await ensureClientSynced(mergedClient, true)
      } catch (err) {
        console.warn('Backend client update sync warning:', err?.message || err)
      }
    }
    addAuditLog('CLIENT_UPDATED', `Updated profile records for client ID ${id}.`, mergedClient?.name || activeClient?.name, mergedClient?.pan || activeClient?.pan, 'Management')
  }

  // Grant DPDP Consent Action
  const grantConsent = (clientId = activeClientId) => {
    const targetClient = clients.find((c) => c.id === clientId)
    if (!targetClient) return

    setClients((prev) =>
      prev.map((c) => {
        if (c.id !== clientId) return c
        const up = c.docsUploaded || 0
        const req = c.docsRequired || 4
        return {
          ...c,
          consentStatus: 'Active',
          consentDate: new Date().toISOString(),
          status: up >= req ? 'Documents Uploaded' : 'Documents Pending',
        }
      })
    )

    setTaxCases((prev) =>
      prev.map((tc) => {
        if (tc.clientId !== clientId) return tc
        return {
          ...tc,
          checklist: {
            ...tc.checklist,
            consentLogged: true,
          },
        }
      })
    )

    // Update or add demonstration consent ledger entry
    setConsents((prev) => {
      const existingIdx = prev.findIndex((c) => c.clientId === targetClient.id)
      const newEntry = {
        id: `cns-${Date.now()}`,
        clientId: targetClient.id,
        clientName: targetClient.name,
        pan: targetClient.pan,
        assessmentYear: activeAy,
        scope: 'Comprehensive Tax Return Preparation & Personal Finance Advisory',
        status: 'ACTIVE',
        timestamp: new Date().toISOString(),
        validUntil: '2027-03-31T23:59:59Z',
        ipAddress: '103.22.140.12 (Simulated Sandbox IP, India)',
        userAgent: navigator.userAgent || 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) Demo/1.0',
        sessionIdHash: `demo-hash-${Math.random().toString(16).substring(2, 10)}${Math.random().toString(16).substring(2, 10)}`,
        legalDeclaration: `Demonstration consent authorization granted by ${targetClient.name} for Sharma & Co. Chartered Accountants under DPDP guidelines.`,
      }
      if (existingIdx >= 0) {
        const updated = [...prev]
        updated[existingIdx] = newEntry
        return updated
      }
      return [newEntry, ...prev]
    })

    addAuditLog(
      'CONSENT_GRANTED_DEMO',
      `Demonstration DPDP digital consent captured for ${targetClient.name} (${targetClient.pan}). Purpose: ITR Filing & Personal Finance Advisory.`,
      targetClient.name,
      targetClient.pan,
      'Consent Concept'
    )
  }

  // Document Actions
  const mapCategoryToChecklistIds = (category) => {
    switch (category) {
      case 'FORM_16':
      case 'Form 16':
        return ['salary-form16']
      case 'FORM_26AS':
      case 'Form 26AS':
        return ['tax-26as-traces']
      case 'AIS':
      case 'TIS':
      case 'AIS_TIS':
      case 'AIS / TIS':
        return ['tax-ais-tis', 'os-bank-interest']
      case 'BANK_STATEMENT':
      case 'Bank Statements':
        return ['os-bank-interest', 'bp-44ad-bank-statement']
      case 'INVESTMENT_PROOF':
      case 'Investment Proofs':
        return ['ded-80c-receipts', 'ded-80d-mediclaim']
      case 'PROPERTY_DOCUMENT':
        return ['hp-interest-cert', 'hp-rent-agreement']
      case 'CAPITAL_GAINS_STATEMENT':
        return ['cg-broker-statement', 'cg-property-deeds']
      case 'BUSINESS_RECORD':
        return ['bp-pnl-balancesheet', 'bp-44ad-bank-statement']
      default:
        return []
    }
  }

  const addDocument = (docData) => {
    const normalizedBackendDoc =
      docData && (docData.extracted_data || docData.extraction_engine || docData.client_id)
        ? mapBackendDocumentToUi(docData)
        : null

    const baseData = normalizedBackendDoc || docData
    const targetChecklistIds =
      baseData.checklistItemIds && baseData.checklistItemIds.length > 0
        ? baseData.checklistItemIds
        : mapCategoryToChecklistIds(baseData.category)

    const newDoc = {
      id: baseData.id || `doc-${Date.now()}-${Math.random().toString(36).substring(2, 7)}`,
      clientId: baseData.clientId || activeClientId,
      clientPan: baseData.clientPan || activeClient?.pan,
      caseId: baseData.caseId || activeTaxCase?.caseId || activeTaxCase?.id,
      assessmentYear: baseData.assessmentYear || activeTaxCase?.assessmentYear || activeAy,
      name: baseData.name || baseData.filename,
      category: baseData.category,
      checklistItemIds: targetChecklistIds,
      fileSizeBytes: baseData.fileSizeBytes || 0,
      fileHashSha256: baseData.fileHashSha256 || null,
      processingStatus: baseData.processingStatus || 'UPLOADED',
      caReviewStatus: baseData.caReviewStatus || 'PENDING_REVIEW',
      reviewNotes: baseData.reviewNotes || null,
      waiveReason: baseData.waiveReason || null,
      uploadDate: baseData.uploadDate || new Date().toISOString(),
      status: baseData.status || 'Uploaded',
      encryptionStatus: 'Secured Private Storage (SHA-256)',
      extractionSupported: Boolean(baseData.extractionSupported),
      extractionEngine:
        baseData.extractionEngine ||
        (baseData.extractionSupported ? 'DETERMINISTIC_PDF' : 'UNSUPPORTED_TYPE'),
      evidenceScore: baseData.evidenceScore ?? null,
      evidenceMethodology: baseData.evidenceMethodology || null,
      extractedData: baseData.extractedData || {},
      citations: baseData.citations || [],
      boundingCitations: baseData.boundingCitations || baseData.citations || [],
      correctedFields: baseData.correctedFields || {},
      ...baseData,
    }

    setDocuments((prev) => [newDoc, ...prev])

    // Update client uploaded count & dynamic checklist
    setClients((prev) =>
      prev.map((c) => {
        if (c.id !== (newDoc.clientId || activeClientId)) return c
        const updatedChecklist = (c.dynamicChecklist || []).map((item) => {
          if (targetChecklistIds.includes(item.id) && item.status !== 'WAIVED') {
            return { ...item, status: 'RECEIVED' }
          }
          return item
        })
        const newCount = (c.docsUploaded || 0) + 1
        const required = c.docsRequired || 4
        const newStatus = newCount >= required ? 'Documents Uploaded' : 'Documents Pending'
        return {
          ...c,
          docsUploaded: newCount,
          dynamicChecklist: updatedChecklist,
          status: newStatus,
        }
      })
    )

    setTaxCases((prev) =>
      prev.map((tc) => {
        if (tc.clientId !== (newDoc.clientId || activeClientId)) return tc
        const existingDocsCount =
          documents.filter((d) => d.clientId === (newDoc.clientId || activeClientId)).length + 1
        const required = activeClient?.docsRequired || 4
        return {
          ...tc,
          status: existingDocsCount >= required ? 'Documents Uploaded' : 'Documents Pending',
        }
      })
    )

    addAuditLog(
      'DOC_UPLOAD',
      `Uploaded ${newDoc.name} (${newDoc.category}). Case ownership verified & checksum indexed.`,
      activeClient?.name,
      activeClient?.pan,
      'Document'
    )
    return newDoc
  }

  const updateDocumentReviewStatus = async (docId, newStatus, reviewNotes = '', waiveReason = '') => {
    const targetDoc = documents.find((d) => d.id === docId)
    let mappedUpdated = null

    if (apiClient.getAccessToken() && targetDoc?.isBackendSynced) {
      const updatedRaw = await apiClient.updateDocumentStatus(
        docId,
        newStatus,
        reviewNotes || null,
        waiveReason || null
      )
      mappedUpdated = mapBackendDocumentToUi(updatedRaw)
    }

    setDocuments((prev) =>
      prev.map((d) => {
        if (d.id !== docId) return d
        if (mappedUpdated) return mappedUpdated
        return {
          ...d,
          caReviewStatus: newStatus,
          reviewNotes: reviewNotes || d.reviewNotes,
          waiveReason: waiveReason || d.waiveReason,
        }
      })
    )

    if (targetDoc && targetDoc.checklistItemIds) {
      setClients((prev) =>
        prev.map((c) => {
          if (c.id !== targetDoc.clientId) return c
          const updatedChecklist = (c.dynamicChecklist || []).map((item) => {
            if (targetDoc.checklistItemIds.includes(item.id)) {
              return {
                ...item,
                status: newStatus === 'WAIVED' ? 'WAIVED' : newStatus === 'VERIFIED' ? 'RECEIVED' : item.status,
                waiveReason: newStatus === 'WAIVED' ? waiveReason : item.waiveReason,
              }
            }
            return item
          })
          return { ...c, dynamicChecklist: updatedChecklist }
        })
      )
    }

    addAuditLog(
      'DOCUMENT_REVIEW_UPDATED',
      `Document review status updated to ${newStatus} for doc ${docId}. Notes: ${reviewNotes || 'None'}. Reason: ${waiveReason || 'N/A'}.`,
      activeClient?.name,
      activeClient?.pan,
      'Document'
    )
    return mappedUpdated
  }

  const deleteDocument = async (docId) => {
    const docToDelete = documents.find((d) => d.id === docId)
    if (apiClient.getAccessToken() && docToDelete?.isBackendSynced) {
      await apiClient.deleteDocument(docId)
    }
    setDocuments((prev) => prev.filter((d) => d.id !== docId))
    if (docToDelete) {
      setClients((prev) =>
        prev.map((c) => {
          if (c.id !== docToDelete.clientId) return c
          return {
            ...c,
            docsUploaded: Math.max(0, (c.docsUploaded || 1) - 1),
          }
        })
      )
      addAuditLog(
        'DOCUMENT_DELETED',
        `Removed document ${docToDelete.name || docToDelete.filename || docId}.`,
        activeClient?.name,
        activeClient?.pan,
        'Document'
      )
    }
  }

  const requestMissingDocuments = async (clientId, missingItemIds, customNotes = '') => {
    const targetClient = clients.find((c) => c.id === clientId) || activeClient
    if (!targetClient) return null

    const matchingCase =
      taxCases.find((tc) => tc.clientId === targetClient.id) || activeTaxCase
    const resolvedCaseId =
      matchingCase?.caseId ||
      matchingCase?.id ||
      resolveBackendCaseId(targetClient.id, targetClient.activeAY || activeAy)

    let notice = null
    try {
      if (!apiClient.getAccessToken()) {
        throw new ApiError(0, 'Unauthenticated preview fallback')
      }
      notice = await apiClient.requestMissingDocuments({
        clientId: targetClient.id,
        caseId: resolvedCaseId,
        checklistItemIds: missingItemIds,
        customNotes,
      })
    } catch (err) {
      if (err instanceof ApiError && (err.status === 401 || err.status === 403)) {
        throw err
      }
      notice = {
        recipient_name: targetClient.name,
        recipient_email: targetClient.email || 'client@example.com',
        recipient_mobile: targetClient.mobile || '+91 98000 00000',
        subject: `Document Request: Pending ITR Filing for ${activeAy}`,
        email_body: `Dear ${targetClient.name},\n\nPlease provide your pending tax documents:\n${missingItemIds.join('\n')}\n\nWarm regards,\nCA Bharat AI`,
        whatsapp_body: `Hello ${targetClient.name}, please upload your pending tax documents to complete your return filing.`,
        missing_items: missingItemIds.map((id) => ({ id, title: id.replace('-', ' ').toUpperCase() })),
        is_simulated_dispatch: true,
        notice_disclaimer: 'Draft outreach preview only. No external SMS/email transmission performed.',
        generated_at: new Date().toISOString(),
      }
    }

    // Update checklist item statuses to 'REQUESTED'
    setClients((prev) =>
      prev.map((c) => {
        if (c.id !== targetClient.id) return c
        const updatedChecklist = (c.dynamicChecklist || []).map((item) => {
          if (missingItemIds.includes(item.id) && item.status !== 'RECEIVED' && item.status !== 'WAIVED') {
            return { ...item, status: 'REQUESTED' }
          }
          return item
        })
        return { ...c, dynamicChecklist: updatedChecklist }
      })
    )

    addAuditLog(
      'MISSING_DOCS_REQUESTED',
      `Generated draft missing documents outreach for ${targetClient.name} (${targetClient.pan}). Items: ${missingItemIds.join(', ')}.`,
      targetClient.name,
      targetClient.pan,
      'Outreach'
    )

    return notice
  }

  // Simulate AI Extraction
  const runSimulatedExtraction = (callback) => {
    setIsSimulatingExtraction(true)
    setTimeout(() => {
      // Mark active client's documents as Processed
      setDocuments((prev) =>
        prev.map((d) =>
          d.clientId === activeClientId ? { ...d, status: 'Processed' } : d
        )
      )
      setIsSimulatingExtraction(false)

      // Check if active client needs populated records upon extraction (e.g. Dr. Suresh or new client)
      if (
        activeTaxCase &&
        (activeTaxCase.incomes?.salary === 0 && activeTaxCase.incomes?.otherSources === 0)
      ) {
        const isProfessional = activeClient?.category?.includes('Professional')
        const grossSalary = isProfessional ? 0 : 1650000
        const grossProfessional = isProfessional ? 1800000 : 0
        const otherSources = 22000
        const totalTds = isProfessional ? 180000 : 190000

        const generatedReconciliationItems = [
          {
            id: `rec-${Date.now()}-1`,
            category: isProfessional ? 'Professional Receipts (Sec 194J)' : 'Salary Income',
            item: isProfessional ? 'Gross Professional Receipts (Sec 194J)' : 'Gross Salary (Sec 17(1))',
            form16: isProfessional ? grossProfessional : grossSalary,
            form26AS: isProfessional ? grossProfessional : grossSalary,
            aisTis: isProfessional ? grossProfessional : grossSalary,
            status: 'MATCHED',
            riskLevel: 'Low',
            notes: 'Consistent across TDS certificate, Form 26AS Part A, and AIS schedule.',
          },
          {
            id: `rec-${Date.now()}-2`,
            category: 'Tax Deducted at Source',
            item: isProfessional ? 'TDS on Professional Fees (Sec 194J)' : 'TDS on Salary (Sec 192)',
            form16: totalTds,
            form26AS: totalTds,
            aisTis: totalTds,
            status: 'MATCHED',
            riskLevel: 'Low',
            notes: 'TDS deposit verified in TRACES OLTAS database.',
          },
          {
            id: `rec-${Date.now()}-3`,
            category: 'Income from Other Sources',
            item: 'Savings Bank Interest (Demo Bank)',
            form16: 0,
            form26AS: 0,
            aisTis: otherSources,
            status: 'MISMATCH_UNREPORTED',
            riskLevel: 'Moderate',
            sourceCitation: 'AIS SFT-005 • Page 3 (Demo Bank savings interest)',
            noticeRisk: 'Moderate Risk: Potential mismatch notice u/s 143(1)(a) if omitted.',
            actionRequired: 'Add ₹22,000 under Income from Other Sources; claim ₹10,000 deduction u/s 80TTA.',
            isAccepted: false,
          },
        ]

        setTaxCases((prev) =>
          prev.map((tc) => {
            if (tc.clientId !== activeClientId) return tc
            return {
              ...tc,
              status: 'Discrepancies Found',
              filingForm: isProfessional ? 'ITR-3' : 'ITR-1',
              checklist: {
                ...tc.checklist,
                form16Reconciled: true,
                bankAccountValidated: true,
                discrepanciesResolved: false,
              },
              incomes: {
                salary: grossSalary,
                houseProperty: 0,
                capitalGainsLTCG: 0,
                capitalGainsSTCG: 0,
                otherSources: otherSources,
              },
              deductions: {
                sec80C: 150000,
                sec80D: 50000,
                sec80CCD1B: 0,
                sec24b: 0,
                sec80TTA: 10000,
              },
              taxesPaid: {
                tdsSalary: totalTds,
                tdsDividend: 0,
                advanceTax: 0,
                selfAssessmentTax: 0,
                totalTds: totalTds,
              },
              reconciliationItems: generatedReconciliationItems,
            }
          })
        )

        setClients((prev) =>
          prev.map((c) => {
            if (c.id !== activeClientId) return c
            return {
              ...c,
              status: 'Discrepancies Found',
              discrepancyCount: 1,
              refundExpected: 14400,
            }
          })
        )
      } else {
        // If client already had data, sync to proper stage
        setTaxCases((prev) =>
          prev.map((tc) => {
            if (tc.clientId !== activeClientId) return tc
            const hasUnresolved = tc.reconciliationItems?.some((i) => !i.isAccepted && i.status.includes('MISMATCH'))
            return {
              ...tc,
              status: hasUnresolved ? 'Discrepancies Found' : 'Ready for Review',
            }
          })
        )
        setClients((prev) =>
          prev.map((c) => {
            if (c.id !== activeClientId) return c
            const count = c.discrepancyCount || 0
            return {
              ...c,
              status: count > 0 ? 'Discrepancies Found' : 'Ready for Review',
            }
          })
        )
      }

      addAuditLog(
        'AI_EXTRACTION_COMPLETED',
        `Completed OCR extraction, schedule parsing, and bounding citations for ${activeClient?.name} (${activeClient?.pan}).`,
        activeClient?.name,
        activeClient?.pan,
        'AI Pipeline'
      )
      if (callback) callback()
    }, 2800)
  }

  // 3-Way Reconciliation Actions
  const acceptDiscrepancy = (itemId) => {
    if (!activeTaxCase) return

    let acceptedItem = null

    setTaxCases((prev) =>
      prev.map((tc) => {
        if (tc.caseId !== activeTaxCase.caseId) return tc

        const updatedItems = tc.reconciliationItems.map((item) => {
          if (item.id === itemId) {
            acceptedItem = item
            return { ...item, isAccepted: true, status: 'MATCHED_RESOLVED' }
          }
          return item
        })

        const allResolved = updatedItems.every(
          (item) => item.isAccepted || item.status === 'MATCHED' || item.status === 'MATCHED_RESOLVED'
        )

        // Adjust incomes if other sources or capital gains accepted
        const updatedIncomes = { ...tc.incomes }
        if (acceptedItem?.item?.includes('Savings Bank Interest') || acceptedItem?.category?.includes('Other Sources')) {
          updatedIncomes.otherSources = Math.max(updatedIncomes.otherSources, acceptedItem.aisTis || 46000)
        }
        if (acceptedItem?.category?.includes('Capital Gains')) {
          updatedIncomes.capitalGainsLTCG = Math.max(updatedIncomes.capitalGainsLTCG, acceptedItem.aisTis || 58000)
        }

        return {
          ...tc,
          incomes: updatedIncomes,
          reconciliationItems: updatedItems,
          status: allResolved ? 'Ready for Review' : 'Discrepancies Found',
          checklist: {
            ...tc.checklist,
            discrepanciesResolved: allResolved,
          },
        }
      })
    )

    setClients((prev) =>
      prev.map((c) => {
        if (c.id !== activeClientId) return c
        const newCount = Math.max(0, (c.discrepancyCount || 1) - 1)
        return {
          ...c,
          discrepancyCount: newCount,
          status: newCount === 0 ? 'Ready for Review' : 'Discrepancies Found',
        }
      })
    )

    addAuditLog(
      'DISCREPANCY_ACCEPTED',
      `Accepted discrepancy ${itemId} based on AIS verification. Adjusted gross income.`,
      activeClient?.name,
      activeClient?.pan,
      'Reconciliation'
    )
  }

  // CA Sign-off Action (Simulated Prototype Action)
  const approveTaxCase = (
    caseId,
    caNotes = 'Verified against TRACES 26AS, AIS SFT records, and Form 16 Part A+B. TDS credit validated in OLTAS.'
  ) => {
    const hash =
      'demo-sha256-' +
      Math.random().toString(16).substring(2, 10) +
      '9e73d102' +
      Math.random().toString(16).substring(2, 10)

    setTaxCases((prev) =>
      prev.map((tc) => {
        if (tc.caseId !== caseId) return tc
        return {
          ...tc,
          status: 'CA Approved',
          reviewerNotes: caNotes,
          approval: {
            isApproved: true,
            approvedBy: 'CA Rajesh Sharma (Demo Partner • FCA #DEMO049281)',
            approvedAt: new Date().toISOString(),
            sha256Hash: hash,
          },
        }
      })
    )

    setClients((prev) =>
      prev.map((c) => (c.id === activeClientId ? { ...c, status: 'CA Approved' } : c))
    )

    addAuditLog(
      'CA_ITR_APPROVED',
      `CA Rajesh Sharma simulated approval on ITR filing pack for ${activeClient?.name} (${activeClient?.pan}). Demo Identifier: ${hash}`,
      activeClient?.name,
      activeClient?.pan,
      'Approval (Demo)'
    )

    const newNotif = {
      id: `notif-${Date.now()}-${Math.random().toString(36).substring(2, 7)}`,
      title: `Simulated Sign-Off: ${activeClient?.name}`,
      message: `Return approved under FCA #DEMO049281. Filing pack JSON is ready for download.`,
      timestamp: 'Just now',
      read: false,
      type: 'success',
      link: '/tax-reconciliation',
    }
    setNotifications((prev) => [newNotif, ...prev])
  }

  // Record Report Generated
  // Step 06 Backend Auth & Synchronisation
  const clearAuthError = () => setAuthError(null)
  const clearExtractionError = () => setExtractionError(null)
  const clearReconciliationError = () => setReconciliationError(null)

  useEffect(() => {
    const unsubscribe = apiClient.onAuthError((err) => {
      if (err?.status === 401) {
        setAuthSession(null)
        setBackendReconciliation(null)
        setBackendTaxComparison(null)
      }
      setAuthError(err?.message || 'Backend authorization error.')
    })
    return unsubscribe
  }, [])

  const refreshClientArtifacts = async (clientId = activeClientId, caseId = null) => {
    if (!clientId || !apiClient.getAccessToken()) {
      setClientArtifacts([])
      return []
    }
    try {
      const list = await apiClient.listClientArtifacts?.(clientId, caseId).catch(() => [])
      const safe = Array.isArray(list) ? list : []
      setClientArtifacts(safe)
      return safe
    } catch {
      return []
    }
  }

  const fetchClientReconciliationAndTax = async (clientId, caseId = null) => {
    if (!clientId || !apiClient.getAccessToken()) return null
    const reqSeq = ++activeFetchSeqRef.current
    setIsLoadingReconciliation(true)
    setReconciliationError(null)
    setTaxError(null)
    try {
      const [rawMatrix, rawTax, rawItr, rawFiling, rawArtifacts, rawInsights] = await Promise.all([
        apiClient.getBackendReconciliation(clientId, caseId).catch((err) => {
          if (err?.status !== 404 && reqSeq === activeFetchSeqRef.current) {
            setReconciliationError(err?.message || 'Unable to load reconciliation.')
          }
          return null
        }),
        apiClient.getBackendTaxCalculation(clientId, caseId).catch((err) => {
          if (err?.status !== 404 && reqSeq === activeFetchSeqRef.current) {
            setTaxError(err?.message || 'Unable to load tax calculation.')
          }
          return null
        }),
        apiClient.getITRSelection(clientId, caseId).catch((err) => {
          if (err?.status !== 404 && reqSeq === activeFetchSeqRef.current) {
            setItrSelectionError(err?.message || 'Unable to load ITR selection.')
          }
          return null
        }),
        apiClient.getFilingPackage(clientId, caseId).catch(() => {
          return null
        }),
        apiClient.listClientArtifacts?.(clientId, caseId).catch(() => []) || Promise.resolve([]),
        apiClient.getClientFinancialInsights?.(clientId, caseId).catch(() => null) || Promise.resolve(null),
      ])
      if (reqSeq !== activeFetchSeqRef.current) return null
      const mappedMatrix = rawMatrix ? mapBackendReconciliationToUi(rawMatrix) : null
      const mappedTax = rawTax ? mapBackendTaxComparisonToUi(rawTax) : null
      const mappedItr = rawItr ? mapBackendITRSelectionToUi(rawItr) : null
      const mappedFiling = rawFiling ? mapBackendFilingPackageToUi(rawFiling) : null
      setBackendReconciliation(mappedMatrix)
      setBackendTaxComparison(mappedTax)
      setBackendItrSelection(mappedItr)
      setBackendFilingPackage(mappedFiling)
      setClientArtifacts(Array.isArray(rawArtifacts) ? rawArtifacts : [])
      setBackendInsightsSummary(rawInsights || null)
      return { matrix: mappedMatrix, tax: mappedTax, itr: mappedItr, filing: mappedFiling }
    } finally {
      if (reqSeq === activeFetchSeqRef.current) {
        setIsLoadingReconciliation(false)
      }
    }
  }

  const fetchClientDocumentsFromBackend = async (clientId, caseId = null) => {
    if (!clientId || !apiClient.getAccessToken()) return []
    const rawDocs = await apiClient.getDocumentsByClient(clientId, caseId)
    const mapped = (Array.isArray(rawDocs) ? rawDocs : []).map(mapBackendDocumentToUi)
    setDocuments((prev) => [
      ...prev.filter((d) => d.clientId !== clientId),
      ...mapped,
    ])
    return mapped
  }

  const isOnClientPortalRoute = () =>
    typeof window !== 'undefined' &&
    (window.location.pathname.startsWith('/portal') ||
      window.location.pathname.startsWith('/invite'))

  const syncBackendWorkspace = async (sessionOverride = null, options = {}) => {
    const activeToken = sessionOverride?.access_token || apiClient.getAccessToken()
    if (!activeToken) return null
    const sessionRole = sessionOverride?.role || authSession?.role
    if (sessionRole === 'CLIENT' && isOnClientPortalRoute()) {
      return []
    }
    const useDemoMode = typeof options?.demoMode === 'boolean' ? options.demoMode : investorDemoMode
    const syncKey = `${activeToken}:${useDemoMode ? 'demo' : 'live'}`

    if (!options?.force && syncInFlightRef.current.key === syncKey && syncInFlightRef.current.promise) {
      return syncInFlightRef.current.promise
    }

    const runSync = async () => {
      setIsSyncingBackend(true)
      setAuthError(null)
      try {
        const inclArch = options?.includeArchived ?? showArchivedClients
        const backendClients = useDemoMode
          ? await apiClient.getDemoClients()
          : await apiClient.getClients(inclArch)
        if (!Array.isArray(backendClients)) return null

        // [P1] CAN-01 fix: never blend mock INITIAL_CLIENTS into authenticated backend directories
        const { mergedClients, mergedTaxCases, idRemap } = mergeBackendClientsAndCases({
          backendClients,
          localClients: [],
          localTaxCases: [],
          defaultIntakeDiscovery: createBlankDiscovery(),
          generateChecklist: generateDynamicChecklist,
          computeItr: computeRecommendedItr,
        })

        setClients(mergedClients)
        setTaxCases(mergedTaxCases)
        lastSyncedKeyRef.current = syncKey

        if (useDemoMode) {
          apiClient.getDemoManifest().then((m) => m && setDemoManifest(m)).catch(() => {})
        }

        if (Object.keys(idRemap).length > 0) {
          setDocuments((prev) =>
            prev.map((d) => (idRemap[d.clientId] ? { ...d, clientId: idRemap[d.clientId] } : d))
          )
        }

        const preferredClientId = activeClientId || loadFromStorage(STORAGE_KEYS.ACTIVE_CLIENT_ID, '')
        let resolvedActiveId = idRemap[preferredClientId] || preferredClientId
        let matchedClient = mergedClients.find((c) => c.id === resolvedActiveId)

        if (!matchedClient) {
          resolvedActiveId = backendClients[0]?.id || mergedClients[0]?.id || ''
          matchedClient = mergedClients.find((c) => c.id === resolvedActiveId)
        } else if (!useDemoMode && !matchedClient.isBackendSynced && !PAN_FORMAT_REGEX.test(String(matchedClient.pan || '').toUpperCase())) {
          if (backendClients[0]?.id) {
            resolvedActiveId = backendClients[0].id
            matchedClient = mergedClients.find((c) => c.id === resolvedActiveId)
          }
        }

        hasCompletedInitialSyncRef.current = true
        let resolvedCaseId = null
        if (resolvedActiveId && matchedClient?.isBackendSynced) {
          const matchedCase = mergedTaxCases.find((tc) => tc.clientId === resolvedActiveId)
          resolvedCaseId =
            matchedClient?.activeCaseId ||
            matchedCase?.caseId ||
            resolveBackendCaseId(resolvedActiveId, matchedClient?.activeAY)
          lastAutoClientFetchRef.current = `${activeToken}:${resolvedActiveId}:${resolvedCaseId || ''}`
        }

        if (resolvedActiveId !== activeClientId) {
          setActiveClientId(resolvedActiveId || '')
        }

        // Refresh live firm profile, staff roster, and case queue cleanly in parallel for CA accounts
        if (sessionRole !== 'CLIENT') {
          if (typeof apiClient.getFirmProfile === 'function') {
            apiClient.getFirmProfile().then((fp) => fp && setFirmProfile(fp)).catch(() => {})
          }
          if (typeof apiClient.listFirmUsers === 'function') {
            apiClient.listFirmUsers().then((fu) => Array.isArray(fu) && setFirmUsers(fu)).catch(() => {})
          }
          if (typeof apiClient.listFirmCases === 'function') {
            apiClient.listFirmCases().then((fc) => Array.isArray(fc) && setFirmCases(fc)).catch(() => {})
          }
          if (typeof apiClient.getOperationsQueue === 'function') {
            apiClient.getOperationsQueue(useDemoMode).then((oq) => oq && setOperationsQueue(oq)).catch(() => {})
          }
        }

        if (resolvedActiveId && matchedClient?.isBackendSynced) {
          await Promise.all([
            fetchClientDocumentsFromBackend(resolvedActiveId, resolvedCaseId).catch(() => []),
            fetchClientReconciliationAndTax(resolvedActiveId, resolvedCaseId).catch(() => null),
          ])
        }
        return backendClients
      } catch (err) {
        if (!(err instanceof ApiError)) {
          setAuthError(err?.message || 'Failed to sync workspace from backend.')
        }
        throw err
      } finally {
        if (syncInFlightRef.current.key === syncKey) {
          syncInFlightRef.current = { key: null, promise: null }
        }
        setIsSyncingBackend(false)
      }
    }

    const promise = runSync()
    syncInFlightRef.current = { key: syncKey, promise }
    return promise
  }

  useEffect(() => {
    if (authSession?.access_token && !(authSession?.role === 'CLIENT' && isOnClientPortalRoute())) {
      const syncKey = `${authSession.access_token}:${investorDemoMode ? 'demo' : 'live'}`
      if (lastSyncedKeyRef.current === syncKey || syncInFlightRef.current.key === syncKey) {
        return
      }
      syncBackendWorkspace(authSession).catch(() => {
        // Error surfaced cleanly through authError / onAuthError
      })
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [authSession?.access_token, authSession?.role])

  useEffect(() => {
    if (!authSession?.access_token || !activeClientId) return
    if (authSession?.role === 'CLIENT' && isOnClientPortalRoute()) return
    const currentClient = clients.find((c) => c.id === activeClientId)
    if (!currentClient || !currentClient.isBackendSynced) {
      setBackendReconciliation(null)
      setBackendTaxComparison(null)
      setBackendItrSelection(null)
      setBackendFilingPackage(null)
      return
    }
    const matchedCase = taxCases.find((tc) => tc.clientId === activeClientId)
    const caseId =
      currentClient?.activeCaseId ||
      matchedCase?.caseId ||
      resolveBackendCaseId(activeClientId, currentClient?.activeAY || activeAy)
    const fetchKey = `${authSession.access_token}:${activeClientId}:${caseId || ''}`
    if (lastAutoClientFetchRef.current === fetchKey) {
      return
    }
    lastAutoClientFetchRef.current = fetchKey
    setExtractionError(null)
    setReconciliationError(null)
    setTaxError(null)
    setItrSelectionError(null)
    setFilingPackageError(null)
    setBackendReconciliation(null)
    setBackendTaxComparison(null)
    setBackendItrSelection(null)
    setBackendFilingPackage(null)
    fetchClientDocumentsFromBackend(activeClientId, caseId).catch((err) => {
      if (err?.status !== 404) {
        setExtractionError(err?.message || 'Unable to load documents from backend.')
      }
    })
    fetchClientReconciliationAndTax(activeClientId, caseId).catch(() => {})
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [activeClientId])

  const signInBackendSession = async ({ username, credential }) => {
    setAuthError(null)
    let session
    try {
      session = await apiClient.loginWithPassword({ email: username, password: credential })
    } catch (loginErr) {
      // Fall back to legacy /api/auth/session only if /login endpoint is absent (404/405)
      if (loginErr?.status === 404 || loginErr?.status === 405) {
        session = await apiClient.authenticateSession({ username, credential })
      } else {
        throw loginErr
      }
    }
    setAuthSession(session)
    addAuditLog(
      'BACKEND_SESSION_AUTHENTICATED',
      `Authenticated backend session for ${session.actor_name} (${session.role}).`,
      activeClient?.name,
      activeClient?.pan,
      'Security'
    )
    if (session.role !== 'CLIENT') {
      // Hydrate workspace asynchronously so sign-in modal & route transition complete immediately
      syncBackendWorkspace(session, { force: true }).catch(() => {})
    }
    return session
  }

  const registerFirmAccount = async (payload) => {
    setAuthError(null)
    const session = await apiClient.registerFirm(payload)
    setAuthSession(session)
    setClients([])
    setTaxCases([])
    setDocuments([])
    setActiveClientId('')
    syncBackendWorkspace(session, { force: true }).catch(() => {})
    return session
  }

  const acceptClientInvite = async (payload) => {
    setAuthError(null)
    const session = await apiClient.acceptInvitation(payload)
    setAuthSession(session)
    return session
  }

  const refreshFirmState = async () => {
    if (!apiClient.getAccessToken() || authSession?.role === 'CLIENT') return
    const [fp, fu, fc] = await Promise.all([
      apiClient.getFirmProfile().catch(() => null),
      apiClient.listFirmUsers().catch(() => []),
      apiClient.listFirmCases().catch(() => []),
    ])
    if (fp) setFirmProfile(fp)
    if (Array.isArray(fu)) setFirmUsers(fu)
    if (Array.isArray(fc)) setFirmCases(fc)
  }

  const addFirmStaffMember = async (payload) => {
    const created = await apiClient.createFirmUser(payload)
    await refreshFirmState()
    return created
  }

  const updateFirmStaffMember = async (userId, payload) => {
    const updated = await apiClient.updateFirmUser(userId, payload)
    await refreshFirmState()
    return updated
  }

  const removeFirmStaffMember = async (userId) => {
    const res = await apiClient.deleteFirmUser(userId)
    await refreshFirmState()
    return res
  }

  const assignStaffToTaxCase = async (caseId, staffUserId) => {
    const res = await apiClient.assignCaseStaff(caseId, staffUserId)
    await refreshFirmState()
    return res
  }

  const inviteClientPortal = async (clientId, opts = {}) => {
    return apiClient.inviteClientToPortal(clientId, opts)
  }

  const connectWithBearerToken = async (rawToken) => {
    setAuthError(null)
    const trimmed = (rawToken || '').trim()
    if (!trimmed) {
      throw new ApiError(400, 'Please provide a valid Bearer token.')
    }
    const candidateSession = {
      access_token: trimmed,
      token_type: 'bearer',
      actor_id: 'external-token-session',
      actor_name: 'Bearer Token Session',
      role: 'SERVER_ENFORCED',
      assigned_client_ids: [],
      allowed_case_ids: [],
      is_prototype_auth: false,
    }
    apiClient.setSession(candidateSession)
    try {
      const me = await apiClient.getAuthMe().catch(() => null)
      const resolvedSession = me
        ? {
            ...candidateSession,
            actor_id: me.actor_id,
            actor_name: me.actor_name,
            role: me.role,
            firm_id: me.firm_id,
            firm_name: me.firm_name,
            linked_client_id: me.linked_client_id,
            assigned_client_ids: me.assigned_client_ids || [],
            allowed_case_ids: me.allowed_case_ids || [],
          }
        : candidateSession
      apiClient.setSession(resolvedSession)
      setAuthSession(resolvedSession)
      if (resolvedSession.role !== 'CLIENT') {
        await syncBackendWorkspace(resolvedSession)
      }
      return resolvedSession
    } catch (err) {
      apiClient.clearSession()
      setAuthSession(null)
      throw err
    }
  }

  const signOutBackendSession = () => {
    syncInFlightRef.current = { key: null, promise: null }
    lastSyncedKeyRef.current = null
    lastAutoClientFetchRef.current = null
    apiClient.logoutSession().catch(() => {})
    apiClient.clearSession()
    setAuthSession(null)
    setAuthError(null)
    setExtractionError(null)
    setBackendReconciliation(null)
    setBackendTaxComparison(null)
    setReconciliationError(null)
    setTaxError(null)
    setBackendItrSelection(null)
    setBackendFilingPackage(null)
    setFirmProfile(null)
    setFirmUsers([])
    setFirmCases([])
    setOperationsQueue(null)
    // Switch workspace cleanly to isolated CA_Bharat_AI_Demo_Data preview after logout
    setClients(CA_BHARAT_DEMO_CLIENTS)
    setTaxCases(buildDemoTaxCases())
    setDocuments([])
    setActiveClientId(CA_BHARAT_DEMO_CLIENTS[0]?.id || '')
    setDemoManifest({ dataset_root: 'CA_Bharat_AI_Demo_Data', files: CA_BHARAT_DEMO_MANIFEST_FILES })
    setInvestorDemoMode(true)
    try {
      sessionStorage.setItem('ca_bharat_investor_demo_v1', '1')
    } catch {
      // ignore storage errors
    }
  }

  const _syncDiscrepancyState = (clientId, mappedMatrix) => {
    if (!mappedMatrix) return
    const openCnt = Number(mappedMatrix.totalDiscrepancies || 0)
    const rows = Array.isArray(mappedMatrix.rows) ? mappedMatrix.rows : []
    setClients((prev) =>
      prev.map((c) => (c.id === clientId ? { ...c, discrepancyCount: openCnt } : c))
    )
    setTaxCases((prev) =>
      prev.map((tc) =>
        tc.clientId === clientId ? { ...tc, reconciliationItems: rows } : tc
      )
    )
  }

  const runClientReconciliation = async (
    clientId = activeClientId,
    caseId = activeClient?.activeCaseId || activeTaxCase?.caseId || resolveBackendCaseId(activeClientId, activeClient?.activeAY || activeAy),
    assessmentYear = String(activeClient?.activeAY || activeAy || '2026-27').replace(/^AY\s*/i, '')
  ) => {
    setIsLoadingReconciliation(true)
    setReconciliationError(null)
    try {
      const rawMatrix = await apiClient.runBackendReconciliation(clientId, {
        caseId,
        assessmentYear,
      })
      const mappedMatrix = mapBackendReconciliationToUi(rawMatrix)
      setBackendReconciliation(mappedMatrix)
      _syncDiscrepancyState(clientId, mappedMatrix)
      const [rawTax, rawItr] = await Promise.all([
        apiClient.runBackendTaxCalculation(clientId, { caseId, assessmentYear }).catch(() => null),
        apiClient.getITRSelection(clientId, caseId).catch(() => null),
      ])
      if (rawTax) setBackendTaxComparison(mapBackendTaxComparisonToUi(rawTax))
      if (rawItr) setBackendItrSelection(mapBackendITRSelectionToUi(rawItr))
      refreshClientArtifacts(clientId, caseId)
      refreshOperationsQueue()
      addAuditLog(
        '3WAY_RECONCILIATION_EXECUTED',
        `Executed backend 3-way reconciliation for ${clientId}: ${mappedMatrix.totalDiscrepancies} discrepancy(ies).`,
        activeClient?.name,
        activeClient?.pan,
        'Reconciliation'
      )
      return mappedMatrix
    } catch (err) {
      setReconciliationError(err?.message || 'Reconciliation failed.')
      throw err
    } finally {
      setIsLoadingReconciliation(false)
    }
  }

  const resolveReconciliationIssue = async (
    clientId,
    rowId,
    {
      action,
      caNotes,
      resolvedValue = null,
      caseId = activeClient?.activeCaseId || activeTaxCase?.caseId || resolveBackendCaseId(activeClientId, activeClient?.activeAY || activeAy),
    }
  ) => {
    setReconciliationError(null)
    try {
      const rawMatrix = await apiClient.resolveBackendReconciliationRow(clientId, rowId, {
        action,
        caNotes,
        resolvedValue,
        caseId,
      })
      const mappedMatrix = mapBackendReconciliationToUi(rawMatrix)
      setBackendReconciliation(mappedMatrix)
      _syncDiscrepancyState(clientId, mappedMatrix)
      const ayClean = String(activeClient?.activeAY || activeAy || '2026-27').replace(/^AY\s*/i, '')
      const rawTax = await apiClient
        .runBackendTaxCalculation(clientId, { caseId, assessmentYear: ayClean })
        .catch(() => null)
      if (rawTax) setBackendTaxComparison(mapBackendTaxComparisonToUi(rawTax))
      refreshClientArtifacts(clientId, caseId)
      refreshOperationsQueue()
      addAuditLog(
        'DISCREPANCY_RESOLVED',
        `Resolved reconciliation row ${rowId} (${action}). Notes: ${caNotes}`,
        activeClient?.name,
        activeClient?.pan,
        'Reconciliation'
      )
      return mappedMatrix
    } catch (err) {
      setReconciliationError(err?.message || 'Failed to resolve reconciliation item.')
      throw err
    }
  }

  const computeClientTax = async (
    clientId = activeClientId,
    caseId = activeClient?.activeCaseId || activeTaxCase?.caseId || resolveBackendCaseId(activeClientId, activeClient?.activeAY || activeAy),
    assessmentYear = String(activeClient?.activeAY || activeAy || '2026-27').replace(/^AY\s*/i, '')
  ) => {
    setIsComputingTax(true)
    setTaxError(null)
    try {
      const rawTax = await apiClient.runBackendTaxCalculation(clientId, {
        caseId,
        assessmentYear,
      })
      const mapped = mapBackendTaxComparisonToUi(rawTax)
      setBackendTaxComparison(mapped)
      refreshOperationsQueue()
      return mapped
    } catch (err) {
      setTaxError(err?.message || 'Tax computation failed.')
      throw err
    } finally {
      setIsComputingTax(false)
    }
  }

  const approveClientTaxBackend = async (
    clientId = activeClientId,
    {
      caseId = activeClient?.activeCaseId || activeTaxCase?.caseId || resolveBackendCaseId(activeClientId, activeClient?.activeAY || activeAy),
      caNotes,
      chosenRegime = 'NEW_REGIME_115BAC',
    }
  ) => {
    setTaxError(null)
    const res = await apiClient.submitBackendCaSignOff(clientId, {
      caseId,
      caNotes,
      chosenRegime,
    })
    await fetchClientReconciliationAndTax(clientId, caseId)
    addAuditLog(
      'CA_STATUTORY_SIGN_OFF',
      `Approved ITR return under ${chosenRegime}. Verification hash: ${res.verification_hash}`,
      activeClient?.name,
      activeClient?.pan,
      'CA Sign-Off'
    )
    return res
  }

  const confirmClientITRSelection = async (
    clientId = activeClientId,
    {
      caseId = activeTaxCase?.caseId || resolveBackendCaseId(activeClientId, activeAy),
      confirmedForm,
      caNotes = '',
    }
  ) => {
    setItrSelectionError(null)
    const raw = await apiClient.confirmITRSelection(clientId, {
      caseId,
      confirmedForm,
      caNotes,
    })
    const mapped = mapBackendITRSelectionToUi(raw)
    setBackendItrSelection(mapped)
    // Update local client selected ITR if needed
    setClients((prev) =>
      prev.map((c) => (c.id === clientId ? { ...c, itrFormType: confirmedForm, selectedItrForm: confirmedForm } : c))
    )
    addAuditLog(
      'ITR_SELECTION_CONFIRMED',
      `CA confirmed ITR Form: ${confirmedForm}. Notes: ${caNotes || 'Confirmed by CA'}`,
      activeClient?.name,
      activeClient?.pan,
      'ITR Selection'
    )
    return mapped
  }

  const returnClientTaxForCorrection = async (
    clientId = activeClientId,
    {
      caseId = activeTaxCase?.caseId || resolveBackendCaseId(activeClientId, activeAy),
      reason,
    }
  ) => {
    setTaxError(null)
    const res = await apiClient.returnTaxComputationForCorrection(clientId, {
      caseId,
      reason,
    })
    await fetchClientReconciliationAndTax(clientId, caseId)
    addAuditLog(
      'TAX_COMPUTATION_RETURNED',
      `CA returned computation for correction: ${reason}`,
      activeClient?.name,
      activeClient?.pan,
      'CA Review'
    )
    return res
  }

  const rejectClientTaxComputation = async (
    clientId = activeClientId,
    {
      caseId = activeTaxCase?.caseId || resolveBackendCaseId(activeClientId, activeAy),
      reason,
    }
  ) => {
    setTaxError(null)
    const res = await apiClient.rejectTaxComputation(clientId, {
      caseId,
      reason,
    })
    await fetchClientReconciliationAndTax(clientId, caseId)
    addAuditLog(
      'TAX_COMPUTATION_REJECTED',
      `CA rejected tax computation: ${reason}`,
      activeClient?.name,
      activeClient?.pan,
      'CA Review'
    )
    return res
  }

  const fetchClientFilingPackage = async (
    clientId = activeClientId,
    caseId = activeTaxCase?.caseId || resolveBackendCaseId(activeClientId, activeAy)
  ) => {
    setIsLoadingFilingPackage(true)
    setFilingPackageError(null)
    try {
      const raw = await apiClient.getFilingPackage(clientId, caseId)
      const mapped = mapBackendFilingPackageToUi(raw)
      setBackendFilingPackage(mapped)
      return mapped
    } catch (err) {
      setFilingPackageError(err?.message || 'Failed to generate filing package.')
      throw err
    } finally {
      setIsLoadingFilingPackage(false)
    }
  }

  const downloadClientFilingJson = async (clientId = activeClientId) => {
    const raw = await apiClient.downloadFilingPackageJson(clientId)
    const blob = new Blob([JSON.stringify(raw, null, 2)], { type: 'application/json' })
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = `ITR_Filing_Package_${activeClient?.pan || clientId}_AY2025-26.json`
    document.body.appendChild(a)
    a.click()
    document.body.removeChild(a)
    URL.revokeObjectURL(url)
    return raw
  }

  const extractClientDocuments = async (
    clientId = activeClientId,
    caseId = activeClient?.activeCaseId || activeTaxCase?.caseId || resolveBackendCaseId(activeClientId, activeClient?.activeAY || activeAy)
  ) => {
    setExtractionError(null)
    setIsSimulatingExtraction(true)
    try {
      if (!apiClient.getAccessToken()) {
        const updated = documents
          .filter((d) => d.clientId === clientId)
          .map((d) => ({ ...d, processingStatus: 'PARSED', validationStatus: 'VALIDATED' }))
        setDocuments((prev) => [
          ...prev.filter((d) => d.clientId !== clientId),
          ...updated,
        ])
        return updated
      }
      const extractedRawDocs = await apiClient.extractAllDocuments({
        clientId,
        caseId,
      })
      const mapped = (Array.isArray(extractedRawDocs) ? extractedRawDocs : []).map(
        mapBackendDocumentToUi
      )
      setDocuments((prev) => [
        ...prev.filter((d) => d.clientId !== clientId),
        ...mapped,
      ])
      addAuditLog(
        'BACKEND_EXTRACTION_EXECUTED',
        `Executed deterministic PDF extraction for ${mapped.length} document(s) in client ${clientId}.`,
        activeClient?.name,
        activeClient?.pan,
        'Extraction'
      )
      const ayClean = String(activeClient?.activeAY || activeAy || '2026-27').replace(/^AY\s*/i, '')
      await runClientReconciliation(clientId, caseId, ayClean).catch(() => {})
      return mapped
    } catch (err) {
      setExtractionError(err?.message || 'Document extraction failed.')
      throw err
    } finally {
      setIsSimulatingExtraction(false)
    }
  }

  const extractSingleDocument = async (
    docId,
    caseId = activeClient?.activeCaseId || activeTaxCase?.caseId || resolveBackendCaseId(activeClientId, activeClient?.activeAY || activeAy)
  ) => {
    setExtractionError(null)
    setIsSimulatingExtraction(true)
    try {
      const updatedRaw = await apiClient.extractDocumentById(docId, caseId)
      const mapped = mapBackendDocumentToUi(updatedRaw)
      setDocuments((prev) => prev.map((d) => (d.id === docId ? mapped : d)))
      addAuditLog(
        'DOCUMENT_EXTRACTED',
        `Ran extraction on ${mapped.name} (${mapped.extractionEngine || 'PARSER'}).`,
        activeClient?.name,
        activeClient?.pan,
        'Extraction'
      )
      if (mapped.clientId) {
        const ayClean = String(activeClient?.activeAY || activeAy || '2026-27').replace(/^AY\s*/i, '')
        await runClientReconciliation(mapped.clientId, caseId, ayClean).catch(() => {})
      }
      return mapped
    } catch (err) {
      setExtractionError(err?.message || 'Extraction failed for document.')
      throw err
    } finally {
      setIsSimulatingExtraction(false)
    }
  }

  const correctDocumentField = async (
    docId,
    fieldKey,
    {
      correctedValue,
      correctionReason,
      caseId = activeTaxCase?.caseId || resolveBackendCaseId(activeClientId, activeAy),
    }
  ) => {
    setExtractionError(null)
    try {
      const updatedRaw = await apiClient.correctDocumentField(docId, fieldKey, {
        correctedValue,
        correctionReason,
        caseId,
      })
      const mapped = mapBackendDocumentToUi(updatedRaw)
      setDocuments((prev) => prev.map((d) => (d.id === docId ? mapped : d)))
      addAuditLog(
        'CA_FIELD_CORRECTED',
        `Corrected field '${fieldKey}' on ${mapped.name}. Reason: ${correctionReason}`,
        activeClient?.name,
        activeClient?.pan,
        'CA Review'
      )
      if (mapped.clientId) {
        const ayClean = String(activeAy || '2025-26').replace(/^AY\s*/i, '')
        await runClientReconciliation(mapped.clientId, caseId, ayClean).catch(() => {})
      }
      return mapped
    } catch (err) {
      setExtractionError(err?.message || 'Field correction failed.')
      throw err
    }
  }

  const verifyDocumentField = async (
    docId,
    fieldKey,
    { caseId = activeTaxCase?.caseId || resolveBackendCaseId(activeClientId, activeAy) } = {}
  ) => {
    setExtractionError(null)
    try {
      const updatedRaw = await apiClient.verifyDocumentField(docId, fieldKey, { caseId })
      const mapped = mapBackendDocumentToUi(updatedRaw)
      setDocuments((prev) => prev.map((d) => (d.id === docId ? mapped : d)))
      addAuditLog(
        'CA_FIELD_VERIFIED',
        `Verified extracted field '${fieldKey}' on ${mapped.name}.`,
        activeClient?.name,
        activeClient?.pan,
        'CA Review'
      )
      if (mapped.clientId) {
        await fetchClientReconciliationAndTax(mapped.clientId, caseId).catch(() => {})
      }
      return mapped
    } catch (err) {
      setExtractionError(err?.message || 'Field verification failed.')
      throw err
    }
  }

  // Record Report Generated
  const recordReportGenerated = (caseId = activeTaxCase?.caseId) => {
    const targetCaseId = caseId || activeTaxCase?.caseId || activeTaxCase?.id
    setTaxCases((prev) =>
      prev.map((tc) => {
        if (tc.caseId === targetCaseId || tc.id === targetCaseId || tc.clientId === activeClientId) {
          return {
            ...tc,
            reportGenerated: true,
            status: tc.approval?.isApproved ? 'Report Generated' : tc.status,
          }
        }
        return tc
      })
    )

    setClients((prev) =>
      prev.map((c) => {
        if (c.id !== activeClientId) return c
        return {
          ...c,
          reportGenerated: true,
          status: c.status === 'CA Approved' ? 'Report Generated' : c.status,
        }
      })
    )

    addAuditLog(
      'REPORT_GENERATED',
      `Generated and exported 2-Page Visual Financial Eye-Opener report / Filing Pack for ${activeClient?.name} (${activeClient?.pan}).`,
      activeClient?.name,
      activeClient?.pan,
      'Report'
    )
  }

  // Reject / Request Clarification
  const requestCorrection = (caseId, reason) => {
    setTaxCases((prev) =>
      prev.map((tc) => {
        if (tc.caseId !== caseId) return tc
        return {
          ...tc,
          status: 'Discrepancies Found',
          approval: {
            ...tc.approval,
            rejectionReason: reason,
          },
        }
      })
    )
    setClients((prev) =>
      prev.map((c) => (c.id === activeClientId ? { ...c, status: 'Discrepancies Found' } : c))
    )
    addAuditLog('CORRECTION_REQUESTED', `Requested client clarification: ${reason}`, activeClient?.name, activeClient?.pan, 'Review')
  }

  // Sample Demo Sandbox Actions (backed by CA_Bharat_AI_Demo_Data)
  const toggleInvestorDemoMode = async (enabled = !investorDemoMode) => {
    setDemoError(null)
    const next = Boolean(enabled)
    setInvestorDemoMode(next)
    try {
      sessionStorage.setItem('ca_bharat_investor_demo_v1', next ? '1' : '0')
    } catch {
      // ignore storage errors
    }
    if (!apiClient.getAccessToken()) {
      if (next) {
        setClients(CA_BHARAT_DEMO_CLIENTS)
        setTaxCases(buildDemoTaxCases())
        setDocuments([])
        setActiveClientId(CA_BHARAT_DEMO_CLIENTS[0]?.id || '')
        setDemoManifest({ dataset_root: 'CA_Bharat_AI_Demo_Data', files: CA_BHARAT_DEMO_MANIFEST_FILES })
      } else {
        setClients(INITIAL_CLIENTS)
        setTaxCases(INITIAL_TAX_CASES)
        setDocuments(INITIAL_DOCUMENTS)
        setActiveClientId(INITIAL_CLIENTS[0]?.id || '')
      }
      return
    }
    try {
      await syncBackendWorkspace(null, { demoMode: next })
    } catch (err) {
      setDemoError(err?.message || 'Unable to switch sample cases view.')
    }
  }

  const bootstrapInvestorDemo = async (caseKey = null) => {
    if (!apiClient.getAccessToken()) {
      setDemoError(null)
      setInvestorDemoMode(true)
      try {
        sessionStorage.setItem('ca_bharat_investor_demo_v1', '1')
      } catch {
        // ignore storage errors
      }
      setClients(CA_BHARAT_DEMO_CLIENTS)
      setTaxCases(buildDemoTaxCases())
      setDocuments([])
      setDemoManifest({ dataset_root: 'CA_Bharat_AI_Demo_Data', files: CA_BHARAT_DEMO_MANIFEST_FILES })
      const target = caseKey
        ? CA_BHARAT_DEMO_CLIENTS.find((c) => c.syntheticCaseKey === caseKey)
        : CA_BHARAT_DEMO_CLIENTS[0]
      if (target?.id) setActiveClientId(target.id)
      return CA_BHARAT_DEMO_CLIENTS
    }
    setIsBootstrappingDemo(true)
    setDemoError(null)
    try {
      const res = await apiClient.bootstrapDemoClients(caseKey)
      setInvestorDemoMode(true)
      try {
        sessionStorage.setItem('ca_bharat_investor_demo_v1', '1')
      } catch {
        // ignore storage errors
      }
      const m = await apiClient.getDemoManifest().catch(() => null)
      if (m) setDemoManifest(m)
      await syncBackendWorkspace(null, { demoMode: true })
      return res
    } catch (err) {
      setDemoError(err?.message || 'Failed to load sample client cases.')
      return null
    } finally {
      setIsBootstrappingDemo(false)
    }
  }

  const resetInvestorDemo = async (caseKey = null) => {
    if (!apiClient.getAccessToken()) {
      setDemoError(null)
      setInvestorDemoMode(true)
      setClients(CA_BHARAT_DEMO_CLIENTS)
      setTaxCases(buildDemoTaxCases())
      setDemoManifest({ dataset_root: 'CA_Bharat_AI_Demo_Data', files: CA_BHARAT_DEMO_MANIFEST_FILES })
      if (caseKey) {
        const target = CA_BHARAT_DEMO_CLIENTS.find((c) => c.syntheticCaseKey === caseKey)
        if (target?.id) {
          setDocuments((prev) => prev.filter((d) => d.clientId !== target.id))
          setActiveClientId(target.id)
        }
      } else {
        setDocuments([])
        setActiveClientId(CA_BHARAT_DEMO_CLIENTS[0]?.id || '')
      }
      setBackendReconciliation(null)
      setBackendTaxComparison(null)
      setBackendItrSelection(null)
      setBackendFilingPackage(null)
      return CA_BHARAT_DEMO_CLIENTS
    }
    setIsBootstrappingDemo(true)
    setDemoError(null)
    try {
      const res = await apiClient.resetDemoClients(caseKey)
      if (caseKey) {
        const targetClient = clients.find((c) => c.syntheticCaseKey === caseKey)
        if (targetClient?.id) {
          setDocuments((prev) => prev.filter((d) => d.clientId !== targetClient.id))
          if (activeClientId === targetClient.id) {
            setBackendReconciliation(null)
            setBackendTaxComparison(null)
            setBackendItrSelection(null)
            setBackendFilingPackage(null)
          }
        }
      } else {
        setDocuments((prev) => prev.filter((d) => !String(d.clientPan || '').startsWith('DEMO-')))
        setBackendReconciliation(null)
        setBackendTaxComparison(null)
        setBackendItrSelection(null)
        setBackendFilingPackage(null)
      }
      if (investorDemoMode || caseKey) {
        await syncBackendWorkspace(null, { demoMode: true })
      }
      return res
    } catch (err) {
      setDemoError(err?.message || 'Failed to reset sample cases.')
      return null
    } finally {
      setIsBootstrappingDemo(false)
    }
  }

  const refreshOperationsQueue = async (demoOverride = null) => {
    if (!apiClient.getAccessToken() || authSession?.role === 'CLIENT') return null
    try {
      const useDemo = typeof demoOverride === 'boolean' ? demoOverride : investorDemoMode
      const oq = await apiClient.getOperationsQueue(useDemo)
      if (oq) setOperationsQueue(oq)
      return oq
    } catch {
      return null
    }
  }

  const loadDemoSampleFileToCase = async (relativePath, category = 'OTHER_PROOF', targetClient = activeClient) => {
    if (!targetClient?.id) return null
    const caseId =
      targetClient.activeCaseId ||
      taxCases.find((tc) => tc.clientId === targetClient.id)?.caseId ||
      resolveBackendCaseId(targetClient.id, targetClient.activeAY)
    if (!apiClient.getAccessToken()) {
      const fname = String(relativePath || '').split('/').pop() || 'sample_document.pdf'
      const previewDoc = {
        id: `demo-doc-${targetClient.id}-${fname}-${Date.now()}`,
        clientId: targetClient.id,
        caseId,
        clientPan: targetClient.pan,
        name: fname,
        filename: fname,
        category,
        assessmentYear: targetClient.activeAY || 'AY 2026-27',
        uploadDate: new Date().toISOString(),
        processingStatus: 'UPLOADED',
        validationStatus: 'PENDING',
        sourcePath: relativePath,
      }
      addDocument(previewDoc)
      return previewDoc
    }
    const fileObj = await apiClient.downloadDemoSampleFile(relativePath)
    const uploaded = await apiClient.uploadDocumentVault({
      file: fileObj,
      clientId: targetClient.id,
      caseId,
      category,
      assessmentYear: targetClient.activeAY || 'AY 2026-27',
    })
    addDocument(uploaded)
    await fetchClientDocumentsFromBackend(targetClient.id, caseId)
    refreshOperationsQueue()
    return uploaded
  }

  // Reset to initial clean state
  const resetAllDataToDemo = () => {
    clearDemoStorage()
    setClients(INITIAL_CLIENTS)
    setDocuments(INITIAL_DOCUMENTS)
    setTaxCases(INITIAL_TAX_CASES)
    setConsents(INITIAL_CONSENTS)
    setTeam(INITIAL_TEAM)
    setAuditLogs(INITIAL_AUDIT_LOGS)
    setNotifications(INITIAL_NOTIFICATIONS)
    setActiveAy('AY 2026-27')
    setActiveClientId('')
    addAuditLog('SYSTEM_RESET', 'Demo state reset to clean initial configuration.')
  }

  return (
    <AppContext.Provider
      value={{
        authSession,
        authError,
        isSyncingBackend,
        extractionError,
        clearAuthError,
        clearExtractionError,
        signInBackendSession,
        registerFirmAccount,
        acceptClientInvite,
        refreshFirmState,
        addFirmStaffMember,
        updateFirmStaffMember,
        removeFirmStaffMember,
        assignStaffToTaxCase,
        inviteClientPortal,
        connectWithBearerToken,
        signOutBackendSession,
        syncBackendWorkspace,
        fetchClientDocumentsFromBackend,
        extractClientDocuments,
        extractSingleDocument,
        correctDocumentField,
        verifyDocumentField,
        backendReconciliation,
        backendTaxComparison,
        isLoadingReconciliation,
        reconciliationError,
        isComputingTax,
        taxError,
        clearReconciliationError,
        fetchClientReconciliationAndTax,
        runClientReconciliation,
        resolveReconciliationIssue,
        computeClientTax,
        approveClientTaxBackend,
        backendItrSelection,
        isLoadingItrSelection,
        itrSelectionError,
        confirmClientITRSelection,
        backendFilingPackage,
        isLoadingFilingPackage,
        filingPackageError,
        clientArtifacts,
        backendInsightsSummary,
        refreshClientArtifacts,
        fetchClientFilingPackage,
        downloadClientFilingJson,
        returnClientTaxForCorrection,
        rejectClientTaxComputation,
        clients,
        setClients,
        activeClient,
        activeClientId,
        setActiveClientId,
        addClient,
        updateClientIntake,
        deleteClient,
        archiveClient,
        restoreClient,
        showArchivedClients,
        setShowArchivedClients,
        clearAllClients,
        seedStatutoryTaxpayers,
        updateClient,
        ensureClientSynced,
        grantConsent,
        documents,
        activeClientDocs,
        addDocument,
        updateDocumentReviewStatus,
        deleteDocument,
        requestMissingDocuments,
        isSimulatingExtraction,
        runSimulatedExtraction,
        taxCases,
        activeTaxCase,
        acceptDiscrepancy,
        approveTaxCase,
        requestCorrection,
        recordReportGenerated,
        consents,
        team,
        firmProfile,
        firmUsers,
        firmCases,
        operationsQueue,
        refreshOperationsQueue,
        isGuidedDemoOpen,
        setIsGuidedDemoOpen,
        firmDetails: firmProfile
          ? {
              ...FIRM_DETAILS,
              firmName: firmProfile.name || FIRM_DETAILS.firmName,
              registrationNo:
                firmProfile.icai_frn ||
                (firmProfile.id === 'firm-sharma-01' ? FIRM_DETAILS.registrationNo : 'CA Practice Firm'),
              headOffice: firmProfile.head_office_address || FIRM_DETAILS.headOffice,
            }
          : FIRM_DETAILS,
        isPartner: !authSession?.role || authSession?.role === 'CA_PARTNER',
        isStaff: authSession?.role === 'CA_STAFF',
        isClientUser: authSession?.role === 'CLIENT',
        auditLogs,
        addAuditLog,
        notifications,
        setNotifications,
        activeAy,
        setActiveAy,
        globalSearch,
        setGlobalSearch,
        resetAllDataToDemo,
        investorDemoMode,
        demoManifest,
        isBootstrappingDemo,
        demoError,
        toggleInvestorDemoMode,
        bootstrapInvestorDemo,
        resetInvestorDemo,
        loadDemoSampleFileToCase,
        activeWorkflowStage,
        activeWorkflowMeta,
        activeDocBreakdown,
        getWorkflowStageForClient,
        language,
        setLanguage,
        t,
      }}
    >
      {children}
    </AppContext.Provider>
  )
}

export function useApp() {
  const context = useContext(AppContext)
  if (!context) {
    throw new Error('useApp must be used within an AppProvider')
  }
  return context
}
