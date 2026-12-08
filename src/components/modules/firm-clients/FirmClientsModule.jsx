import React, { useState, useEffect } from 'react'
import { useSearchParams, Link, useNavigate } from 'react-router-dom'
import {
  Users,
  UserPlus,
  ShieldCheck,
  Search,
  Building,
  CheckCircle2,
  Clock,
  Mail,
  Phone,
  Edit2,
  Copy,
  Check,
  Trash2,
  Sparkles,
  RefreshCw,
  AlertCircle,
  Info,
  Upload,
  Download,
  Database,
  Activity,
  Briefcase,
  Store,
  Building2,
  GraduationCap,
  Laptop,
  Layers,
  ArrowRight,
  MoreHorizontal,
} from 'lucide-react'
import { useApp } from '../../../context/AppContext'
import apiClient from '../../../services/apiClient'
import { formatDate } from '../../../utils/formatters'
import { WORKFLOW_STATUS_META } from '../../../utils/workflowHelper'
import Badge from '../../common/Badge'
import Modal from '../../common/Modal'
import {
  ENTITY_GROUPS,
  STATUTORY_TAXPAYER_CATEGORIES,
  LEGAL_TAXPAYER_ENTITIES,
  INDIVIDUAL_OCCUPATION_PROFILES,
  RESIDENTIAL_STATUS_OPTIONS,
  REQUESTED_SERVICES,
  computeRecommendedItr,
  getCategoryDetails,
  getRecommendedItr,
  getExpectedPan4thChar,
  validatePanStructure,
} from '../../../data/statutoryTaxpayerTypes'
import ClientTaxDiscoveryWorkspace from './ClientTaxDiscoveryWorkspace'

export default function FirmClientsModule() {
  const navigate = useNavigate()
  const {
    clients,
    activeClient,
    setActiveClientId,
    addClient,
    deleteClient,
    archiveClient,
    restoreClient,
    showArchivedClients,
    setShowArchivedClients,
    syncBackendWorkspace,
    clearAllClients,
    updateClient,
    grantConsent,
    getWorkflowStageForClient,
    team,
    consents,
    firmDetails,
    authSession,
    isPartner,
    firmUsers,
    firmCases,
    addFirmStaffMember,
    updateFirmStaffMember,
    removeFirmStaffMember,
    assignStaffToTaxCase,
    inviteClientPortal,
    investorDemoMode,
    isBootstrappingDemo,
    demoError,
    toggleInvestorDemoMode,
    bootstrapInvestorDemo,
    resetInvestorDemo,
    setIsGuidedDemoOpen,
    operationsQueue,
    t,
  } = useApp()

  const [activeTab, setActiveTab] = useState('CLIENTS') // 'CLIENTS', 'TEAM', 'CONSENT'
  const [searchQuery, setSearchQuery] = useState('')
  const [categoryFilter, setCategoryFilter] = useState('ALL')
  const [tierFilter, setTierFilter] = useState('ALL')
  
  // Modals state
  const [isAddClientOpen, setIsAddClientOpen] = useState(false)
  const [isEditClientOpen, setIsEditClientOpen] = useState(false)
  const [isClientDetailsOpen, setIsClientDetailsOpen] = useState(false)
  const [isTaxDiscoveryOpen, setIsTaxDiscoveryOpen] = useState(false)
  const [selectedClientForView, setSelectedClientForView] = useState(null)
  const [selectedClientForDiscovery, setSelectedClientForDiscovery] = useState(null)
  const [isAddTeamMemberOpen, setIsAddTeamMemberOpen] = useState(false)
  const [copiedConsentId, setCopiedConsentId] = useState(null)
  const [onboardError, setOnboardError] = useState(null)
  const [isOnboardingSubmit, setIsOnboardingSubmit] = useState(false)
  const [searchParams, setSearchParams] = useSearchParams()

  // Phase 1: Real Firm Staff, Assignment & Client Portal Invite state
  const [staffForm, setStaffForm] = useState({
    full_name: '',
    email: '',
    password: '',
    role: 'CA_STAFF',
  })
  const [staffFormError, setStaffFormError] = useState(null)
  const [isCreatingStaff, setIsCreatingStaff] = useState(false)
  const [editingStaffMember, setEditingStaffMember] = useState(null)
  const [editStaffForm, setEditStaffForm] = useState({ full_name: '', role: 'CA_STAFF', is_active: true, phone: '', icai_membership_no: '' })
  const [editStaffError, setEditStaffError] = useState(null)
  const [isUpdatingStaff, setIsUpdatingStaff] = useState(false)
  const [staffActionBusyId, setStaffActionBusyId] = useState(null)
  const [staffRosterFeedback, setStaffRosterFeedback] = useState(null)
  const [assigningCaseId, setAssigningCaseId] = useState(null)
  const [assignmentFeedback, setAssignmentFeedback] = useState(null)

  const [inviteModalClient, setInviteModalClient] = useState(null)
  const [inviteEmail, setInviteEmail] = useState('')
  const [inviteResult, setInviteResult] = useState(null)
  const [inviteError, setInviteError] = useState(null)
  const [isSendingInvite, setIsSendingInvite] = useState(false)
  const [copiedInviteLink, setCopiedInviteLink] = useState(false)

  // Phase 4: Practice Operational Queue & Partner Vault Recovery state
  const [opsQueue, setOpsQueue] = useState(null)
  const [storageHealth, setStorageHealth] = useState(null)
  const [integrityReport, setIntegrityReport] = useState(null)
  const [opsLoading, setOpsLoading] = useState(false)
  const [opsError, setOpsError] = useState(null)
  const [backupNotice, setBackupNotice] = useState(null)
  const [isExportingBackup, setIsExportingBackup] = useState(false)
  const [openRowMenuId, setOpenRowMenuId] = useState(null)
  const [purgeModalClient, setPurgeModalClient] = useState(null)
  const [purgeImpact, setPurgeImpact] = useState(null)
  const [purgeConfirmChecked, setPurgeConfirmChecked] = useState(false)
  const [purgeForceFiledChecked, setPurgeForceFiledChecked] = useState(false)
  const [purgeError, setPurgeError] = useState(null)
  const [isPurgingClient, setIsPurgingClient] = useState(false)

  useEffect(() => {
    if (!openRowMenuId) return undefined
    const closeMenu = () => setOpenRowMenuId(null)
    document.addEventListener('click', closeMenu)
    return () => document.removeEventListener('click', closeMenu)
  }, [openRowMenuId])

  const loadOperationsAndStorage = async () => {
    if (!authSession?.access_token) return
    setOpsLoading(true)
    setOpsError(null)
    try {
      const q = await apiClient.getOperationsQueue()
      setOpsQueue(q)
      if (isPartner) {
        const sh = await apiClient.getStorageHealth().catch(() => null)
        setStorageHealth(sh)
      }
    } catch (err) {
      setOpsError(err?.message || 'Unable to load practice operational queue.')
    } finally {
      setOpsLoading(false)
    }
  }

  useEffect(() => {
    if (activeTab === 'OPERATIONS' && authSession?.access_token) {
      loadOperationsAndStorage()
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [activeTab, authSession?.access_token, isPartner])

  const handleVerifyIntegrity = async () => {
    setOpsError(null)
    setBackupNotice(null)
    try {
      const report = await apiClient.verifyFirmStorageIntegrity()
      setIntegrityReport(report)
      setBackupNotice(`Storage integrity check: ${report.verified_ok || 0} artifact(s) verified clean (${report.status}).`)
    } catch (err) {
      setOpsError(err?.message || 'Storage integrity sweep failed.')
    }
  }

  const handleExportBackup = async () => {
    setIsExportingBackup(true)
    setOpsError(null)
    setBackupNotice(null)
    try {
      const res = await apiClient.exportBackupArchive()
      const url = URL.createObjectURL(res.blob)
      const link = document.createElement('a')
      link.href = url
      link.download = res.filename
      link.click()
      URL.revokeObjectURL(url)
      setBackupNotice(
        `Exported recovery backup "${res.filename}" (SHA-256: ${res.sha256 ? res.sha256.slice(0, 16) : 'verified'}...).`
      )
    } catch (err) {
      setOpsError(err?.message || 'Failed to generate recovery backup.')
    } finally {
      setIsExportingBackup(false)
    }
  }

  useEffect(() => {
    if (searchParams.get('action') === 'add' || searchParams.get('action') === 'new') {
      setIsAddClientOpen(true)
      searchParams.delete('action')
      setSearchParams(searchParams, { replace: true })
    }
    const urlTab = (searchParams.get('tab') || '').toUpperCase()
    if (urlTab && ['CLIENTS', 'TEAM', 'CONSENT', 'OPERATIONS'].includes(urlTab)) {
      setActiveTab(urlTab)
    }
  }, [searchParams, setSearchParams])

  // Edit form state
  const [editFormData, setEditFormData] = useState({
    id: '',
    name: '',
    pan: '',
    email: '',
    phone: '',
    category: 'Individual - Salaried',
    employer: '',
    tier: 'Gold',
    address: '',
    status: 'Action Required',
  })

  // New client form state (Compliant with Step 1 Discovery Requirements)
  const [formData, setFormData] = useState({
    name: '',
    pan: '',
    legalType: 'INDIVIDUAL',
    occupationProfile: 'SALARIED',
    residentialStatus: 'RESIDENT',
    dobOrDoi: '',
    isExistingClient: false,
    requestedService: 'REGULAR_ITR',
    assignedPartner: 'CA Rajesh Sharma (Partner)',
    assignedStaff: '',
    email: '',
    phone: '',
    tier: 'Gold',
    employer: '',
    tan: '',
    // HUF conditional fields
    kartaName: '',
    kartaPan: '',
    hufDeedDate: '',
    // Entity conditional fields
    entityRegNo: '',
    registeredOffice: '',
    responsiblePersonName: '',
    responsiblePersonPan: '',
    responsiblePersonDesignation: 'Managing Partner',
    address: '',
    city: 'Mumbai',
    state: 'Maharashtra',
    pincode: '400001',
    assessmentYear: 'AY 2026-27',
    incomeSources: ['salary'],
    gstin: '',
    accountingBasis: 'PRESUMPTIVE_44AD',
    dpdpConsentAccepted: true,
    isSyntheticDemo: false,
  })

  // Real-time PAN format & duplicate PAN validation
  const panUpperInput = String(formData.pan || '').trim().toUpperCase()
  const isValidPanFormat = /^[A-Z]{5}[0-9]{4}[A-Z]{1}$/.test(panUpperInput)
  const duplicateClient = Boolean(panUpperInput && panUpperInput.length === 10)
    ? clients.find((c) => c.pan?.toUpperCase() === panUpperInput)
    : null
  const isDuplicatePan = Boolean(duplicateClient)

  // Filter clients
  const filteredClients = clients.filter((c) => {
    const isArch = Boolean(c.isArchived || c.is_archived)
    if (!showArchivedClients && isArch) return false
    const matchesSearch =
      (c.name || '').toLowerCase().includes(searchQuery.toLowerCase()) ||
      (c.pan || '').toLowerCase().includes(searchQuery.toLowerCase()) ||
      (c.email || '').toLowerCase().includes(searchQuery.toLowerCase()) ||
      (c.phone || '').includes(searchQuery)
    const matchesCategory =
      categoryFilter === 'ALL' || (c.category || '').toLowerCase().includes(categoryFilter.toLowerCase())
    const matchesTier = tierFilter === 'ALL' || c.tier === tierFilter
    return matchesSearch && matchesCategory && matchesTier
  })

  const handleCreateClient = async (e) => {
    e.preventDefault()
    setOnboardError(null)
    if (!formData.name.trim() || !panUpperInput) {
      setOnboardError('Please provide both Taxpayer Full Legal Name and 10-character PAN.')
      return
    }
    if (!isValidPanFormat) {
      setOnboardError(
        `Invalid PAN "${panUpperInput}". Indian PAN must be 10 characters: 5 letters + 4 digits + 1 letter (e.g. ABCPA1092F).`
      )
      return
    }
    if (isDuplicatePan) {
      setOnboardError(`Client with PAN ${panUpperInput} is already registered as "${duplicateClient?.name}". Duplicate intake prevented.`)
      return
    }
    setIsOnboardingSubmit(true)
    try {
      const srcs = new Set(formData.incomeSources || [])
      const tailoredDiscovery = {
        assessment_year: (formData.assessmentYear || 'AY 2026-27').replace(/^AY\s*/i, ''),
        incomeSources: Array.from(srcs),
        accounting_basis: formData.accountingBasis,
        salary: { hasIncome: srcs.has('salary') ? 'YES' : 'NO', employers: [] },
        houseProperty: { hasIncome: srcs.has('house_property') ? 'YES' : 'NO', properties: [] },
        businessProfession: {
          hasIncome: srcs.has('business') || srcs.has('profession') || formData.legalType === 'COMPANY' ? 'YES' : 'NO',
          businessName: formData.employer || '',
          accountingBasis: formData.accountingBasis,
          gstin: formData.gstin || '',
        },
        capitalGains: { hasIncome: srcs.has('capital_gains') ? 'YES' : 'NO' },
        otherSources: { hasIncome: srcs.has('interest') ? 'YES' : 'NO' },
        deductions: {},
      }
      const newlyCreated = await addClient({
        ...formData,
        pan: panUpperInput,
        name: formData.name.trim(),
        intakeDiscovery: tailoredDiscovery,
      })
      setIsAddClientOpen(false)
      setOnboardError(null)
      setFormData({
        name: '',
        pan: '',
        legalType: 'INDIVIDUAL',
        occupationProfile: 'SALARIED',
        residentialStatus: 'RESIDENT',
        dobOrDoi: '',
        isExistingClient: false,
        requestedService: 'REGULAR_ITR',
        assignedPartner: 'CA Rajesh Sharma (Partner)',
        assignedStaff: '',
        email: '',
        phone: '',
        tier: 'Gold',
        employer: '',
        tan: '',
        kartaName: '',
        kartaPan: '',
        hufDeedDate: '',
        entityRegNo: '',
        registeredOffice: '',
        responsiblePersonName: '',
        responsiblePersonPan: '',
        responsiblePersonDesignation: 'Managing Partner',
        address: '',
        city: 'Mumbai',
        state: 'Maharashtra',
        pincode: '400001',
        assessmentYear: 'AY 2026-27',
        incomeSources: ['salary'],
        gstin: '',
        accountingBasis: 'PRESUMPTIVE_44AD',
        dpdpConsentAccepted: true,
        isSyntheticDemo: false,
      })
      setSelectedClientForView(newlyCreated)
      // Prompt CA to proceed directly into Step 2 Tax Discovery
      setSelectedClientForDiscovery(newlyCreated)
      setIsTaxDiscoveryOpen(true)
    } catch (err) {
      setOnboardError(err?.message || 'Unable to onboard taxpayer with backend API.')
    } finally {
      setIsOnboardingSubmit(false)
    }
  }

  const openClientDrawer = (client) => {
    setSelectedClientForView(client)
    setIsClientDetailsOpen(true)
  }

  const openEditModal = (client) => {
    setEditFormData({
      id: client.id,
      name: client.name,
      pan: client.pan,
      email: client.email,
      phone: client.phone,
      category: client.category,
      employer: client.employer,
      tier: client.tier,
      address: client.address,
      status: client.status,
    })
    setIsEditClientOpen(true)
  }

  const handleUpdateClient = async (e) => {
    e.preventDefault()
    const cleanPan = String(editFormData.pan || '').trim().toUpperCase()
    if (!/^[A-Z]{5}[0-9]{4}[A-Z]{1}$/.test(cleanPan)) {
      alert(`Invalid PAN "${cleanPan}". Indian PAN must be 10 characters: 5 letters, 4 digits, 1 letter (e.g. ABCPA1092F).`)
      return
    }
    const updatedPayload = { ...editFormData, pan: cleanPan }
    await updateClient(editFormData.id, updatedPayload)
    setIsEditClientOpen(false)
    if (selectedClientForView && selectedClientForView.id === editFormData.id) {
      setSelectedClientForView({ ...selectedClientForView, ...updatedPayload })
    }
  }

  const copyToClipboard = (text, id) => {
    navigator.clipboard.writeText(text)
    setCopiedConsentId(id)
    setTimeout(() => setCopiedConsentId(null), 2000)
  }

  return (
    <div className="space-y-4 animate-in fade-in duration-150">
      {/* Unified Directory Tabs + Actions Bar (Combined to avoid stacked duplicate header cards) */}
      <div className="bg-white dark:bg-[#1E151B] px-4 sm:px-5 pt-3.5 pb-0 rounded-2xl border border-[#E2E8F0] dark:border-[#382831] shadow-xs flex flex-col lg:flex-row lg:items-center justify-between gap-3">
        <div className="flex items-center gap-2 overflow-x-auto">
          <button
            onClick={() => setActiveTab('CLIENTS')}
            className={`pb-3 px-2.5 text-xs font-semibold border-b-2 transition-colors cursor-pointer flex items-center gap-2 whitespace-nowrap ${
              activeTab === 'CLIENTS'
                ? 'border-[#2563EB] text-[#10243E] dark:border-[#A78BFA] dark:text-[#FAF5F0]'
                : 'border-transparent text-[#64748B] hover:text-[#10243E] dark:text-[#C8B8C1] dark:hover:text-[#FAF5F0]'
            }`}
          >
            <Users className="w-4 h-4" />
            <span>{t('tab_taxpayer_directory')} ({clients.length})</span>
          </button>

          <button
            onClick={() => setActiveTab('TEAM')}
            className={`pb-3 px-2.5 text-xs font-semibold border-b-2 transition-colors cursor-pointer flex items-center gap-2 whitespace-nowrap ${
              activeTab === 'TEAM'
                ? 'border-[#2563EB] text-[#10243E] dark:border-[#A78BFA] dark:text-[#FAF5F0]'
                : 'border-transparent text-[#64748B] hover:text-[#10243E] dark:text-[#C8B8C1] dark:hover:text-[#FAF5F0]'
            }`}
          >
            <Building className="w-4 h-4" />
            <span>{t('tab_ca_partner')} ({team.length})</span>
          </button>

          {authSession?.access_token && (
            <button
              type="button"
              data-testid="tab-operations-queue"
              onClick={() => setActiveTab('OPERATIONS')}
              className={`pb-3 px-2.5 text-xs font-semibold border-b-2 transition-colors cursor-pointer flex items-center gap-2 whitespace-nowrap ${
                activeTab === 'OPERATIONS'
                  ? 'border-[#2563EB] text-[#10243E] dark:border-[#A78BFA] dark:text-[#FAF5F0]'
                  : 'border-transparent text-[#64748B] hover:text-[#10243E] dark:text-[#C8B8C1] dark:hover:text-[#FAF5F0]'
              }`}
            >
              <Activity className="w-4 h-4" />
              <span>Work Queue</span>
            </button>
          )}
        </div>

        {activeTab === 'CLIENTS' && (
          <div className="flex items-center gap-2 flex-wrap pb-3 lg:pb-2.5">
            <button
              onClick={() => setIsAddClientOpen(true)}
              className="px-3.5 py-2 text-xs font-semibold rounded-lg bg-[#2563EB] hover:bg-blue-700 text-white transition-all flex items-center gap-1.5 shadow-xs cursor-pointer"
            >
              <UserPlus className="w-3.5 h-3.5" />
              <span>{t('add_taxpayer_profile')}</span>
            </button>
            {clients.length > 0 && (
              <button
                onClick={() => {
                  if (confirm('Are you sure you want to remove ALL taxpayer profiles and clear the directory?')) {
                    clearAllClients()
                  }
                }}
                title="Remove all present clients from directory"
                className="px-3 py-2 text-xs font-medium rounded-lg text-[#DC2626] hover:bg-red-50 border border-red-200 transition-colors flex items-center gap-1.5 cursor-pointer"
              >
                <Trash2 className="w-3.5 h-3.5" />
                <span>{t('remove_all_clients')}</span>
              </button>
            )}
          </div>
        )}
      </div>

      {/* TAB 1: CLIENTS DIRECTORY */}
      {activeTab === 'CLIENTS' && (
        <div className="space-y-4">
          {/* Search & Filter Bar */}
          <div className="bg-white p-3.5 rounded-xl border border-slate-200 flex flex-col md:flex-row md:items-center justify-between gap-3 shadow-xs">
            <div className="relative flex-1">
              <Search className="w-4 h-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
              <input
                type="text"
                placeholder="Search by client name, PAN, mobile or email..."
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                className="w-full text-xs bg-slate-50 border border-slate-200 rounded-lg pl-9 pr-3 py-2 focus:bg-white focus:outline-hidden focus:ring-1 focus:ring-teal-600"
              />
            </div>

            <div className="grid grid-cols-1 sm:flex sm:items-center gap-2 sm:shrink-0">
              <select
                value={categoryFilter}
                onChange={(e) => setCategoryFilter(e.target.value)}
                className="w-full sm:w-auto text-xs bg-slate-50 border border-slate-200 rounded-lg px-2.5 py-2 font-medium text-slate-700 focus:outline-hidden cursor-pointer"
              >
                <option value="ALL">All Statutory Categories (15 Types)</option>
                <optgroup label="Individuals (Sec 2(31)(i))">
                  <option value="Salaried">Salaried Individuals (ITR-1/2)</option>
                  <option value="Shopkeeper">Shopkeeper / Kirana Store Sec 44AD (ITR-4)</option>
                  <option value="Professional">Professionals Sec 44ADA (ITR-4)</option>
                  <option value="Business">Small Business Sec 44AD (ITR-4)</option>
                  <option value="Capital Market">Capital Market Investors (ITR-2/3)</option>
                  <option value="Senior">Senior Citizens (Age 60+)</option>
                  <option value="Non-Resident">NRIs & Foreign Assets (ITR-2)</option>
                </optgroup>
                <optgroup label="Hindu Undivided Family (Sec 2(31)(ii))">
                  <option value="HUF">Hindu Undivided Family (HUF - ITR-2)</option>
                </optgroup>
                <optgroup label="Partnership & LLPs (Sec 2(31)(iv))">
                  <option value="Partnership">Partnership Firms (Sec 184 - ITR-5)</option>
                  <option value="LLP">Limited Liability Partnerships (ITR-5)</option>
                </optgroup>
                <optgroup label="Companies (Sec 2(31)(iii))">
                  <option value="Domestic Company">Domestic Companies (Pvt/Public Ltd - ITR-6)</option>
                  <option value="Foreign Company">Foreign Companies (ITR-6)</option>
                </optgroup>
                <optgroup label="Trusts & Non-Profits (Sec 11/12)">
                  <option value="Trust">Charitable Trusts & Sec 8 (ITR-7)</option>
                </optgroup>
                <optgroup label="Other Bodies (Sec 2(31)(v)-(vii))">
                  <option value="Association of Persons">AOP / BOI (ITR-5)</option>
                  <option value="Co-operative">Co-operative Societies (ITR-5)</option>
                  <option value="Artificial Juridical">Local Authorities / AJP (ITR-5)</option>
                </optgroup>
              </select>

              <select
                value={tierFilter}
                onChange={(e) => setTierFilter(e.target.value)}
                className="w-full sm:w-auto text-xs bg-slate-50 border border-slate-200 rounded-lg px-2.5 py-2 font-medium text-slate-700 focus:outline-hidden cursor-pointer"
              >
                <option value="ALL">All Tiers (Silver, Gold, Platinum)</option>
                <option value="Silver">Silver (ITR + Eye-Opener)</option>
                <option value="Gold">Gold (Quarterly Advisory)</option>
                <option value="Platinum">Platinum (SEBI RIA Wealth)</option>
              </select>

              <button
                type="button"
                data-testid="toggle-show-archived-clients"
                onClick={async () => {
                  const next = !showArchivedClients
                  setShowArchivedClients?.(next)
                  if (authSession?.access_token && syncBackendWorkspace) {
                    await syncBackendWorkspace(authSession, { force: true, includeArchived: next })
                  }
                }}
                className={`px-2.5 py-2 rounded-lg text-xs font-semibold border transition-colors cursor-pointer whitespace-nowrap ${
                  showArchivedClients
                    ? 'bg-slate-900 text-white border-slate-900'
                    : 'bg-slate-50 text-slate-700 border-slate-200 hover:bg-slate-100'
                }`}
              >
                {showArchivedClients ? 'Showing Archived' : 'Show Archived'}
              </button>
            </div>
          </div>

          {/* Taxpayers Grid/Table */}
          {/* Pending Consent Action Banner for Testing */}
          {clients.filter((c) => c.consentStatus === 'Pending' || c.consentStatus === 'Pending Renewal').length > 0 && (
            <div className="bg-amber-50 border border-amber-200 rounded-xl p-4 shadow-xs">
              <h4 className="text-xs font-bold text-amber-900 mb-2">
                Clients Waiting for Consent
              </h4>
              <div className="space-y-2">
                {clients
                  .filter((c) => c.consentStatus === 'Pending' || c.consentStatus === 'Pending Renewal')
                  .map((pendingClient) => (
                    <div
                      key={pendingClient.id}
                      className="bg-white p-3 rounded-lg border border-amber-200/80 flex items-center justify-between gap-3 text-xs"
                    >
                      <div>
                        <span className="font-bold text-slate-900">{pendingClient.name}</span>
                        <span className="text-slate-500 font-mono ml-2">({pendingClient.pan})</span>
                        <p className="text-[11px] text-amber-800 mt-0.5">
                          Status: {pendingClient.consentStatus} • Client permission needed before preparing return.
                        </p>
                      </div>
                      <button
                        onClick={() => grantConsent(pendingClient.id)}
                        className="px-3 py-1.5 rounded-lg bg-teal-600 hover:bg-teal-700 text-white font-bold text-xs shrink-0 shadow-xs cursor-pointer flex items-center gap-1.5"
                      >
                        <ShieldCheck className="w-3.5 h-3.5" />
                        <span>Mark Consent Received</span>
                      </button>
                    </div>
                  ))}
              </div>
            </div>
          )}

          {clients.length === 0 ? (
            <div className="bg-white rounded-xl border border-slate-200 p-12 text-center shadow-xs">
              <div className="w-14 h-14 rounded-full bg-slate-100 flex items-center justify-center mx-auto mb-3 text-slate-400">
                <Users className="w-7 h-7" />
              </div>
              <h3 className="text-base font-bold text-slate-900 mb-1">Firm Taxpayer Directory is Empty</h3>
              <p className="text-xs text-slate-500 max-w-md mx-auto mb-6 leading-relaxed">
                All previous demonstration clients have been removed. Onboard a taxpayer profile under any category of the Indian Income-tax Act, 1961 (Individual, HUF, Firm, LLP, Company, Trust), or seed sample statutory profiles to test the platform.
              </p>
              <div className="flex items-center justify-center gap-3 flex-wrap">
                <button
                  onClick={() => setIsAddClientOpen(true)}
                  className="px-4 py-2 text-xs font-semibold rounded-lg bg-slate-900 hover:bg-slate-800 text-white shadow-xs transition-colors flex items-center gap-1.5 cursor-pointer"
                >
                  <UserPlus className="w-3.5 h-3.5" />
                  <span>+ Onboard Taxpayer Profile</span>
                </button>
              </div>
            </div>
          ) : (
            <div className="bg-white rounded-xl border border-slate-200 shadow-xs overflow-visible">
              <div className="overflow-x-auto sm:overflow-visible">
                <table className="w-full text-left border-collapse text-xs">
                  <thead>
                    <tr className="bg-slate-50/80 border-b border-slate-200 text-slate-500 font-semibold uppercase text-[10px] tracking-wider">
                      <th className="py-3 px-3">Client Name & PAN</th>
                      <th className="py-3 px-2.5">Tax Category</th>
                      <th className="py-3 px-2.5">Workflow Status</th>
                      <th className="py-3 px-2.5">Consent</th>
                      <th className="py-3 px-2.5">Docs Vault</th>
                      <th className="py-3 px-3 text-right">Actions</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {filteredClients.length === 0 ? (
                      <tr>
                        <td colSpan={6} className="py-8 text-center text-slate-500">
                          <p className="font-semibold text-slate-700">No matching taxpayers found</p>
                          <p className="text-[11px] text-slate-400 mt-0.5">Try resetting the category filter or search query.</p>
                        </td>
                      </tr>
                    ) : (
                      filteredClients.map((client, rowIdx) => {
                        const isSelected = client.id === activeClient?.id
                        const qRow = (operationsQueue?.items || []).find((it) => it.client_id === client.id)
                        const issueCount = Number(qRow?.unresolved_recon_count ?? client.discrepancyCount ?? 0)
                        const isRowMenuOpen = openRowMenuId === client.id
                        const openUpward = rowIdx > 0 && rowIdx >= filteredClients.length - 2
                        return (
                          <tr
                            key={client.id}
                            className={`hover:bg-[#F5F7FB] transition-colors ${
                              isSelected ? 'bg-blue-50/40' : ''
                            }`}
                          >
                            <td className="py-3 px-3">
                              <div className="flex items-center gap-2.5">
                                <div className="w-7 h-7 rounded-full bg-[#10243E] text-white text-[11px] font-bold flex items-center justify-center shrink-0">
                                  {(client.name || 'C')[0]}
                                </div>
                                <div>
                                  <p className="font-semibold text-[#10243E] flex items-center gap-1.5">
                                    {client.name}
                                    {isSelected && (
                                      <span className="text-[9.5px] px-1.5 py-0.2 rounded bg-blue-100 text-[#2563EB] font-bold">
                                        ACTIVE
                                      </span>
                                    )}
                                    {(client.isArchived || client.is_archived) && (
                                      <span
                                        data-testid={`badge-archived-${client.id}`}
                                        className="text-[9.5px] px-1.5 py-0.2 rounded bg-amber-100 text-amber-800 border border-amber-300 font-bold uppercase"
                                      >
                                        Archived
                                      </span>
                                    )}
                                  </p>
                                  <p className="text-[11px] text-[#64748B] font-mono flex items-center gap-1.5 flex-wrap">
                                    <span className="font-semibold text-[#172B45]">{client.pan}</span>
                                    <span className="text-[10px] font-sans text-[#64748B]">{client.activeAY || 'AY 2026-27'}</span>
                                    {(client.isSyntheticDemo || String(client.pan || '').startsWith('DEMO-')) && (
                                      <span className="text-[9px] font-sans px-1.5 py-0.2 rounded bg-amber-50 text-amber-800 border border-amber-200 font-semibold">
                                        Sample File
                                      </span>
                                    )}
                                  </p>
                                </div>
                              </div>
                            </td>

                            <td className="py-3 px-2.5">
                              <div className="flex flex-wrap items-center gap-1">
                                <span className="font-medium text-[#172B45]">{client.category}</span>
                                <span className="text-[9.5px] px-1.5 py-0.2 rounded bg-[#F5F7FB] text-[#10243E] font-mono font-semibold border border-[#E2E8F0]">
                                  {qRow?.selected_itr_form || client.itrType || getRecommendedItr(client.category)}
                                </span>
                              </div>
                              <p className="text-[10px] text-[#64748B] truncate max-w-[180px]">{client.employer || 'Self'}</p>
                            </td>

                            <td className="py-3 px-2.5">
                              {(() => {
                                const stage = getWorkflowStageForClient ? getWorkflowStageForClient(client) : client.status
                                const meta = WORKFLOW_STATUS_META[stage]
                                if (meta) {
                                  return (
                                    <span className={`text-[10px] font-bold px-2 py-0.5 rounded-md border ${meta.colorClasses}`}>
                                      {meta.label}
                                    </span>
                                  )
                                }
                                return (
                                  <Badge variant="default" size="xs">
                                    {client.status}
                                  </Badge>
                                )
                              })()}
                              {issueCount > 0 && (
                                <p className="text-[10px] font-semibold text-[#DC2626] mt-0.5 cb-num">
                                  {issueCount} review issue(s)
                                </p>
                              )}
                            </td>

                            <td className="py-3 px-2.5">
                              {client.consentStatus === 'Active' ? (
                                <span className="inline-flex items-center gap-1 text-[11px] font-semibold text-[#10B981]">
                                  <CheckCircle2 className="w-3.5 h-3.5" />
                                  Active
                                </span>
                              ) : (
                                <span className="inline-flex items-center gap-1 text-[11px] font-semibold text-[#F59E0B]">
                                  <Clock className="w-3.5 h-3.5" />
                                  Pending
                                </span>
                              )}
                            </td>

                            <td className="py-3 px-2.5 cb-num">
                              <div className="flex items-center gap-1">
                                <span className="font-semibold text-[#10243E]">{qRow?.documents_total ?? client.docsUploaded}</span>
                                <span className="text-[#64748B]">/ {qRow?.required_docs_total ?? client.docsRequired}</span>
                                {qRow?.document_completeness_status === 'ALL_REQUIRED_RECEIVED' || client.docsUploaded >= client.docsRequired ? (
                                  <CheckCircle2 className="w-3.5 h-3.5 text-[#10B981]" />
                                ) : null}
                              </div>
                              {qRow?.document_completeness_status && (
                                <span className="text-[9.5px] font-semibold text-[#64748B] block">
                                  {qRow.document_completeness_status === 'ALL_REQUIRED_RECEIVED'
                                    ? 'All Req'
                                    : qRow.document_completeness_status === 'REPLACEMENT_OR_REVIEW_REQUIRED'
                                    ? 'Review / Replace'
                                    : qRow.document_completeness_status === 'PARTIALLY_RECEIVED'
                                    ? `Partial (${qRow.required_docs_received}/${qRow.required_docs_total})`
                                    : 'No Docs'}
                                </span>
                              )}
                            </td>

                            <td className="py-3 px-3 text-right">
                              <div className="inline-flex items-center justify-end gap-2">
                                <button
                                  type="button"
                                  onClick={() => {
                                    setActiveClientId(client.id)
                                    navigate('/tax-reconciliation')
                                  }}
                                  className="px-3 py-1.5 text-xs font-semibold rounded-lg bg-[#10243E] dark:bg-white hover:bg-[#17375B] dark:hover:bg-[#EAE6DC] text-white dark:text-[#09090B] transition-colors cursor-pointer inline-flex items-center gap-1.5 whitespace-nowrap"
                                >
                                  <span>Continue</span>
                                  <ArrowRight className="w-3.5 h-3.5" />
                                </button>

                                <div
                                  className="relative"
                                  onClick={(e) => e.stopPropagation()}
                                >
                                  <button
                                    type="button"
                                    aria-label={`More actions for ${client.name}`}
                                    aria-expanded={isRowMenuOpen}
                                    onClick={() =>
                                      setOpenRowMenuId((prev) => (prev === client.id ? null : client.id))
                                    }
                                    className="p-1.5 rounded-lg border border-slate-200 dark:border-[#3A3730] bg-white dark:bg-[#191815] hover:bg-slate-50 dark:hover:bg-[#24211D] text-slate-600 dark:text-[#EAE6DC] transition-colors cursor-pointer"
                                  >
                                    <MoreHorizontal className="w-4 h-4" />
                                  </button>

                                  {isRowMenuOpen && (
                                    <div
                                      role="menu"
                                      className={`absolute right-0 ${
                                        openUpward ? 'bottom-full mb-1.5' : 'top-full mt-1.5'
                                      } w-48 rounded-xl border border-slate-200 dark:border-[#3A3730] bg-white dark:bg-[#191815] text-[#10243E] dark:text-white shadow-xl py-1.5 z-40 text-left text-xs`}
                                    >
                                      <Link
                                        to="/document-intelligence"
                                        onClick={() => {
                                          setActiveClientId(client.id)
                                          setOpenRowMenuId(null)
                                        }}
                                        className="w-full px-3 py-2 flex items-center gap-2 hover:bg-slate-50 dark:hover:bg-[#24211D] font-medium"
                                      >
                                        <Upload className="w-3.5 h-3.5 text-[#2563EB] dark:text-[#C4B5FD]" />
                                        <span>Upload Docs</span>
                                      </Link>
                                      <button
                                        type="button"
                                        onClick={() => {
                                          setSelectedClientForDiscovery(client)
                                          setIsTaxDiscoveryOpen(true)
                                          setOpenRowMenuId(null)
                                        }}
                                        className="w-full px-3 py-2 flex items-center gap-2 hover:bg-slate-50 dark:hover:bg-[#24211D] font-medium cursor-pointer"
                                      >
                                        <Sparkles className="w-3.5 h-3.5 text-[#6366F1] dark:text-[#A5B4FC]" />
                                        <span>Tax Discovery</span>
                                      </button>
                                      <button
                                        type="button"
                                        onClick={() => {
                                          openEditModal(client)
                                          setOpenRowMenuId(null)
                                        }}
                                        className="w-full px-3 py-2 flex items-center gap-2 hover:bg-slate-50 dark:hover:bg-[#24211D] font-medium cursor-pointer"
                                      >
                                        <Edit2 className="w-3.5 h-3.5 text-slate-500 dark:text-[#B6B0A4]" />
                                        <span>Edit Details</span>
                                      </button>
                                      <button
                                        type="button"
                                        onClick={() => {
                                          openClientDrawer(client)
                                          setOpenRowMenuId(null)
                                        }}
                                        className="w-full px-3 py-2 flex items-center gap-2 hover:bg-slate-50 dark:hover:bg-[#24211D] font-medium cursor-pointer"
                                      >
                                        <Users className="w-3.5 h-3.5 text-[#0D9488] dark:text-[#5EEAD4]" />
                                        <span>View Profile</span>
                                      </button>
                                      {authSession?.access_token && isPartner && (
                                        <button
                                          type="button"
                                          data-testid={`btn-invite-client-${client.id}`}
                                          onClick={() => {
                                            setInviteModalClient(client)
                                            setInviteEmail(client.email || '')
                                            setInviteResult(null)
                                            setInviteError(null)
                                            setCopiedInviteLink(false)
                                            setOpenRowMenuId(null)
                                          }}
                                          className="w-full px-3 py-2 flex items-center gap-2 hover:bg-slate-50 dark:hover:bg-[#24211D] font-medium cursor-pointer"
                                        >
                                          <Mail className="w-3.5 h-3.5 text-[#6366F1] dark:text-[#A5B4FC]" />
                                          <span>Portal Invite</span>
                                        </button>
                                      )}
                                      <div className="my-1 border-t border-slate-100 dark:border-[#2E2B26]" />
                                      {(client.isArchived || client.is_archived) ? (
                                        <button
                                          type="button"
                                          data-testid={`btn-restore-client-${client.id}`}
                                          onClick={async () => {
                                            setOpenRowMenuId(null)
                                            await restoreClient?.(client.id)
                                          }}
                                          className="w-full px-3 py-2 flex items-center gap-2 text-emerald-700 hover:bg-emerald-50 font-medium cursor-pointer"
                                        >
                                          <RefreshCw className="w-3.5 h-3.5" />
                                          <span>Restore Taxpayer</span>
                                        </button>
                                      ) : (
                                        <button
                                          type="button"
                                          data-testid={`btn-archive-client-${client.id}`}
                                          onClick={async () => {
                                            setOpenRowMenuId(null)
                                            await archiveClient?.(client.id, 'Archived by CA office (preserves all vault files & computations)')
                                          }}
                                          className="w-full px-3 py-2 flex items-center gap-2 text-amber-700 hover:bg-amber-50 font-medium cursor-pointer"
                                        >
                                          <Clock className="w-3.5 h-3.5" />
                                          <span>Archive (Keep Files)</span>
                                        </button>
                                      )}
                                      {isPartner && (
                                        <button
                                          type="button"
                                          data-testid={`btn-permanent-delete-client-${client.id}`}
                                          onClick={async () => {
                                            setOpenRowMenuId(null)
                                            setPurgeModalClient(client)
                                            setPurgeConfirmChecked(false)
                                            setPurgeForceFiledChecked(false)
                                            setPurgeError(null)
                                            setPurgeImpact(null)
                                            if (authSession?.access_token) {
                                              try {
                                                const imp = await apiClient.getClientDeletionImpact(client.id)
                                                setPurgeImpact(imp)
                                              } catch (err) {
                                                setPurgeError(err?.message || 'Unable to inspect customer vault impact.')
                                              }
                                            }
                                          }}
                                          className="w-full px-3 py-2 flex items-center gap-2 text-[#DC2626] dark:text-[#FCA5A5] hover:bg-red-50 dark:hover:bg-red-500/15 font-medium cursor-pointer"
                                        >
                                          <Trash2 className="w-3.5 h-3.5" />
                                          <span>Permanent Delete (Partner)</span>
                                        </button>
                                      )}
                                    </div>
                                  )}
                                </div>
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
          )}
        </div>
      )}

      {/* TAB 2: FIRM TEAM & RBAC */}
      {activeTab === 'TEAM' && (
        <div className="space-y-4">
          <div className="bg-slate-50 p-4 rounded-xl border border-slate-200 flex flex-col md:flex-row md:items-center justify-between gap-4">
            <div>
              <h3 className="text-sm font-bold text-slate-900">{firmDetails.firmName}</h3>
              <p className="text-xs text-slate-500">
                ICAI Firm Registration: {firmDetails.registrationNo || 'Pending FRN'} • Head Office: {firmDetails.headOffice}
              </p>
            </div>
            <div className="flex items-center gap-2">
              {authSession?.access_token ? (
                <>
                  <span className="text-xs px-2.5 py-1 rounded bg-emerald-50 text-emerald-700 font-semibold border border-emerald-200">
                    {firmUsers?.length || 0} Active Firm Member{(firmUsers?.length || 0) === 1 ? '' : 's'}
                  </span>
                  {isPartner && (
                    <button
                      type="button"
                      data-testid="btn-open-add-staff"
                      onClick={() => {
                        setStaffForm({ full_name: '', email: '', password: '', role: 'CA_STAFF' })
                        setStaffFormError(null)
                        setIsAddTeamMemberOpen(true)
                      }}
                      className="px-3 py-1.5 rounded-lg bg-slate-900 hover:bg-slate-800 text-white text-xs font-semibold flex items-center gap-1.5 transition-colors cursor-pointer"
                    >
                      <UserPlus className="w-3.5 h-3.5" />
                      <span>Add Staff / Partner</span>
                    </button>
                  )}
                </>
              ) : (
                <span className="text-xs px-2.5 py-1 rounded bg-slate-100 text-slate-700 font-semibold border border-slate-200">
                  CA Partner + Customer Mode (Offline Preview)
                </span>
              )}
            </div>
          </div>

          {authSession?.access_token ? (
            <>
              <div className="rounded-xl border border-slate-200 bg-slate-50/70 px-4 py-3 text-xs text-slate-700 flex flex-wrap items-center justify-between gap-2">
                <span>
                  {isPartner
                    ? 'CA Partner Controls Active: Add, edit, deactivate, or remove CA Staff associates, assign client tax cases cleanly, and oversee statutory sign-offs.'
                    : 'CA Staff View: You have preparer access strictly scoped to your assigned tax cases below. Only a CA Partner can modify team seats or grant final return sign-off.'}
                </span>
                {staffRosterFeedback && (
                  <span className="text-[11px] font-medium px-2.5 py-1 rounded bg-emerald-50 text-emerald-700 border border-emerald-200">
                    {staffRosterFeedback}
                  </span>
                )}
              </div>

              <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
                {(firmUsers || []).map((member) => {
                  const isSelf = authSession?.actor_id && member.id === authSession.actor_id
                  const isBusy = staffActionBusyId === member.id
                  return (
                    <div
                      key={member.id}
                      className="bg-white rounded-xl border border-slate-200 p-5 shadow-xs flex flex-col justify-between"
                    >
                      <div>
                        <div className="flex items-center justify-between mb-3">
                          <span
                            className={`text-xs font-bold px-2 py-0.5 rounded border ${
                              member.role === 'CA_PARTNER'
                                ? 'bg-emerald-50 text-emerald-800 border-emerald-200'
                                : 'bg-slate-100 text-slate-800 border-slate-200'
                            }`}
                          >
                            {member.role === 'CA_PARTNER' ? 'CA Partner (Sign-Off)' : 'CA Staff (Preparer)'}
                          </span>
                          <span
                            className={`text-[11px] font-semibold flex items-center gap-1 ${
                              member.is_active !== false ? 'text-emerald-600' : 'text-slate-500'
                            }`}
                          >
                            <span
                              className={`w-1.5 h-1.5 rounded-full ${
                                member.is_active !== false ? 'bg-emerald-500' : 'bg-slate-400'
                              }`}
                            />
                            {member.is_active !== false ? 'Active' : 'Inactive'}
                          </span>
                        </div>

                        <h4 className="font-bold text-slate-900 text-sm">
                          {member.full_name}
                          {isSelf && <span className="ml-1.5 text-[10px] font-semibold text-blue-600">(You)</span>}
                        </h4>
                        <div className="mt-2 space-y-1 text-xs text-slate-600">
                          <div className="flex items-center gap-2">
                            <Mail className="w-3.5 h-3.5 text-slate-400" />
                            <span className="truncate">{member.email}</span>
                          </div>
                          {member.phone && (
                            <div className="flex items-center gap-2">
                              <Phone className="w-3.5 h-3.5 text-slate-400" />
                              <span className="truncate">{member.phone}</span>
                            </div>
                          )}
                        </div>
                      </div>

                      <div className="mt-4 pt-3 border-t border-slate-100 space-y-2.5 text-[11px]">
                        <div className="text-slate-500 flex items-center justify-between">
                          <span>Authority</span>
                          <span className="font-semibold text-slate-800">
                            {member.role === 'CA_PARTNER' ? 'Partner Sign-Off & Team' : 'Assigned Case Prep'}
                          </span>
                        </div>
                        {isPartner && !isSelf && (
                          <div className="flex items-center justify-end gap-1.5 pt-1">
                            <button
                              type="button"
                              disabled={isBusy}
                              data-testid={`btn-edit-staff-${member.id}`}
                              onClick={() => {
                                setEditingStaffMember(member)
                                setEditStaffForm({
                                  full_name: member.full_name || '',
                                  role: member.role || 'CA_STAFF',
                                  is_active: member.is_active !== false,
                                  phone: member.phone || '',
                                  icai_membership_no: member.icai_membership_no || '',
                                })
                                setEditStaffError(null)
                              }}
                              className="px-2 py-1 rounded border border-slate-200 bg-slate-50 hover:bg-slate-100 text-slate-700 font-medium flex items-center gap-1 cursor-pointer disabled:opacity-50"
                            >
                              <Edit2 className="w-3 h-3" />
                              <span>Edit</span>
                            </button>
                            <button
                              type="button"
                              disabled={isBusy}
                              data-testid={`btn-toggle-staff-${member.id}`}
                              onClick={async () => {
                                if (!updateFirmStaffMember) return
                                setStaffActionBusyId(member.id)
                                setStaffRosterFeedback(null)
                                try {
                                  const nextActive = member.is_active === false
                                  await updateFirmStaffMember(member.id, { is_active: nextActive })
                                  setStaffRosterFeedback(
                                    `${member.full_name} marked ${nextActive ? 'Active' : 'Inactive'}.`
                                  )
                                } catch (err) {
                                  setStaffRosterFeedback(err?.message || 'Unable to update staff status.')
                                } finally {
                                  setStaffActionBusyId(null)
                                }
                              }}
                              className="px-2 py-1 rounded border border-slate-200 bg-slate-50 hover:bg-slate-100 text-slate-700 font-medium cursor-pointer disabled:opacity-50"
                            >
                              {member.is_active !== false ? 'Deactivate' : 'Activate'}
                            </button>
                            <button
                              type="button"
                              disabled={isBusy}
                              data-testid={`btn-delete-staff-${member.id}`}
                              onClick={async () => {
                                if (!removeFirmStaffMember) return
                                if (!window.confirm(`Remove user ${member.full_name} (${member.email}) from firm roster? Their case assignments will be cleared cleanly.`)) {
                                  return
                                }
                                setStaffActionBusyId(member.id)
                                setStaffRosterFeedback(null)
                                try {
                                  await removeFirmStaffMember(member.id)
                                  setStaffRosterFeedback(`Removed ${member.full_name} from firm roster.`)
                                } catch (err) {
                                  setStaffRosterFeedback(err?.message || 'Unable to remove firm user.')
                                } finally {
                                  setStaffActionBusyId(null)
                                }
                              }}
                              className="px-2 py-1 rounded border border-rose-200 bg-rose-50 hover:bg-rose-100 text-rose-700 font-medium flex items-center gap-1 cursor-pointer disabled:opacity-50"
                            >
                              <Trash2 className="w-3 h-3" />
                              <span>Delete</span>
                            </button>
                          </div>
                        )}
                      </div>
                    </div>
                  )
                })}
              </div>

              {/* Tax Case Assignment Table */}
              <div className="bg-white rounded-xl border border-slate-200 overflow-hidden">
                <div className="px-4 py-3 border-b border-slate-200 bg-slate-50 flex flex-col sm:flex-row sm:items-center justify-between gap-2">
                  <div>
                    <h4 className="text-xs font-bold text-slate-900">Tax Case Assignments (AY {firmCases?.[0]?.assessment_year || '2025-26'})</h4>
                    <p className="text-[11px] text-slate-500">
                      Assign specific cases to CA Staff members. Staff access is strictly enforced server-side.
                    </p>
                  </div>
                  {assignmentFeedback && (
                    <span className="text-[11px] font-medium px-2.5 py-1 rounded bg-emerald-50 text-emerald-700 border border-emerald-200">
                      {assignmentFeedback}
                    </span>
                  )}
                </div>
                {(!firmCases || firmCases.length === 0) ? (
                  <div className="p-6 text-center text-xs text-slate-500">
                    No active tax cases found in this firm scope yet.
                  </div>
                ) : (
                  <div className="overflow-x-auto">
                    <table className="w-full text-left text-xs">
                      <thead className="bg-slate-50/70 text-[11px] text-slate-500 border-b border-slate-200">
                        <tr>
                          <th className="py-2.5 px-4 font-semibold">Taxpayer & PAN</th>
                          <th className="py-2.5 px-3 font-semibold">Form & AY</th>
                          <th className="py-2.5 px-3 font-semibold">Case Status</th>
                          <th className="py-2.5 px-4 font-semibold text-right">Assigned Staff Preparer</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-slate-100">
                        {firmCases.map((tc) => {
                          const staffChoices = (firmUsers || []).filter((u) => u.role === 'CA_STAFF')
                          return (
                            <tr key={tc.id} className="hover:bg-slate-50/70">
                              <td className="py-2.5 px-4">
                                <p className="font-semibold text-slate-900">{tc.client_name || tc.client_id}</p>
                                <p className="text-[11px] text-slate-500 font-mono">{tc.client_pan || tc.id}</p>
                              </td>
                              <td className="py-2.5 px-3 text-slate-700">
                                {tc.itr_form_type || 'ITR-1'} • {tc.assessment_year}
                              </td>
                              <td className="py-2.5 px-3">
                                <span className="px-2 py-0.5 rounded bg-slate-100 text-slate-700 font-medium text-[11px]">
                                  {tc.status || 'OPEN'}
                                </span>
                              </td>
                              <td className="py-2.5 px-4 text-right">
                                {isPartner ? (
                                  <select
                                    aria-label={`Assign staff for ${tc.client_name || tc.id}`}
                                    disabled={assigningCaseId === tc.id || staffChoices.length === 0}
                                    value={tc.assigned_staff_id || ''}
                                    onChange={async (e) => {
                                      const staffId = e.target.value
                                      if (!staffId) return
                                      setAssigningCaseId(tc.id)
                                      setAssignmentFeedback(null)
                                      try {
                                        await assignStaffToTaxCase(tc.id, staffId)
                                        setAssignmentFeedback(`Assigned case ${tc.client_pan || tc.id} cleanly.`)
                                      } catch (err) {
                                        setAssignmentFeedback(err?.message || 'Failed to assign staff member.')
                                      } finally {
                                        setAssigningCaseId(null)
                                      }
                                    }}
                                    className="bg-slate-50 border border-slate-200 rounded-lg px-2.5 py-1.5 text-xs text-slate-800 cursor-pointer disabled:opacity-50"
                                  >
                                    <option value="">
                                      {staffChoices.length === 0 ? 'Add CA Staff first...' : 'Unassigned (Partner Only)'}
                                    </option>
                                    {staffChoices.map((u) => (
                                      <option key={u.id} value={u.id}>
                                        {u.full_name} ({u.email})
                                      </option>
                                    ))}
                                  </select>
                                ) : (
                                  <span className="text-xs font-medium text-slate-700">
                                    {tc.assigned_staff_name || 'Assigned to You'}
                                  </span>
                                )}
                              </td>
                            </tr>
                          )
                        })}
                      </tbody>
                    </table>
                  </div>
                )}
              </div>
            </>
          ) : (
            <>
              <div className="rounded-xl border border-slate-200 bg-slate-50/70 px-4 py-3 text-xs text-slate-600">
                Sign in with a CA Partner backend account to create real CA Staff accounts, assign tax cases, and manage firm tenancy.
              </div>

              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                {team.map((member) => (
                  <div key={member.id} className="bg-white rounded-xl border border-slate-200 p-5 shadow-xs flex flex-col justify-between">
                    <div>
                      <div className="flex items-center justify-between mb-3">
                        <span className="text-xs font-bold px-2 py-0.5 rounded bg-slate-100 text-slate-800 border border-slate-200">
                          {member.role}
                        </span>
                        <span className="text-[11px] text-emerald-600 font-semibold flex items-center gap-1">
                          <span className="w-1.5 h-1.5 rounded-full bg-emerald-500"></span>
                          {member.status}
                        </span>
                      </div>

                      <div className="flex items-center gap-3 mb-3">
                        <img
                          src={member.avatar}
                          alt=""
                          className="w-10 h-10 rounded-full object-cover border border-slate-200 shrink-0"
                        />
                        <div>
                          <h4 className="font-bold text-slate-900 text-sm">{member.name}</h4>
                          <p className="text-xs text-slate-500 font-mono">{member.membershipNo}</p>
                        </div>
                      </div>

                      <div className="space-y-1.5 text-xs text-slate-600 mb-4">
                        <div className="flex items-center gap-2">
                          <Mail className="w-3.5 h-3.5 text-slate-400" />
                          <span>{member.email}</span>
                        </div>
                        <div className="flex items-center gap-2">
                          <Phone className="w-3.5 h-3.5 text-slate-400" />
                          <span>{member.phone}</span>
                        </div>
                      </div>

                      <div className="border-t border-slate-100 pt-3">
                        <p className="text-[10px] font-semibold uppercase tracking-wider text-slate-400 mb-1.5">
                          Authorized Permissions
                        </p>
                        <div className="flex flex-wrap gap-1">
                          {member.permissions.map((perm, idx) => (
                            <span key={idx} className="text-[10px] px-2 py-0.5 rounded bg-slate-50 text-slate-600 border border-slate-200 font-medium">
                              {perm}
                            </span>
                          ))}
                        </div>
                      </div>
                    </div>

                    <div className="mt-4 pt-3 border-t border-slate-100 flex items-center justify-between text-xs text-slate-500">
                      <span>Assigned Cases:</span>
                      <span className="font-bold text-slate-800">{member.assignedCases} clients</span>
                    </div>
                  </div>
                ))}
              </div>
            </>
          )}
        </div>
      )}

      {/* TAB 4: OPERATIONS QUEUE & STORAGE GOVERNANCE */}
      {activeTab === 'OPERATIONS' && authSession?.access_token && (
        <div className="space-y-4" data-testid="operations-queue-panel">
          {opsError && (
            <div role="alert" className="p-3 rounded-lg bg-rose-50 border border-rose-200 text-xs text-rose-800">
              {opsError}
            </div>
          )}
          {backupNotice && (
            <div className="p-3 rounded-lg bg-emerald-50 border border-emerald-200 text-xs text-emerald-800">
              {backupNotice}
            </div>
          )}

          <div className="grid grid-cols-2 md:grid-cols-6 gap-3 text-xs">
            <div className="bg-white rounded-xl border border-slate-200 p-3.5">
              <span className="text-slate-500 block">Active Cases</span>
              <span className="text-xl font-bold text-slate-900 mt-1 block">{opsQueue?.summary?.total_cases ?? 0}</span>
            </div>
            <div className="bg-white rounded-xl border border-slate-200 p-3.5">
              <span className="text-slate-500 block">Awaiting Consent</span>
              <span className="text-xl font-bold text-amber-700 mt-1 block">{opsQueue?.summary?.awaiting_consent ?? 0}</span>
            </div>
            <div className="bg-white rounded-xl border border-slate-200 p-3.5">
              <span className="text-slate-500 block">Missing Docs</span>
              <span className="text-xl font-bold text-amber-700 mt-1 block">{opsQueue?.summary?.awaiting_documents ?? 0}</span>
            </div>
            <div className="bg-white rounded-xl border border-slate-200 p-3.5">
              <span className="text-slate-500 block">Client Clarifications</span>
              <span className="text-xl font-bold text-slate-900 mt-1 block">
                {(opsQueue?.summary?.open_clarifications ?? 0) + (opsQueue?.summary?.answered_clarifications ?? 0)}
              </span>
            </div>
            <div className="bg-white rounded-xl border border-slate-200 p-3.5">
              <span className="text-slate-500 block">Partner Review</span>
              <span className="text-xl font-bold text-slate-900 mt-1 block">{opsQueue?.summary?.awaiting_partner_review ?? 0}</span>
            </div>
            <div className="bg-white rounded-xl border border-slate-200 p-3.5">
              <span className="text-slate-500 block">Verified Filed</span>
              <span className="text-xl font-bold text-emerald-700 mt-1 block">{opsQueue?.summary?.verified_filed ?? 0}</span>
            </div>
          </div>

          <div className="bg-white rounded-xl border border-slate-200 overflow-hidden shadow-xs">
            <div className="px-5 py-3.5 border-b border-slate-100 flex items-center justify-between">
              <div>
                <h3 className="text-sm font-bold text-slate-900">Firm Case Operational Queue</h3>
                <p className="text-[11px] text-slate-500">
                  Live bottleneck tracker across DPDP consents, client uploads, clarifications, Partner approvals &amp; e-verification.
                </p>
              </div>
              <button
                type="button"
                onClick={loadOperationsAndStorage}
                disabled={opsLoading}
                className="px-3 py-1.5 rounded-lg border border-slate-200 text-xs font-semibold text-slate-700 hover:bg-slate-50 inline-flex items-center gap-1.5 cursor-pointer"
              >
                <RefreshCw className={`w-3.5 h-3.5 ${opsLoading ? 'animate-spin' : ''}`} />
                <span>Refresh Queue</span>
              </button>
            </div>
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs border-collapse">
                <thead>
                  <tr className="bg-slate-50 border-b border-slate-200 text-[10px] uppercase tracking-wider text-slate-500">
                    <th className="py-2.5 px-4">Taxpayer / Profile</th>
                    <th className="py-2.5 px-3">ITR / Lifecycle</th>
                    <th className="py-2.5 px-3">Docs / Clarifications</th>
                    <th className="py-2.5 px-4">Next Operational Step</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {(opsQueue?.items || []).map((row) => (
                    <tr key={row.case_id} className="hover:bg-slate-50">
                      <td className="py-3 px-4">
                        <p className="font-bold text-slate-900">{row.client_name}</p>
                        <p className="text-[11px] font-mono text-slate-500">
                          {row.client_pan} • {row.occupation_profile}
                        </p>
                      </td>
                      <td className="py-3 px-3">
                        <p className="font-semibold text-slate-800">{row.selected_itr_form}</p>
                        <span className="inline-block text-[10px] px-2 py-0.5 rounded bg-slate-100 text-slate-700 font-mono mt-0.5">
                          {row.filing_status}
                        </span>
                      </td>
                      <td className="py-3 px-3 text-[11px] text-slate-600">
                        <p>{row.documents_total} doc(s) ({row.documents_verified} verified)</p>
                        <p>
                          Clarifications: {row.open_clarifications} open / {row.answered_clarifications} answered
                        </p>
                      </td>
                      <td className="py-3 px-4">
                        <button
                          type="button"
                          onClick={() => {
                            setActiveClientId(row.client_id)
                            setActiveTab('CLIENTS')
                          }}
                          className="text-left font-semibold text-slate-800 hover:underline cursor-pointer"
                        >
                          {row.next_action_label}
                        </button>
                      </td>
                    </tr>
                  ))}
                  {!opsQueue?.items?.length && (
                    <tr>
                      <td colSpan={4} className="py-8 text-center text-slate-500">
                        No assigned cases found in operational queue.
                      </td>
                    </tr>
                  )}
                </tbody>
              </table>
            </div>
          </div>

          {isPartner && (
            <div
              data-testid="storage-backup-card"
              className="bg-white rounded-xl border border-slate-200 p-5 flex flex-col md:flex-row md:items-center justify-between gap-4 shadow-xs"
            >
              <div className="space-y-1">
                <div className="flex items-center gap-2 text-sm font-bold text-slate-900">
                  <Database className="w-4 h-4 text-slate-700" />
                  <span>Private Vault Integrity, Configurable Retention &amp; Recovery</span>
                </div>
                <p className="text-xs text-slate-500">
                  Files stored outside static web roots ({storageHealth?.documents_total ?? 0} document(s),{' '}
                  Vault Encryption: {storageHealth?.encryption_at_rest_configured ? 'Enabled' : 'SHA-256 Confined'},{' '}
                  Backup Encryption: {storageHealth?.backup_encryption_configured ? `Independent Key (${storageHealth?.backup_key_provider || 'Server Secret/KMS'})` : 'Not Configured'},{' '}
                  Internal Default: {storageHealth?.default_retention_years ?? 6} yrs by category/AY,{' '}
                  Legal Hold: {storageHealth?.documents_under_legal_hold ?? 0}).
                </p>
                <p className="text-[11px] text-slate-400">
                  Internal firm retention schedule is configured per document category and assessment year, separate from statutory reopening limits under Sec 149/153. Raw master keys are never sent over HTTP; temp-file overwrite is best-effort only (SSDs/cloud rely on encryption-at-rest &amp; KMS).
                </p>
                {integrityReport && (
                  <p className="text-[11px] font-mono text-emerald-700">
                    Last Audit Sweep: {integrityReport.status} ({integrityReport.verified_ok} verified, {integrityReport.failure_count} issues)
                  </p>
                )}
              </div>
              <div className="flex items-center gap-2 shrink-0">
                <button
                  type="button"
                  data-testid="btn-verify-storage-integrity"
                  onClick={handleVerifyIntegrity}
                  className="px-3.5 py-2 rounded-lg border border-slate-200 bg-white hover:bg-slate-50 text-xs font-semibold text-slate-800 inline-flex items-center gap-1.5 cursor-pointer"
                >
                  <ShieldCheck className="w-3.5 h-3.5" />
                  <span>Verify Vault Integrity</span>
                </button>
                <button
                  type="button"
                  data-testid="btn-export-recovery-backup"
                  onClick={handleExportBackup}
                  disabled={isExportingBackup}
                  className="px-3.5 py-2 rounded-lg bg-slate-900 hover:bg-slate-800 text-white text-xs font-semibold inline-flex items-center gap-1.5 cursor-pointer disabled:opacity-60"
                >
                  <Download className="w-3.5 h-3.5" />
                  <span>{isExportingBackup ? 'Creating ZIP...' : 'Export Recovery Backup'}</span>
                </button>
              </div>
            </div>
          )}
        </div>
      )}

      {/* MODAL: ADD TAXPAYER PROFILE */}
      <Modal
        isOpen={isAddClientOpen}
        onClose={() => setIsAddClientOpen(false)}
        title="Onboard New Indian Taxpayer"
        subtitle="Step 1: Statutory entity classification, occupation profile, and case initiation"
        maxWidth="max-w-2xl"
      >
        <form onSubmit={handleCreateClient} className="space-y-4 text-xs">
          {/* Validation / Backend Error Banner */}
          {onboardError && (
            <div role="alert" className="bg-rose-50 border border-rose-300 rounded-xl p-3 text-rose-900 flex items-start gap-2.5">
              <AlertCircle className="w-4 h-4 text-rose-600 shrink-0 mt-0.5" />
              <div className="text-[11px] text-rose-800 font-medium leading-relaxed">{onboardError}</div>
            </div>
          )}

          {/* Real-Time Duplicate PAN Alert Banner */}
          {isDuplicatePan && (
            <div className="bg-rose-50 border border-rose-300 rounded-xl p-3 text-rose-900 flex items-start gap-2.5 animate-shake">
              <AlertCircle className="w-4 h-4 text-rose-600 shrink-0 mt-0.5" />
              <div>
                <p className="font-bold text-xs">Duplicate Client Warning</p>
                <p className="text-[11px] text-rose-700 mt-0.5">
                  Taxpayer with PAN <strong>{formData.pan}</strong> is already onboarded as "<strong>{duplicateClient?.name}</strong>" in the active firm directory. Please use existing case or modify PAN.
                </p>
              </div>
            </div>
          )}

          {/* Section 1: Basic Identifiers */}
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block font-semibold text-slate-700 mb-1">Taxpayer Full Legal Name *</label>
              <input
                type="text"
                required
                placeholder="e.g. Ramesh K. Narayanan"
                value={formData.name}
                onChange={(e) => {
                  setOnboardError(null)
                  setFormData({ ...formData, name: e.target.value })
                }}
                className="w-full bg-slate-50 border border-slate-200 rounded-lg px-3 py-2 text-xs focus:bg-white focus:outline-hidden focus:ring-1 focus:ring-rose-500"
              />
            </div>
            <div>
              <label className="block font-semibold text-slate-700 mb-1">Permanent Account Number (PAN) *</label>
              <input
                type="text"
                required
                maxLength={10}
                placeholder="e.g. ABCPK9918F"
                value={formData.pan}
                onChange={(e) => {
                  setOnboardError(null)
                  setFormData({ ...formData, pan: e.target.value.toUpperCase().replace(/[^A-Z0-9]/g, '') })
                }}
                className={`w-full uppercase font-mono bg-slate-50 border rounded-lg px-3 py-2 text-xs focus:bg-white focus:outline-hidden focus:ring-1 ${
                  isDuplicatePan || (panUpperInput.length > 0 && !isValidPanFormat)
                    ? 'border-rose-400 focus:ring-rose-500 bg-rose-50/30'
                    : 'border-slate-200 focus:ring-rose-500'
                }`}
              />
              {panUpperInput.length > 0 && !isValidPanFormat && (
                <p className="text-[10px] text-rose-600 mt-1 font-medium">
                  Format: 5 letters, 4 digits, 1 letter (e.g. ABCPA1092F)
                </p>
              )}
            </div>
          </div>

          {/* Customer Category Preset Selector (keeps Legal Taxpayer Entity & Occupation cleanly separated) */}
          <div className="space-y-2">
            <label className="block font-bold text-[#10243E]">
              Quick Customer Category Preset
            </label>
            <div className="grid grid-cols-2 sm:grid-cols-4 gap-2">
              {[
                {
                  id: 'PRESET_SALARIED',
                  label: 'Salaried Individual',
                  desc: 'Form 16 & salary income',
                  icon: Briefcase,
                  legalType: 'INDIVIDUAL',
                  occ: 'SALARIED',
                  sources: ['salary', 'interest'],
                },
                {
                  id: 'PRESET_SHOPKEEPER',
                  label: 'Shopkeeper',
                  desc: 'Retail & Sec 44AD trade',
                  icon: Store,
                  legalType: 'INDIVIDUAL',
                  occ: 'SHOPKEEPER_RETAIL',
                  sources: ['business', 'interest'],
                },
                {
                  id: 'PRESET_MULTI',
                  label: 'Multiple Income Sources',
                  desc: 'Auto-evaluate Rule 12',
                  icon: Layers,
                  legalType: 'INDIVIDUAL',
                  occ: 'MULTI_INCOME_UNSURE',
                  sources: ['salary', 'house_property', 'capital_gains', 'interest'],
                },
                {
                  id: 'PRESET_FREELANCER',
                  label: 'Freelancer / Pro',
                  desc: 'Sec 44ADA / consultancy',
                  icon: Laptop,
                  legalType: 'INDIVIDUAL',
                  occ: 'FREELANCER_PROFESSIONAL',
                  sources: ['profession', 'interest'],
                },
                {
                  id: 'PRESET_STUDENT',
                  label: 'Student',
                  desc: 'Gigs & bank interest',
                  icon: GraduationCap,
                  legalType: 'INDIVIDUAL',
                  occ: 'STUDENT',
                  sources: ['profession', 'interest'],
                },
                {
                  id: 'PRESET_COMPANY',
                  label: 'Private Limited Co.',
                  desc: 'ITR-6 corporate preview',
                  icon: Building2,
                  legalType: 'COMPANY',
                  occ: 'BUSINESS_OWNER',
                  sources: ['business'],
                },
                {
                  id: 'PRESET_OTHER',
                  label: 'Other Categories',
                  desc: 'HUF, Firm, LLP, Trust',
                  icon: Building,
                  legalType: 'HUF',
                  occ: 'OTHER',
                  sources: ['business', 'house_property'],
                },
              ].map((preset) => {
                const PIcon = preset.icon
                const isSelectedPreset =
                  preset.id === 'PRESET_COMPANY'
                    ? formData.legalType === 'COMPANY'
                    : preset.id === 'PRESET_OTHER'
                    ? !['INDIVIDUAL', 'COMPANY'].includes(formData.legalType)
                    : formData.legalType === 'INDIVIDUAL' && formData.occupationProfile === preset.occ
                return (
                  <button
                    key={preset.id}
                    type="button"
                    onClick={() =>
                      setFormData((prev) => ({
                        ...prev,
                        legalType: preset.legalType,
                        occupationProfile: preset.occ,
                        incomeSources: preset.sources,
                        accountingBasis:
                          preset.id === 'PRESET_FREELANCER'
                            ? 'PRESUMPTIVE_44ADA'
                            : preset.id === 'PRESET_SHOPKEEPER'
                            ? 'PRESUMPTIVE_44AD'
                            : 'ACTUAL_BOOKS',
                      }))
                    }
                    className={`p-2 rounded-xl border text-left transition-colors cursor-pointer ${
                      isSelectedPreset
                        ? 'bg-blue-50 border-[#2563EB] text-[#10243E]'
                        : 'bg-white border-[#E2E8F0] hover:bg-[#F5F7FB] text-[#172B45]'
                    }`}
                  >
                    <div className="flex items-center gap-1.5">
                      <PIcon className={`w-3.5 h-3.5 shrink-0 ${isSelectedPreset ? 'text-[#2563EB]' : 'text-[#64748B]'}`} />
                      <span className="font-bold text-[11px] truncate">{preset.label}</span>
                    </div>
                    <p className="text-[10px] text-[#64748B] mt-0.5 truncate">{preset.desc}</p>
                  </button>
                )
              })}
            </div>
          </div>

          {/* Section 2: Statutory Taxpayer Identification (Separated from Occupation Profile!) */}
          <div className="p-3.5 bg-[#F5F7FB] rounded-xl border border-[#E2E8F0] space-y-3">
            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="block font-bold text-slate-800 mb-1">
                  Legal Taxpayer Entity (Section 2(31)) *
                </label>
                <select
                  value={formData.legalType}
                  onChange={(e) => setFormData({ ...formData, legalType: e.target.value })}
                  className="w-full bg-white border border-slate-300 rounded-lg px-3 py-2 text-xs font-semibold text-slate-800 focus:outline-hidden cursor-pointer"
                >
                  {LEGAL_TAXPAYER_ENTITIES.map((ent) => (
                    <option key={ent.id} value={ent.id}>
                      {ent.label} ({ent.statutorySection})
                    </option>
                  ))}
                </select>
                <p className="text-[10.5px] text-slate-500 mt-1">
                  Expected PAN 4th Character: <strong className="font-mono text-slate-700 font-bold">'{getExpectedPan4thChar(formData.legalType)}'</strong>
                </p>
              </div>

              {/* Conditional Employment/Occupation Profile for Individuals */}
              {formData.legalType === 'INDIVIDUAL' ? (
                <div>
                  <div className="flex items-center justify-between mb-1">
                    <label className="block font-bold text-slate-800">
                      Occupation / Income Profile *
                    </label>
                    <span className="text-[10px] text-teal-700 font-semibold flex items-center gap-1">
                      <Sparkles className="w-2.5 h-2.5" />
                      Rule 12 Auto-Engine
                    </span>
                  </div>
                  <select
                    value={formData.occupationProfile}
                    onChange={(e) => setFormData({ ...formData, occupationProfile: e.target.value })}
                    className="w-full bg-white border border-slate-300 rounded-lg px-3 py-2 text-xs font-semibold text-slate-800 focus:outline-hidden cursor-pointer"
                  >
                    {INDIVIDUAL_OCCUPATION_PROFILES.map((prof) => (
                      <option key={prof.id} value={prof.id}>
                        {prof.label} — {prof.defaultRecommendedItr}
                      </option>
                    ))}
                  </select>
                  <div className="mt-1.5 p-2 rounded-lg bg-teal-50/70 border border-teal-200/60 text-[11px] text-teal-900 flex items-start gap-1.5 leading-snug">
                    <Info className="w-3.5 h-3.5 text-teal-700 shrink-0 mt-0.5" />
                    <span>
                      <strong>Don't know which ITR form applies?</strong> Select <em>"Multiple Income Streams / Don't Know"</em>. CA Bharat AI will automatically analyze the client's salary, business, stocks, rentals, and directorships in Stage 6 to decide the exact legal ITR form under CBDT Rule 12.
                    </span>
                  </div>
                </div>
              ) : (
                <div>
                  <label className="block font-bold text-slate-800 mb-1">
                    Registration / CIN / Order Number
                  </label>
                  <input
                    type="text"
                    placeholder={formData.legalType === 'COMPANY' ? 'e.g. U72200KA2015PTC082910' : 'e.g. MH-MUM-2012-009182'}
                    value={formData.entityRegNo}
                    onChange={(e) => setFormData({ ...formData, entityRegNo: e.target.value })}
                    className="w-full bg-white border border-slate-300 rounded-lg px-3 py-2 text-xs font-mono"
                  />
                  <p className="text-[10.5px] text-slate-500 mt-1">
                    Official incorporation / registration number
                  </p>
                </div>
              )}
            </div>

            {/* Conditional Sub-panel: Individual Details */}
            {formData.legalType === 'INDIVIDUAL' && (
              <div className="grid grid-cols-3 gap-3 pt-2 border-t border-slate-200">
                <div>
                  <label className="block font-semibold text-slate-700 mb-1">Residential Status</label>
                  <select
                    value={formData.residentialStatus}
                    onChange={(e) => setFormData({ ...formData, residentialStatus: e.target.value })}
                    className="w-full bg-white border border-slate-200 rounded-lg px-2.5 py-1.5 text-xs cursor-pointer"
                  >
                    {RESIDENTIAL_STATUS_OPTIONS.map((res) => (
                      <option key={res.id} value={res.id}>{res.label}</option>
                    ))}
                  </select>
                </div>
                <div>
                  <label className="block font-semibold text-slate-700 mb-1">Date of Birth</label>
                  <input
                    type="date"
                    max={new Date(Date.now() - new Date().getTimezoneOffset() * 60000).toISOString().split('T')[0]}
                    value={formData.dobOrDoi}
                    onChange={(e) => setFormData({ ...formData, dobOrDoi: e.target.value })}
                    className="w-full bg-white border border-slate-200 rounded-lg px-2.5 py-1.5 text-xs"
                  />
                </div>
                <div>
                  <label className="block font-semibold text-slate-700 mb-1">Employer / Trade TAN</label>
                  <input
                    type="text"
                    maxLength={10}
                    placeholder="e.g. BLRT01928F"
                    value={formData.tan}
                    onChange={(e) => setFormData({ ...formData, tan: e.target.value.toUpperCase() })}
                    className="w-full uppercase font-mono bg-white border border-slate-200 rounded-lg px-2.5 py-1.5 text-xs"
                  />
                </div>
              </div>
            )}

            {/* Conditional Sub-panel: HUF Details */}
            {formData.legalType === 'HUF' && (
              <div className="grid grid-cols-3 gap-3 pt-2 border-t border-slate-200">
                <div>
                  <label className="block font-semibold text-slate-700 mb-1">Karta Full Legal Name *</label>
                  <input
                    type="text"
                    placeholder="e.g. Harish Chandra Singhania"
                    value={formData.kartaName}
                    onChange={(e) => setFormData({ ...formData, kartaName: e.target.value })}
                    className="w-full bg-white border border-slate-200 rounded-lg px-2.5 py-1.5 text-xs"
                  />
                </div>
                <div>
                  <label className="block font-semibold text-slate-700 mb-1">Karta Individual PAN *</label>
                  <input
                    type="text"
                    maxLength={10}
                    placeholder="e.g. AAAPH9921D"
                    value={formData.kartaPan}
                    onChange={(e) => setFormData({ ...formData, kartaPan: e.target.value.toUpperCase() })}
                    className="w-full uppercase font-mono bg-white border border-slate-200 rounded-lg px-2.5 py-1.5 text-xs"
                  />
                </div>
                <div>
                  <label className="block font-semibold text-slate-700 mb-1">HUF Deed Date</label>
                  <input
                    type="date"
                    max={new Date(Date.now() - new Date().getTimezoneOffset() * 60000).toISOString().split('T')[0]}
                    value={formData.hufDeedDate}
                    onChange={(e) => setFormData({ ...formData, hufDeedDate: e.target.value })}
                    className="w-full bg-white border border-slate-200 rounded-lg px-2.5 py-1.5 text-xs"
                  />
                </div>
              </div>
            )}

            {/* Conditional Sub-panel: Firm / LLP / Company / Trust Details */}
            {(formData.legalType === 'PARTNERSHIP_FIRM' || formData.legalType === 'LLP' || formData.legalType === 'COMPANY' || formData.legalType === 'TRUST') && (
              <div className="grid grid-cols-3 gap-3 pt-2 border-t border-slate-200">
                <div>
                  <label className="block font-semibold text-slate-700 mb-1">Responsible Person / Authorised Rep *</label>
                  <input
                    type="text"
                    placeholder="e.g. Rajesh Khade (Director / Partner)"
                    value={formData.responsiblePersonName}
                    onChange={(e) => setFormData({ ...formData, responsiblePersonName: e.target.value })}
                    className="w-full bg-white border border-slate-200 rounded-lg px-2.5 py-1.5 text-xs"
                  />
                </div>
                <div>
                  <label className="block font-semibold text-slate-700 mb-1">Responsible Person PAN</label>
                  <input
                    type="text"
                    maxLength={10}
                    placeholder="e.g. ABCPK1234D"
                    value={formData.responsiblePersonPan}
                    onChange={(e) => setFormData({ ...formData, responsiblePersonPan: e.target.value.toUpperCase() })}
                    className="w-full uppercase font-mono bg-white border border-slate-200 rounded-lg px-2.5 py-1.5 text-xs"
                  />
                </div>
                <div>
                  <label className="block font-semibold text-slate-700 mb-1">Registered Office Address</label>
                  <input
                    type="text"
                    placeholder="e.g. Suite 401, Nariman Point, Mumbai"
                    value={formData.registeredOffice}
                    onChange={(e) => setFormData({ ...formData, registeredOffice: e.target.value })}
                    className="w-full bg-white border border-slate-200 rounded-lg px-2.5 py-1.5 text-xs"
                  />
                </div>
              </div>
            )}

            {/* Conditional Business / Freelancer Fields (when Shopkeeper, Business, Freelancer or Student) */}
            {formData.legalType === 'INDIVIDUAL' && ['SHOPKEEPER_RETAIL', 'BUSINESS_OWNER', 'FREELANCER_PROFESSIONAL', 'STUDENT'].includes(formData.occupationProfile) && (
              <div className="grid grid-cols-3 gap-3 pt-2 border-t border-slate-200">
                <div>
                  <label className="block font-semibold text-slate-700 mb-1">
                    {formData.occupationProfile === 'STUDENT' || formData.occupationProfile === 'FREELANCER_PROFESSIONAL' ? 'Practice / Freelance Trade Name' : 'Shop / Business Name'}
                  </label>
                  <input
                    type="text"
                    placeholder="e.g. Shri Ganesh Kirana Store"
                    value={formData.employer}
                    onChange={(e) => setFormData({ ...formData, employer: e.target.value })}
                    className="w-full bg-white border border-slate-200 rounded-lg px-2.5 py-1.5 text-xs"
                  />
                </div>
                <div>
                  <label className="block font-semibold text-slate-700 mb-1">Books / Presumptive Basis</label>
                  <select
                    value={formData.accountingBasis}
                    onChange={(e) => setFormData({ ...formData, accountingBasis: e.target.value })}
                    className="w-full bg-white border border-slate-200 rounded-lg px-2.5 py-1.5 text-xs cursor-pointer"
                  >
                    <option value="ACTUAL_BOOKS">Actual Books (P&amp;L Maintained)</option>
                    <option value="PRESUMPTIVE_44AD">Section 44AD (Retail / Business)</option>
                    <option value="PRESUMPTIVE_44ADA">Section 44ADA (Professionals)</option>
                  </select>
                </div>
                <div>
                  <label className="block font-semibold text-slate-700 mb-1">GSTIN / Udyam (Optional)</label>
                  <input
                    type="text"
                    placeholder="e.g. 27ABCDE1234F1Z5"
                    value={formData.gstin}
                    onChange={(e) => setFormData({ ...formData, gstin: e.target.value.toUpperCase() })}
                    className="w-full uppercase font-mono bg-white border border-slate-200 rounded-lg px-2.5 py-1.5 text-xs"
                  />
                </div>
              </div>
            )}

            {/* Assessment Year & Income Source Selection */}
            <div className="grid grid-cols-1 sm:grid-cols-3 gap-3 pt-2 border-t border-slate-200">
              <div>
                <label className="block font-semibold text-slate-700 mb-1">Assessment Year *</label>
                <select
                  value={formData.assessmentYear}
                  onChange={(e) => setFormData({ ...formData, assessmentYear: e.target.value })}
                  className="w-full bg-white border border-slate-300 rounded-lg px-2.5 py-1.5 text-xs font-semibold cursor-pointer"
                >
                  <option value="AY 2026-27">AY 2026-27 (FY 2025-26)</option>
                  <option value="AY 2025-26">AY 2025-26 (FY 2024-25)</option>
                  <option value="AY 2024-25">AY 2024-25 (FY 2023-24)</option>
                </select>
              </div>
              <div className="sm:col-span-2">
                <label className="block font-semibold text-slate-700 mb-1">Declared Income Sources (Tailors Document Checklist)</label>
                <div className="flex flex-wrap gap-2">
                  {[
                    { id: 'salary', label: 'Salary' },
                    { id: 'house_property', label: 'House Property' },
                    { id: 'business', label: 'Business / Retail' },
                    { id: 'profession', label: 'Freelance / Profession' },
                    { id: 'capital_gains', label: 'Capital Gains' },
                    { id: 'interest', label: 'Bank Interest' },
                  ].map((src) => {
                    const checked = (formData.incomeSources || []).includes(src.id)
                    return (
                      <label
                        key={src.id}
                        className={`inline-flex items-center gap-1.5 px-2.5 py-1 rounded-lg border text-[11px] font-medium cursor-pointer ${
                          checked ? 'bg-blue-50 border-[#2563EB] text-[#142B4A]' : 'bg-white border-slate-200 text-slate-600'
                        }`}
                      >
                        <input
                          type="checkbox"
                          checked={checked}
                          onChange={(e) => {
                            const curr = new Set(formData.incomeSources || [])
                            if (e.target.checked) curr.add(src.id)
                            else curr.delete(src.id)
                            setFormData({ ...formData, incomeSources: Array.from(curr) })
                          }}
                          className="accent-[#2563EB]"
                        />
                        <span>{src.label}</span>
                      </label>
                    )
                  })}
                </div>
              </div>
            </div>
          </div>

          {/* Section 3: Contact & Service Assignment */}
          <div className="grid grid-cols-3 gap-3">
            <div>
              <label className="block font-semibold text-slate-700 mb-1">Email Address</label>
              <input
                type="email"
                placeholder="client@domain.com"
                value={formData.email}
                onChange={(e) => setFormData({ ...formData, email: e.target.value })}
                className="w-full bg-slate-50 border border-slate-200 rounded-lg px-3 py-2 text-xs focus:bg-white"
              />
            </div>
            <div>
              <label className="block font-semibold text-slate-700 mb-1">Mobile Number (WhatsApp)</label>
              <input
                type="tel"
                placeholder="+91 98200 12345"
                value={formData.phone}
                onChange={(e) => setFormData({ ...formData, phone: e.target.value })}
                className="w-full bg-slate-50 border border-slate-200 rounded-lg px-3 py-2 text-xs focus:bg-white"
              />
            </div>
            <div>
              <label className="block font-semibold text-slate-700 mb-1">Client Engagement Type</label>
              <select
                value={formData.isExistingClient ? 'EXISTING' : 'NEW'}
                onChange={(e) => setFormData({ ...formData, isExistingClient: e.target.value === 'EXISTING' })}
                className="w-full bg-slate-50 border border-slate-200 rounded-lg px-3 py-2 text-xs cursor-pointer font-medium"
              >
                <option value="NEW">New Taxpayer Client</option>
                <option value="EXISTING">Existing / Retaining Client</option>
              </select>
            </div>
          </div>

          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block font-semibold text-slate-700 mb-1">Requested Service</label>
              <select
                value={formData.requestedService}
                onChange={(e) => setFormData({ ...formData, requestedService: e.target.value })}
                className="w-full bg-slate-50 border border-slate-200 rounded-lg px-3 py-2 text-xs cursor-pointer"
              >
                {REQUESTED_SERVICES.map((srv) => (
                  <option key={srv.id} value={srv.id}>{srv.label}</option>
                ))}
              </select>
            </div>
            <div>
              <label className="block font-semibold text-slate-700 mb-1">Assigned CA Partner</label>
              <select
                value={formData.assignedPartner}
                onChange={(e) => setFormData({ ...formData, assignedPartner: e.target.value })}
                className="w-full bg-slate-50 border border-slate-200 rounded-lg px-3 py-2 text-xs cursor-pointer"
              >
                <option value="CA Rajesh Sharma (Partner)">CA Rajesh Sharma (FCA #049281)</option>
              </select>
            </div>
          </div>

          <div className="p-3 rounded-lg bg-[#F5F7FB] border border-slate-200 flex items-start gap-2.5">
            <input
              id="dpdp-consent-check"
              type="checkbox"
              checked={Boolean(formData.dpdpConsentAccepted)}
              onChange={(e) => setFormData({ ...formData, dpdpConsentAccepted: e.target.checked })}
              className="mt-0.5 accent-[#2563EB]"
            />
            <label htmlFor="dpdp-consent-check" className="text-[11px] text-slate-700 leading-snug cursor-pointer">
              <strong>Customer Data Processing Consent & Empty Financial Guarantee:</strong> Record explicit DPDP Act 2023 processing authorization. Newly created cases always start with empty financial values (₹0 / None) until documents are extracted and verified.
            </label>
          </div>

          <div className="p-3 rounded-lg bg-amber-50/70 border border-amber-200 flex items-start gap-2.5">
            <input
              id="synthetic-demo-check"
              data-testid="onboard-synthetic-checkbox"
              type="checkbox"
              checked={Boolean(formData.isSyntheticDemo)}
              onChange={(e) => setFormData({ ...formData, isSyntheticDemo: e.target.checked })}
              className="mt-0.5 accent-amber-600"
            />
            <label htmlFor="synthetic-demo-check" className="text-[11px] text-amber-950 leading-snug cursor-pointer">
              <strong>Synthetic Test / Demo Taxpayer Profile:</strong> Flag this profile as synthetic test data (stamps all ITR PDFs as <span className="font-mono">DEMO DATA — NOT FOR FILING</span> and blocks live government portal JSON export).
            </label>
          </div>

          <div className="flex items-center justify-between pt-3 border-t border-slate-100">
            <span className="text-[11px] text-slate-500">
              * Automatically builds tailored document checklist for {formData.assessmentYear}.
            </span>
            <div className="flex items-center gap-2">
              <button
                type="button"
                onClick={() => setIsAddClientOpen(false)}
                className="px-3.5 py-2 rounded-lg text-slate-600 hover:bg-slate-100 font-medium transition-colors cursor-pointer"
              >
                Cancel
              </button>
              <button
                type="submit"
                disabled={isDuplicatePan || isOnboardingSubmit}
                className="px-4 py-2 rounded-lg bg-rose-600 hover:bg-rose-700 disabled:opacity-50 text-white font-semibold shadow-xs transition-all active:scale-98 cursor-pointer flex items-center gap-1.5"
              >
                <Sparkles className="w-3.5 h-3.5" />
                <span>{isOnboardingSubmit ? 'Saving Taxpayer...' : 'Onboard & Open Discovery'}</span>
              </button>
            </div>
          </div>
        </form>
      </Modal>

      {/* MODAL: EDIT TAXPAYER PROFILE */}
      <Modal
        isOpen={isEditClientOpen}
        onClose={() => setIsEditClientOpen(false)}
        title={`Edit Taxpayer Profile: ${editFormData.name}`}
        subtitle={`Fictional Demo Entity • PAN: ${editFormData.pan}`}
        maxWidth="max-w-xl"
      >
        <form onSubmit={handleUpdateClient} className="space-y-4 text-xs">
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block font-semibold text-slate-700 mb-1">Full Name *</label>
              <input
                type="text"
                required
                value={editFormData.name}
                onChange={(e) => setEditFormData({ ...editFormData, name: e.target.value })}
                className="w-full bg-slate-50 border border-slate-200 rounded-lg px-3 py-2 text-xs focus:bg-white focus:outline-hidden focus:ring-1 focus:ring-teal-600"
              />
            </div>
            <div>
              <label className="block font-semibold text-slate-700 mb-1">PAN (Fictional Demo Identifier) *</label>
              <input
                type="text"
                required
                maxLength={10}
                value={editFormData.pan}
                onChange={(e) => setEditFormData({ ...editFormData, pan: e.target.value.toUpperCase() })}
                className="w-full uppercase font-mono bg-slate-50 border border-slate-200 rounded-lg px-3 py-2 text-xs focus:bg-white focus:outline-hidden focus:ring-1 focus:ring-teal-600"
              />
            </div>
          </div>

          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block font-semibold text-slate-700 mb-1">Email Address</label>
              <input
                type="email"
                value={editFormData.email}
                onChange={(e) => setEditFormData({ ...editFormData, email: e.target.value })}
                className="w-full bg-slate-50 border border-slate-200 rounded-lg px-3 py-2 text-xs focus:bg-white focus:outline-hidden focus:ring-1 focus:ring-teal-600"
              />
            </div>
            <div>
              <label className="block font-semibold text-slate-700 mb-1">Mobile Number</label>
              <input
                type="tel"
                value={editFormData.phone}
                onChange={(e) => setEditFormData({ ...editFormData, phone: e.target.value })}
                className="w-full bg-slate-50 border border-slate-200 rounded-lg px-3 py-2 text-xs focus:bg-white focus:outline-hidden focus:ring-1 focus:ring-teal-600"
              />
            </div>
          </div>

          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block font-semibold text-slate-700 mb-1">Taxpayer Category (Sec 2(31))</label>
              <select
                value={editFormData.category}
                onChange={(e) => setEditFormData({ ...editFormData, category: e.target.value })}
                className="w-full bg-slate-50 border border-slate-200 rounded-lg px-3 py-2 text-xs focus:outline-hidden cursor-pointer"
              >
                {ENTITY_GROUPS.map((group) => {
                  const groupCategories = STATUTORY_TAXPAYER_CATEGORIES.filter((c) => c.groupId === group.id)
                  return (
                    <optgroup key={group.id} label={group.label}>
                      {groupCategories.map((c) => (
                        <option key={c.id} value={c.category}>
                          {c.category} • {c.recommendedItr}
                        </option>
                      ))}
                    </optgroup>
                  )
                })}
              </select>
            </div>
            <div>
              <label className="block font-semibold text-slate-700 mb-1">Advisory Tier</label>
              <select
                value={editFormData.tier}
                onChange={(e) => setEditFormData({ ...editFormData, tier: e.target.value })}
                className="w-full bg-slate-50 border border-slate-200 rounded-lg px-3 py-2 text-xs focus:outline-hidden cursor-pointer"
              >
                <option value="Silver">Silver</option>
                <option value="Gold">Gold</option>
                <option value="Platinum">Platinum</option>
              </select>
            </div>
          </div>

          {/* Statutory Entity Guidance */}
          {(() => {
            const cat = getCategoryDetails(editFormData.category)
            return (
              <div className="bg-slate-50 border border-slate-200 rounded-lg p-2.5 text-[11px] space-y-1">
                <div className="flex items-center justify-between font-semibold text-slate-900">
                  <span>Statutory Authority: {cat.statutorySection}</span>
                  <span className="px-2 py-0.5 rounded font-mono font-bold bg-blue-100 text-blue-800 text-[10px]">
                    Recommended: {cat.recommendedItr}
                  </span>
                </div>
                <p className="text-slate-500 text-[10.5px]">
                  {cat.governingRules}
                </p>
              </div>
            )
          })()}

          <div>
            <label className="block font-semibold text-slate-700 mb-1">Employer / Business Name</label>
            <input
              type="text"
              value={editFormData.employer || ''}
              onChange={(e) => setEditFormData({ ...editFormData, employer: e.target.value })}
              className="w-full bg-slate-50 border border-slate-200 rounded-lg px-3 py-2 text-xs focus:bg-white focus:outline-hidden focus:ring-1 focus:ring-teal-600"
            />
          </div>

          <div className="flex items-center justify-end gap-2 pt-2 border-t border-slate-100">
            <button
              type="button"
              onClick={() => setIsEditClientOpen(false)}
              className="px-3 py-2 rounded-lg text-slate-600 hover:bg-slate-100 font-medium transition-colors cursor-pointer"
            >
              Cancel
            </button>
            <button
              type="submit"
              className="px-4 py-2 rounded-lg bg-blue-600 hover:bg-blue-500 text-white font-semibold shadow-xs transition-all active:scale-98 cursor-pointer"
            >
              Save Changes
            </button>
          </div>
        </form>
      </Modal>

      {/* MODAL: CLIENT DETAILS DRAWER */}
      {selectedClientForView && (
        <Modal
          isOpen={isClientDetailsOpen}
          onClose={() => setIsClientDetailsOpen(false)}
          title={`Taxpayer Master Record: ${selectedClientForView.name}`}
          subtitle={`PAN: ${selectedClientForView.pan} • Active AY: ${selectedClientForView.activeAY}`}
          maxWidth="max-w-2xl"
        >
          <div className="space-y-4 text-xs">
            <div className="flex items-center gap-3 p-3 bg-slate-50 rounded-xl border border-slate-200">
              <img
                src={selectedClientForView.avatar}
                alt=""
                className="w-12 h-12 rounded-full object-cover border border-slate-200 shrink-0"
              />
              <div className="flex-1 min-w-0">
                <h4 className="text-sm font-bold text-slate-900">{selectedClientForView.name}</h4>
                <p className="text-slate-500 font-mono text-[11px]">{selectedClientForView.pan} • Aadhaar (Last 4): {selectedClientForView.aadhaarLast4}</p>
                <p className="text-slate-600 text-[11px] mt-0.5">{selectedClientForView.category}</p>
              </div>
              <Badge variant={selectedClientForView.tier === 'Platinum' ? 'purple' : 'teal'}>
                {selectedClientForView.tier} Tier
              </Badge>
            </div>

            <div className="grid grid-cols-2 gap-3">
              <div className="p-3 bg-white rounded-lg border border-slate-200">
                <span className="text-[10px] uppercase font-semibold text-slate-400">Contact Details</span>
                <p className="text-slate-800 font-medium mt-1">{selectedClientForView.email}</p>
                <p className="text-slate-600">{selectedClientForView.phone}</p>
                <p className="text-slate-500 text-[11px] mt-1">{selectedClientForView.address}</p>
              </div>
              <div className="p-3 bg-white rounded-lg border border-slate-200">
                <span className="text-[10px] uppercase font-semibold text-slate-400">Employer & Case Context</span>
                <p className="text-slate-800 font-medium mt-1">{selectedClientForView.employer}</p>
                <p className="text-slate-600">Assigned: {selectedClientForView.assignedTo}</p>
                <p className="text-slate-500 text-[11px] mt-1">Target Form: {selectedClientForView.itrType}</p>
              </div>
            </div>

            <div className="border-t border-slate-100 pt-3">
              <span className="text-[10px] uppercase font-semibold text-slate-400 block mb-2">
                Assessment Year History
              </span>
              <div className="space-y-2">
                <div className="p-2.5 rounded-lg border border-teal-200 bg-teal-50/50 flex items-center justify-between">
                  <div>
                    <span className="font-bold text-teal-900">AY 2025-26 (Active Case)</span>
                    <p className="text-[11px] text-teal-700">Form: {selectedClientForView.itrType} • Status: {selectedClientForView.status}</p>
                  </div>
                  <div className="flex items-center gap-1.5">
                    <button
                      onClick={() => {
                        setSelectedClientForDiscovery(selectedClientForView)
                        setIsClientDetailsOpen(false)
                        setIsTaxDiscoveryOpen(true)
                      }}
                      className="px-2.5 py-1 rounded bg-rose-600 hover:bg-rose-700 text-white font-semibold text-[11px] cursor-pointer active:scale-98 transition-all flex items-center gap-1 shadow-2xs"
                    >
                      <Sparkles className="w-3 h-3" />
                      <span>Tax Discovery</span>
                    </button>
                    <button
                      onClick={() => {
                        setActiveClientId(selectedClientForView.id)
                        setIsClientDetailsOpen(false)
                      }}
                      className="px-2.5 py-1 rounded bg-blue-600 hover:bg-blue-500 text-white font-semibold text-[11px] cursor-pointer active:scale-98 transition-all"
                    >
                      Open Workspace
                    </button>
                  </div>
                </div>

                {selectedClientForView?.isBackendSynced || selectedClientForView?.isSyntheticDemo ? (
                  <div className="p-2.5 rounded-lg border border-slate-200 bg-slate-50 text-slate-500 text-[11px]">
                    No prior-year archived return record uploaded for this taxpayer profile.
                  </div>
                ) : (
                  <div className="p-2.5 rounded-lg border border-slate-200 bg-slate-50 flex items-center justify-between text-slate-500">
                    <div>
                      <span className="font-semibold text-slate-800">AY 2024-25 (Prior Year)</span>
                      <p className="text-[11px]">Offline sample archive record</p>
                    </div>
                    <span className="text-[10px] font-semibold px-2 py-0.5 rounded bg-emerald-100 text-emerald-800">
                      Preview ✓
                    </span>
                  </div>
                )}
              </div>
            </div>

            <div className="flex justify-end pt-2">
              <button
                onClick={() => setIsClientDetailsOpen(false)}
                className="px-3.5 py-1.5 rounded-lg bg-slate-100 hover:bg-slate-200 text-slate-700 font-medium cursor-pointer"
              >
                Close
              </button>
            </div>
          </div>
        </Modal>
      )}

      {/* MODAL: ADD TEAM MEMBER */}
      <Modal
        isOpen={isAddTeamMemberOpen}
        onClose={() => setIsAddTeamMemberOpen(false)}
        title="Provision CA Firm Team Member"
        subtitle="Create a backend-authenticated CA Staff preparer or co-Partner seat"
        maxWidth="max-w-md"
      >
        <form
          onSubmit={async (e) => {
            e.preventDefault()
            setStaffFormError(null)
            if (!staffForm.full_name.trim() || !staffForm.email.trim() || staffForm.password.length < 8) {
              setStaffFormError('Enter name, firm email, and a password of at least 8 characters.')
              return
            }
            setIsCreatingStaff(true)
            try {
              await addFirmStaffMember({
                fullName: staffForm.full_name.trim(),
                email: staffForm.email.trim(),
                password: staffForm.password,
                role: staffForm.role,
              })
              setIsAddTeamMemberOpen(false)
            } catch (err) {
              setStaffFormError(err?.message || 'Unable to provision team account.')
            } finally {
              setIsCreatingStaff(false)
            }
          }}
          className="space-y-3 text-xs"
        >
          {staffFormError && (
            <div className="p-2.5 rounded-lg bg-rose-50 border border-rose-200 text-rose-800 text-[11px]">
              {staffFormError}
            </div>
          )}
          <div>
            <label className="block font-semibold text-slate-700 mb-1">Full Name</label>
            <input
              type="text"
              required
              value={staffForm.full_name}
              onChange={(e) => setStaffForm((p) => ({ ...p, full_name: e.target.value }))}
              placeholder="e.g. Riya Kulkarni (Associate)"
              className="w-full bg-slate-50 border border-slate-200 rounded-lg px-3 py-2 text-xs focus:outline-hidden"
            />
          </div>
          <div>
            <label className="block font-semibold text-slate-700 mb-1">Firm Email</label>
            <input
              type="email"
              required
              value={staffForm.email}
              onChange={(e) => setStaffForm((p) => ({ ...p, email: e.target.value }))}
              placeholder="riya@firm.in"
              className="w-full bg-slate-50 border border-slate-200 rounded-lg px-3 py-2 text-xs focus:outline-hidden"
            />
          </div>
          <div>
            <label className="block font-semibold text-slate-700 mb-1">Initial Password (min 8 chars)</label>
            <input
              type="password"
              required
              value={staffForm.password}
              onChange={(e) => setStaffForm((p) => ({ ...p, password: e.target.value }))}
              placeholder="Create temporary password"
              className="w-full bg-slate-50 border border-slate-200 rounded-lg px-3 py-2 text-xs focus:outline-hidden"
            />
          </div>
          <div>
            <label className="block font-semibold text-slate-700 mb-1">Role & Authority</label>
            <select
              value={staffForm.role}
              onChange={(e) => setStaffForm((p) => ({ ...p, role: e.target.value }))}
              className="w-full bg-slate-50 border border-slate-200 rounded-lg px-3 py-2 text-xs focus:outline-hidden cursor-pointer"
            >
              <option value="CA_STAFF">CA Staff (Preparer — Scoped to Assigned Cases)</option>
              <option value="CA_PARTNER">CA Partner (Full Firm & Sign-Off Authority)</option>
            </select>
          </div>
            <div className="flex justify-end gap-2 pt-2 border-t border-slate-100">
              <button
                type="button"
                onClick={() => setIsAddTeamMemberOpen(false)}
                className="px-3 py-1.5 rounded-lg text-slate-600 hover:bg-slate-100"
              >
                Cancel
              </button>
              <button
                type="submit"
                disabled={isCreatingStaff}
                className="px-3.5 py-1.5 rounded-lg bg-slate-900 hover:bg-slate-800 text-white font-semibold cursor-pointer active:scale-98 transition-all disabled:opacity-50"
              >
                {isCreatingStaff ? 'Creating...' : 'Create Staff Account'}
              </button>
            </div>
        </form>
      </Modal>

      {/* MODAL: EDIT TEAM MEMBER */}
      <Modal
        isOpen={Boolean(editingStaffMember)}
        onClose={() => setEditingStaffMember(null)}
        title="Update CA Firm Team Member"
        subtitle={editingStaffMember ? `Modify role, profile, or access for ${editingStaffMember.email}` : ''}
        maxWidth="max-w-md"
      >
        <form
          onSubmit={async (e) => {
            e.preventDefault()
            if (!editingStaffMember || !updateFirmStaffMember) return
            setEditStaffError(null)
            if (!editStaffForm.full_name.trim()) {
              setEditStaffError('Full name is required.')
              return
            }
            setIsUpdatingStaff(true)
            try {
              await updateFirmStaffMember(editingStaffMember.id, {
                full_name: editStaffForm.full_name.trim(),
                role: editStaffForm.role,
                is_active: editStaffForm.is_active,
                phone: editStaffForm.phone.trim(),
                icai_membership_no: editStaffForm.icai_membership_no.trim(),
              })
              setStaffRosterFeedback(`Updated team member ${editStaffForm.full_name.trim()}.`)
              setEditingStaffMember(null)
            } catch (err) {
              setEditStaffError(err?.message || 'Unable to update team account.')
            } finally {
              setIsUpdatingStaff(false)
            }
          }}
          className="space-y-3 text-xs"
        >
          {editStaffError && (
            <div className="p-2.5 rounded-lg bg-rose-50 border border-rose-200 text-rose-800 text-[11px]">
              {editStaffError}
            </div>
          )}
          <div>
            <label className="block font-semibold text-slate-700 mb-1">Full Name</label>
            <input
              type="text"
              required
              value={editStaffForm.full_name}
              onChange={(e) => setEditStaffForm((p) => ({ ...p, full_name: e.target.value }))}
              className="w-full bg-slate-50 border border-slate-200 rounded-lg px-3 py-2 text-xs focus:outline-hidden"
            />
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block font-semibold text-slate-700 mb-1">Phone</label>
              <input
                type="text"
                value={editStaffForm.phone}
                onChange={(e) => setEditStaffForm((p) => ({ ...p, phone: e.target.value }))}
                placeholder="Optional"
                className="w-full bg-slate-50 border border-slate-200 rounded-lg px-3 py-2 text-xs focus:outline-hidden"
              />
            </div>
            <div>
              <label className="block font-semibold text-slate-700 mb-1">ICAI Membership No</label>
              <input
                type="text"
                value={editStaffForm.icai_membership_no}
                onChange={(e) => setEditStaffForm((p) => ({ ...p, icai_membership_no: e.target.value }))}
                placeholder="Optional"
                className="w-full bg-slate-50 border border-slate-200 rounded-lg px-3 py-2 text-xs focus:outline-hidden"
              />
            </div>
          </div>
          <div>
            <label className="block font-semibold text-slate-700 mb-1">Role &amp; Authority</label>
            <select
              value={editStaffForm.role}
              onChange={(e) => setEditStaffForm((p) => ({ ...p, role: e.target.value }))}
              className="w-full bg-slate-50 border border-slate-200 rounded-lg px-3 py-2 text-xs focus:outline-hidden cursor-pointer"
            >
              <option value="CA_STAFF">CA Staff (Preparer — Scoped to Assigned Cases)</option>
              <option value="CA_PARTNER">CA Partner (Full Firm &amp; Sign-Off Authority)</option>
            </select>
          </div>
          <label className="flex items-center gap-2 pt-1 cursor-pointer select-none">
            <input
              type="checkbox"
              checked={editStaffForm.is_active}
              onChange={(e) => setEditStaffForm((p) => ({ ...p, is_active: e.target.checked }))}
              className="rounded border-slate-300"
            />
            <span className="font-medium text-slate-700">Account Active (can sign in to firm workspace)</span>
          </label>
          <div className="flex justify-end gap-2 pt-2 border-t border-slate-100">
            <button
              type="button"
              onClick={() => setEditingStaffMember(null)}
              className="px-3 py-1.5 rounded-lg text-slate-600 hover:bg-slate-100"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={isUpdatingStaff}
              className="px-3.5 py-1.5 rounded-lg bg-slate-900 hover:bg-slate-800 text-white font-semibold cursor-pointer active:scale-98 transition-all disabled:opacity-50"
            >
              {isUpdatingStaff ? 'Saving...' : 'Save User Changes'}
            </button>
          </div>
        </form>
      </Modal>

      {/* MODAL: CLIENT PORTAL INVITE */}
      <Modal
        isOpen={Boolean(inviteModalClient)}
        onClose={() => setInviteModalClient(null)}
        title="Invite Client to Secure Portal"
        subtitle={
          inviteModalClient
            ? `Generate a single-use Client Portal activation link for ${inviteModalClient.name} (${inviteModalClient.pan})`
            : ''
        }
        maxWidth="max-w-md"
      >
        <div className="space-y-3 text-xs">
          {inviteError && (
            <div className="p-2.5 rounded-lg bg-rose-50 border border-rose-200 text-rose-800 text-[11px]">
              {inviteError}
            </div>
          )}

          {!inviteResult ? (
            <form
              onSubmit={async (e) => {
                e.preventDefault()
                if (!inviteModalClient) return
                setInviteError(null)
                setIsSendingInvite(true)
                try {
                  const res = await inviteClientPortal(inviteModalClient.id, {
                    email: inviteEmail.trim() || undefined,
                  })
                  setInviteResult(res)
                } catch (err) {
                  setInviteError(err?.message || 'Unable to generate client portal invitation.')
                } finally {
                  setIsSendingInvite(false)
                }
              }}
              className="space-y-3"
            >
              <div>
                <label className="block font-semibold text-slate-700 mb-1">Client Email Address</label>
                <input
                  type="email"
                  required
                  value={inviteEmail}
                  onChange={(e) => setInviteEmail(e.target.value)}
                  placeholder="client@example.com"
                  className="w-full bg-slate-50 border border-slate-200 rounded-lg px-3 py-2 text-xs focus:outline-hidden"
                />
              </div>
              <p className="text-[11px] text-slate-500">
                The client will activate their password, review DPDP consent, confirm bank details, and view their tax summary — without seeing internal CA notes.
              </p>
              <div className="flex justify-end gap-2 pt-2 border-t border-slate-100">
                <button
                  type="button"
                  onClick={() => setInviteModalClient(null)}
                  className="px-3 py-1.5 rounded-lg text-slate-600 hover:bg-slate-100"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={isSendingInvite}
                  className="px-3.5 py-1.5 rounded-lg bg-indigo-600 hover:bg-indigo-700 text-white font-semibold cursor-pointer disabled:opacity-50"
                >
                  {isSendingInvite ? 'Generating Link...' : 'Generate Invite Link'}
                </button>
              </div>
            </form>
          ) : (
            <div className="space-y-3">
              <div className="p-3 rounded-lg bg-emerald-50 border border-emerald-200 text-emerald-900">
                <p className="font-semibold">Single-Use Invitation Ready</p>
                <p className="text-[11px] mt-0.5 text-emerald-700">
                  Share this link directly with {inviteModalClient?.name}. It expires once activated.
                </p>
              </div>
              <div className="p-2.5 rounded-lg bg-slate-50 border border-slate-200 font-mono text-[11px] break-all text-slate-800">
                {`${typeof window !== 'undefined' ? window.location.origin : ''}/invite/${inviteResult.invite_token}`}
              </div>
              <div className="flex justify-end gap-2 pt-2 border-t border-slate-100">
                <button
                  type="button"
                  onClick={() => {
                    const link = `${typeof window !== 'undefined' ? window.location.origin : ''}/invite/${inviteResult.invite_token}`
                    if (navigator?.clipboard?.writeText) {
                      navigator.clipboard.writeText(link)
                    }
                    setCopiedInviteLink(true)
                    setTimeout(() => setCopiedInviteLink(false), 2000)
                  }}
                  className="px-3 py-1.5 rounded-lg bg-slate-900 hover:bg-slate-800 text-white font-semibold flex items-center gap-1.5 cursor-pointer"
                >
                  {copiedInviteLink ? <Check className="w-3.5 h-3.5 text-emerald-400" /> : <Copy className="w-3.5 h-3.5" />}
                  <span>{copiedInviteLink ? 'Copied!' : 'Copy Invite Link'}</span>
                </button>
                <button
                  type="button"
                  onClick={() => setInviteModalClient(null)}
                  className="px-3 py-1.5 rounded-lg bg-slate-100 hover:bg-slate-200 text-slate-700 font-medium"
                >
                  Done
                </button>
              </div>
            </div>
          )}
        </div>
      </Modal>

      {/* STEP 1: CLIENT TAX DISCOVERY & INTAKE WORKSPACE */}
      {selectedClientForDiscovery && (
        <ClientTaxDiscoveryWorkspace
          client={selectedClientForDiscovery}
          isOpen={isTaxDiscoveryOpen}
          onClose={() => {
            setIsTaxDiscoveryOpen(false)
            setSelectedClientForDiscovery(null)
          }}
        />
      )}

      {/* MODAL: PARTNER-CONFIRMED PERMANENT CUSTOMER DELETION */}
      <Modal
        isOpen={Boolean(purgeModalClient)}
        onClose={() => setPurgeModalClient(null)}
        title="Archive or Permanently Delete Customer"
        subtitle={purgeModalClient ? `${purgeModalClient.name} (${purgeModalClient.pan}) • Irreversible local vault cleanup` : ''}
        maxWidth="max-w-lg"
      >
        {purgeModalClient && (
          <div className="space-y-3.5 text-xs">
            <div className="p-3 rounded-xl bg-amber-50 border border-amber-200 text-amber-900 space-y-1">
              <p className="font-bold">Recommended Alternative: Archive Instead of Deleting</p>
              <p className="text-[11px] leading-relaxed">
                Archiving hides the taxpayer from active work queues while keeping 100% of uploaded PDFs, Excel workpapers, tax computations, and audit logs safely for the statutory retention period (6–8 years).
              </p>
            </div>

            {purgeImpact && (
              <div className="grid grid-cols-2 sm:grid-cols-4 gap-2 text-center">
                <div className="p-2 rounded-lg bg-slate-50 border border-slate-200">
                  <span className="text-[10px] text-slate-500 block">Uploaded Docs</span>
                  <span className="font-bold text-slate-900">{purgeImpact.docs_count}</span>
                </div>
                <div className="p-2 rounded-lg bg-slate-50 border border-slate-200">
                  <span className="text-[10px] text-slate-500 block">Generated Files</span>
                  <span className="font-bold text-slate-900">{purgeImpact.artifacts_count}</span>
                </div>
                <div className="p-2 rounded-lg bg-slate-50 border border-slate-200">
                  <span className="text-[10px] text-slate-500 block">Tax Runs</span>
                  <span className="font-bold text-slate-900">{purgeImpact.computations_count}</span>
                </div>
                <div className="p-2 rounded-lg bg-slate-50 border border-slate-200">
                  <span className="text-[10px] text-slate-500 block">Legal Holds</span>
                  <span className={`font-bold ${purgeImpact.legal_hold_docs_count > 0 ? 'text-rose-700' : 'text-emerald-700'}`}>
                    {purgeImpact.legal_hold_docs_count}
                  </span>
                </div>
              </div>
            )}

            {purgeImpact?.legal_hold_docs_count > 0 && (
              <div className="p-2.5 rounded-lg bg-rose-50 border border-rose-200 text-rose-800 text-[11px]">
                <strong>Deletion Blocked (Legal Hold Active):</strong> {purgeImpact.legal_hold_docs_count} document(s) are locked under Legal Hold ({(purgeImpact.legal_hold_filenames || []).join(', ')}).
              </div>
            )}

            {purgeError && (
              <div className="p-2.5 rounded-lg bg-rose-50 border border-rose-200 text-rose-800 text-[11px]">
                {purgeError}
              </div>
            )}

            <label className="flex items-start gap-2 cursor-pointer select-none pt-1">
              <input
                type="checkbox"
                checked={purgeConfirmChecked}
                onChange={(e) => setPurgeConfirmChecked(e.target.checked)}
                className="mt-0.5 rounded border-slate-300"
              />
              <span className="text-slate-700">
                I confirm as an authorized <strong>CA Partner</strong> to permanently erase all local files, database records, and computations for <strong>{purgeModalClient.name}</strong> (an audit log entry of deletion will be preserved).
              </span>
            </label>

            {purgeImpact?.filed_or_verified_cases_count > 0 && (
              <label className="flex items-start gap-2 cursor-pointer select-none text-rose-800 bg-rose-50 p-2 rounded-lg border border-rose-200">
                <input
                  type="checkbox"
                  checked={purgeForceFiledChecked}
                  onChange={(e) => setPurgeForceFiledChecked(e.target.checked)}
                  className="mt-0.5 rounded border-rose-400"
                />
                <span>
                  This customer has <strong>{purgeImpact.filed_or_verified_cases_count}</strong> submitted/verified ITR filing(s). Confirm Partner override to purge statutory records anyway (take a backup first).
                </span>
              </label>
            )}

            <div className="flex flex-wrap justify-between items-center gap-2 pt-2 border-t border-slate-100">
              <button
                type="button"
                onClick={async () => {
                  await archiveClient?.(purgeModalClient.id, 'Archived by CA Partner instead of permanent deletion')
                  setPurgeModalClient(null)
                }}
                className="px-3 py-1.5 rounded-lg bg-amber-600 hover:bg-amber-700 text-white font-semibold cursor-pointer"
              >
                Archive Safely Instead
              </button>
              <div className="flex items-center gap-2">
                <button
                  type="button"
                  onClick={() => setPurgeModalClient(null)}
                  className="px-3 py-1.5 rounded-lg text-slate-600 hover:bg-slate-100 cursor-pointer"
                >
                  Cancel
                </button>
                <button
                  type="button"
                  data-testid="confirm-permanent-purge-btn"
                  disabled={
                    isPurgingClient ||
                    !purgeConfirmChecked ||
                    (purgeImpact?.legal_hold_docs_count > 0) ||
                    (purgeImpact?.filed_or_verified_cases_count > 0 && !purgeForceFiledChecked)
                  }
                  onClick={async () => {
                    setIsPurgingClient(true)
                    setPurgeError(null)
                    try {
                      await deleteClient(purgeModalClient.id, {
                        confirmPermanentDelete: true,
                        forcePurgeFiled: purgeForceFiledChecked,
                      })
                      setPurgeModalClient(null)
                    } catch (err) {
                      setPurgeError(err?.message || 'Unable to permanently purge taxpayer.')
                    } finally {
                      setIsPurgingClient(false)
                    }
                  }}
                  className="px-3.5 py-1.5 rounded-lg bg-rose-700 hover:bg-rose-800 text-white font-semibold cursor-pointer disabled:opacity-50"
                >
                  {isPurgingClient ? 'Purging...' : 'Permanently Delete All Data'}
                </button>
              </div>
            </div>
          </div>
        )}
      </Modal>
    </div>
  )
}
