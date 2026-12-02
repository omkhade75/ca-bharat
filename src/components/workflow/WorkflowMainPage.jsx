import React, { useState, useContext } from 'react'
import { useNavigate } from 'react-router-dom'
import {
  UserPlus,
  Users,
  ArrowRight,
  Search,
  ChevronRight,
  Upload,
  Globe,
  KeyRound,
  FileCheck2,
  ClipboardCheck,
  TrendingUp,
  ShieldCheck,
  Building2,
  UserCheck,
  LogOut,
  PlayCircle,
  Lock,
  AlertTriangle,
} from 'lucide-react'
import { AppContext } from '../../context/AppContext'
import Logo, { LogoMark } from '../common/Logo'
import Modal from '../common/Modal'
import BackendAuthModal from '../common/BackendAuthModal'
import { SUPPORTED_LANGUAGES, translate } from '../../i18n/translations'

export default function WorkflowMainPage() {
  const navigate = useNavigate()
  const appContext = useContext(AppContext)
  const defaultClients = [
    { id: 'client-arun-01', name: 'Arun Kumar Verma', pan: 'ABCPA1092F', category: 'Individual - Salaried', assignedCa: 'CA Rajesh Sharma' },
    { id: 'client-radhika-02', name: 'Dr. Radhika Sharma', pan: 'ABCPR5491M', category: 'Individual - Medical Professional (Sec 44ADA)', assignedCa: 'CA Rajesh Sharma' },
    { id: 'client-huf-03', name: 'Sharma & Sons HUF', pan: 'AAHCS1290K', category: 'Hindu Undivided Family (HUF)', assignedCa: 'CA Neha Verma' },
    { id: 'client-priya-04', name: 'Priya Patel', pan: 'ABCPP9012L', category: 'Individual - Salaried', assignedCa: 'CA Rajesh Sharma' },
  ]
  const clients = appContext ? appContext.clients || [] : defaultClients
  const activeClient = appContext?.activeClient || null
  const setActiveClientId = appContext?.setActiveClientId || (() => {})
  const authSession = appContext?.authSession || null

  const [fallbackLang, setFallbackLang] = useState(() => {
    try {
      return window.localStorage.getItem('ca_bharat_language') || 'en'
    } catch {
      return 'en'
    }
  })
  const language = appContext?.language || fallbackLang
  const setLanguage = (code) => {
    if (appContext?.setLanguage) {
      appContext.setLanguage(code)
    } else {
      setFallbackLang(code)
      try {
        window.localStorage.setItem('ca_bharat_language', code)
      } catch {
        // ignore
      }
    }
  }
  const t = (key) => (appContext?.t ? appContext.t(key) : translate(language, key))

  const [showCustomersModal, setShowCustomersModal] = useState(false)
  const [showAuthModal, setShowAuthModal] = useState(false)
  const [customerSearch, setCustomerSearch] = useState('')

  // Embedded Right-Column Login & Firm Registration state
  const [panelTab, setPanelTab] = useState('SIGN_IN') // SIGN_IN | REGISTER | PORTAL
  const [loginUsername, setLoginUsername] = useState('')
  const [loginPassword, setLoginPassword] = useState('')
  const [firmForm, setFirmForm] = useState({
    firmName: '',
    icaiFrn: '',
    partnerName: '',
    email: '',
    password: '',
  })
  const [panelError, setPanelError] = useState(null)
  const [panelBusy, setPanelBusy] = useState(false)

  const handlePanelLogin = async (e) => {
    e.preventDefault()
    if (!appContext?.signInBackendSession) {
      setShowAuthModal(true)
      return
    }
    setPanelError(null)
    if (!loginUsername.trim() || !loginPassword) {
      setPanelError('Enter both account username/email and password.')
      return
    }
    setPanelBusy(true)
    try {
      const session = await appContext.signInBackendSession({
        username: loginUsername.trim(),
        credential: loginPassword,
      })
      setLoginPassword('')
      navigate(session?.role === 'CLIENT' ? '/portal' : '/dashboard')
    } catch (err) {
      setPanelError(err?.message || 'Authentication failed.')
    } finally {
      setPanelBusy(false)
    }
  }

  const handlePanelRegister = async (e) => {
    e.preventDefault()
    if (!appContext?.registerFirmAccount) {
      setShowAuthModal(true)
      return
    }
    setPanelError(null)
    if (!firmForm.firmName.trim() || !firmForm.partnerName.trim() || !firmForm.email.trim() || firmForm.password.length < 8) {
      setPanelError('Firm name, partner name, email, and an 8+ character password are required.')
      return
    }
    setPanelBusy(true)
    try {
      await appContext.registerFirmAccount(firmForm)
      setFirmForm({ firmName: '', icaiFrn: '', partnerName: '', email: '', password: '' })
      navigate('/firm-clients')
    } catch (err) {
      setPanelError(err?.message || 'Unable to register CA firm.')
    } finally {
      setPanelBusy(false)
    }
  }

  // 8 Statutory Workflow Stages
  const workflowStages = [
    { number: '01', title: t('stage_01'), happens: t('stage_01_happens'), need: t('stage_01_need'), output: t('stage_01_output'), route: '/firm-clients?action=add' },
    { number: '02', title: t('stage_02'), happens: t('stage_02_happens'), need: t('stage_02_need'), output: t('stage_02_output'), route: '/firm-clients' },
    { number: '03', title: t('stage_03'), happens: t('stage_03_happens'), need: t('stage_03_need'), output: t('stage_03_output'), route: '/document-intelligence' },
    { number: '04', title: t('stage_04'), happens: t('stage_04_happens'), need: t('stage_04_need'), output: t('stage_04_output'), route: '/document-intelligence' },
    { number: '05', title: t('stage_05'), happens: t('stage_05_happens'), need: t('stage_05_need'), output: t('stage_05_output'), route: '/tax-reconciliation' },
    { number: '06', title: t('stage_06'), happens: t('stage_06_happens'), need: t('stage_06_need'), output: t('stage_06_output'), route: '/tax-reconciliation?tab=OPTIMIZER' },
    { number: '07', title: t('stage_07'), happens: t('stage_07_happens'), need: t('stage_07_need'), output: t('stage_07_output'), route: '/tax-reconciliation?tab=CA_SIGN_OFF' },
    { number: '08', title: t('stage_08'), happens: t('stage_08_happens'), need: t('stage_08_need'), output: t('stage_08_output'), route: '/itr-workbench' },
  ]

  const filteredClients = clients.filter(
    (c) =>
      c.name?.toLowerCase().includes(customerSearch.toLowerCase()) ||
      c.pan?.toLowerCase().includes(customerSearch.toLowerCase()) ||
      c.category?.toLowerCase().includes(customerSearch.toLowerCase())
  )

  const handleSelectCustomer = (clientId) => {
    setActiveClientId(clientId)
    setShowCustomersModal(false)
    navigate('/tax-reconciliation')
  }

  return (
    <div className="min-h-screen bg-[#F5F7FB] text-[#172B45] font-sans flex flex-col justify-between antialiased">
      {/* Top Navigation Header */}
      <header className="border-b border-[#E2E8F0] bg-white sticky top-0 z-20">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 h-16 flex items-center justify-between gap-4">
          <div className="flex items-center gap-3 min-w-0">
            <Logo size="md" theme="light" compactSubtitle />
            <span className="hidden sm:inline-flex px-2 py-0.5 rounded bg-[#F5F7FB] text-[#10243E] text-[11px] font-mono font-semibold border border-[#E2E8F0]">
              AY 2026-27
            </span>
          </div>

          <div className="flex items-center gap-2.5 sm:gap-3">
            {activeClient && (
              <span className="text-xs text-[#64748B] hidden lg:inline-flex items-center gap-1.5">
                <span className="w-2 h-2 rounded-full bg-[#10B981]" />
                <span>
                  Active: <strong className="text-[#10243E]">{activeClient.name}</strong> ({activeClient.pan})
                </span>
              </span>
            )}
            <div className="flex items-center gap-1.5 px-2.5 py-1.5 rounded-lg bg-[#F5F7FB] border border-[#E2E8F0] text-xs">
              <Globe className="w-3.5 h-3.5 text-[#64748B]" />
              <select
                aria-label={t('language_label')}
                data-testid="landing-language-switcher"
                value={language}
                onChange={(e) => setLanguage(e.target.value)}
                className="bg-transparent text-xs font-semibold text-[#172B45] focus:outline-hidden cursor-pointer"
              >
                {SUPPORTED_LANGUAGES.map((lang) => (
                  <option key={lang.code} value={lang.code}>
                    {lang.nativeLabel}
                  </option>
                ))}
              </select>
            </div>
            <button
              type="button"
              onClick={() => navigate('/portal')}
              className="hidden sm:inline-flex px-3 py-1.5 text-xs font-semibold rounded-lg border border-[#E2E8F0] bg-white hover:bg-[#F5F7FB] text-[#172B45] transition-colors cursor-pointer"
            >
              Client Portal
            </button>
            <button
              type="button"
              onClick={() => navigate('/dashboard')}
              className="px-3.5 py-1.5 text-xs font-semibold rounded-lg bg-[#10243E] hover:bg-[#17375B] text-white transition-colors cursor-pointer"
            >
              Practice Overview
            </button>
          </div>
        </div>
      </header>

      <main className="flex-1 max-w-7xl w-full mx-auto px-4 sm:px-6 lg:px-8 py-8 space-y-8">
        {/* Two-Column Hero & Practice Login / Registration */}
        <section className="grid grid-cols-1 lg:grid-cols-12 gap-6 lg:gap-8 items-start">
          {/* Left Column: Brand Positioning, Philosophy, Capabilities & Connected Visual Workflow */}
          <div className="lg:col-span-7 space-y-5 pt-1">
            <div className="space-y-3">
              <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-white border border-[#E2E8F0] text-xs font-semibold text-[#0D9488] shadow-2xs">
                <ShieldCheck className="w-3.5 h-3.5" />
                <span>AI assists. Rules calculate. CA decides.</span>
              </div>

              <h1 className="text-3xl sm:text-4xl font-extrabold tracking-tight text-[#10243E] font-display leading-tight">
                {t('hero_title')}
              </h1>

              <p className="text-base sm:text-lg font-bold text-[#2563EB]">
                File better. Understand more. Advise all year.
              </p>

              <p className="text-sm text-[#172B45] leading-relaxed max-w-2xl">
                An intelligent, CA-led tax preparation and financial intelligence platform for India. Transform financial documents into reviewed tax returns and meaningful financial insights, all in one connected workspace.
              </p>
            </div>

            {/* Three Core Product Capabilities */}
            <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
              <div className="cb-card p-4 space-y-1.5">
                <div className="w-8 h-8 rounded-lg bg-blue-50 text-[#2563EB] border border-blue-200 flex items-center justify-center">
                  <FileCheck2 className="w-4 h-4" />
                </div>
                <h2 className="text-xs font-bold text-[#10243E]">Document Intelligence</h2>
                <p className="text-[11.5px] text-[#64748B] leading-relaxed">
                  Structured extraction from Form 16, 26AS, AIS/TIS, bank statements, and Excel ledgers with source evidence.
                </p>
              </div>

              <div className="cb-card p-4 space-y-1.5">
                <div className="w-8 h-8 rounded-lg bg-teal-50 text-[#0D9488] border border-teal-200 flex items-center justify-center">
                  <ClipboardCheck className="w-4 h-4" />
                </div>
                <h2 className="text-xs font-bold text-[#10243E]">Tax Preparation</h2>
                <p className="text-[11.5px] text-[#64748B] leading-relaxed">
                  3-way discrepancy checks, deterministic tax computation, CA-reviewed ITR schedules, and audit workpapers.
                </p>
              </div>

              <div className="cb-card p-4 space-y-1.5">
                <div className="w-8 h-8 rounded-lg bg-indigo-50 text-[#6366F1] border border-indigo-200 flex items-center justify-center">
                  <TrendingUp className="w-4 h-4" />
                </div>
                <h2 className="text-xs font-bold text-[#10243E]">Financial Insights</h2>
                <p className="text-[11.5px] text-[#64748B] leading-relaxed">
                  Clear annual financial eye-openers showing income composition, tax posture, and key client takeaways.
                </p>
              </div>
            </div>

            {/* Simple Connected Workflow Representation */}
            <div className="cb-card p-4 bg-white">
              <div className="flex items-center justify-between mb-3">
                <span className="text-[11px] font-bold uppercase tracking-wider text-[#64748B]">
                  Connected CA Workflow
                </span>
                <span className="text-[11px] font-semibold text-[#0D9488]">Evidence-Driven Review</span>
              </div>
              <div className="flex flex-wrap sm:flex-nowrap items-center justify-between gap-2 text-[11px]">
                {[
                  { label: 'Collect Docs', color: 'bg-blue-50 text-[#2563EB] border-blue-200' },
                  { label: 'Extract & Check', color: 'bg-teal-50 text-[#0D9488] border-teal-200' },
                  { label: 'Reconcile', color: 'bg-amber-50 text-amber-800 border-amber-200' },
                  { label: 'ITR Studio', color: 'bg-[#10243E] text-white border-[#10243E]' },
                  { label: 'Insights', color: 'bg-indigo-50 text-[#6366F1] border-indigo-200' },
                ].map((node, i, arr) => (
                  <React.Fragment key={node.label}>
                    <div className={`px-2.5 py-1.5 rounded-lg border font-semibold whitespace-nowrap ${node.color}`}>
                      {node.label}
                    </div>
                    {i < arr.length - 1 && (
                      <ChevronRight className="w-3.5 h-3.5 text-[#64748B] hidden sm:block shrink-0" />
                    )}
                  </React.Fragment>
                ))}
              </div>
            </div>
          </div>

          {/* Right Column: Firm Login, Registration, Client Portal & Synthetic Demo Access */}
          <div className="lg:col-span-5 cb-card p-5 sm:p-6 shadow-sm space-y-4">
            {authSession?.access_token ? (
              <div className="space-y-4" data-testid="landing-authenticated-card">
                <div className="flex items-center justify-between gap-2 pb-3 border-b border-[#E2E8F0]">
                  <div className="flex items-center gap-2.5">
                    <div className="w-9 h-9 rounded-xl bg-emerald-50 border border-emerald-200 text-[#10B981] flex items-center justify-center shrink-0">
                      <ShieldCheck className="w-5 h-5" />
                    </div>
                    <div>
                      <p className="text-sm font-bold text-[#10243E]">{authSession.actor_name}</p>
                      <p className="text-[11px] text-[#64748B]">
                        {authSession.role} {authSession.firm_name ? `• ${authSession.firm_name}` : ''}
                      </p>
                    </div>
                  </div>
                  <button
                    type="button"
                    onClick={() => appContext?.signOutBackendSession?.()}
                    className="px-2.5 py-1.5 rounded-lg border border-[#E2E8F0] hover:bg-red-50 hover:text-[#DC2626] text-xs font-semibold inline-flex items-center gap-1 cursor-pointer"
                  >
                    <LogOut className="w-3.5 h-3.5" />
                    Sign Out
                  </button>
                </div>

                <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
                  <button
                    type="button"
                    onClick={() => navigate('/dashboard')}
                    className="px-4 py-2.5 rounded-lg bg-[#2563EB] hover:bg-blue-700 text-white text-xs font-bold flex items-center justify-center gap-1.5 cursor-pointer"
                  >
                    <span>Open Practice Dashboard</span>
                    <ArrowRight className="w-3.5 h-3.5" />
                  </button>
                  <button
                    type="button"
                    onClick={() => navigate('/firm-clients')}
                    className="px-4 py-2.5 rounded-lg bg-[#10243E] hover:bg-[#17375B] text-white text-xs font-bold flex items-center justify-center gap-1.5 cursor-pointer"
                  >
                    <Users className="w-3.5 h-3.5" />
                    <span>Customers ({clients.length})</span>
                  </button>
                </div>
              </div>
            ) : (
              <div className="space-y-4">
                <div className="flex border border-[#E2E8F0] rounded-xl p-1 bg-[#F5F7FB] gap-1 text-xs">
                  <button
                    type="button"
                    onClick={() => {
                      setPanelTab('SIGN_IN')
                      setPanelError(null)
                    }}
                    className={`flex-1 py-1.5 rounded-lg font-semibold transition-colors cursor-pointer ${
                      panelTab === 'SIGN_IN' ? 'bg-white text-[#10243E] shadow-2xs border border-[#E2E8F0]' : 'text-[#64748B]'
                    }`}
                  >
                    Sign In
                  </button>
                  <button
                    type="button"
                    onClick={() => {
                      setPanelTab('REGISTER')
                      setPanelError(null)
                    }}
                    className={`flex-1 py-1.5 rounded-lg font-semibold transition-colors cursor-pointer ${
                      panelTab === 'REGISTER' ? 'bg-white text-[#10243E] shadow-2xs border border-[#E2E8F0]' : 'text-[#64748B]'
                    }`}
                  >
                    Register Firm
                  </button>
                  <button
                    type="button"
                    onClick={() => {
                      setPanelTab('PORTAL')
                      setPanelError(null)
                    }}
                    className={`flex-1 py-1.5 rounded-lg font-semibold transition-colors cursor-pointer ${
                      panelTab === 'PORTAL' ? 'bg-white text-[#10243E] shadow-2xs border border-[#E2E8F0]' : 'text-[#64748B]'
                    }`}
                  >
                    Client Portal
                  </button>
                </div>

                {panelError && (
                  <div role="alert" className="bg-red-50 border border-red-200 text-[#DC2626] rounded-lg p-2.5 text-xs flex items-start gap-2">
                    <AlertTriangle className="w-4 h-4 shrink-0 mt-0.5" />
                    <span>{panelError}</span>
                  </div>
                )}

                {panelTab === 'SIGN_IN' && (
                  <form onSubmit={handlePanelLogin} className="space-y-3 text-xs">
                    <div>
                      <label htmlFor="landing-login-user" className="block font-semibold text-[#172B45] mb-1">
                        Account Username / Email
                      </label>
                      <input
                        id="landing-login-user"
                        type="text"
                        autoComplete="username"
                        value={loginUsername}
                        onChange={(e) => setLoginUsername(e.target.value)}
                        placeholder="partner@firm.in"
                        className="w-full px-3 py-2 border border-[#E2E8F0] rounded-lg bg-white text-xs"
                      />
                    </div>
                    <div>
                      <label htmlFor="landing-login-pass" className="block font-semibold text-[#172B45] mb-1">
                        Password
                      </label>
                      <input
                        id="landing-login-pass"
                        type="password"
                        autoComplete="current-password"
                        value={loginPassword}
                        onChange={(e) => setLoginPassword(e.target.value)}
                        placeholder="Enter password"
                        className="w-full px-3 py-2 border border-[#E2E8F0] rounded-lg bg-white text-xs"
                      />
                    </div>
                    <button
                      type="submit"
                      disabled={panelBusy}
                      className="w-full py-2.5 rounded-lg bg-[#2563EB] hover:bg-blue-700 text-white font-bold transition-colors cursor-pointer disabled:opacity-60"
                    >
                      {panelBusy ? 'Verifying Session...' : 'Sign In to Workspace'}
                    </button>
                    <div className="flex items-center justify-between text-[11px] text-[#64748B] pt-1">
                      <span className="inline-flex items-center gap-1">
                        <Lock className="w-3 h-3" /> Role & tenant verified by backend
                      </span>
                      <button
                        type="button"
                        onClick={() => setShowAuthModal(true)}
                        className="text-[#2563EB] font-semibold hover:underline cursor-pointer"
                      >
                        Token / Advanced Auth
                      </button>
                    </div>
                  </form>
                )}

                {panelTab === 'REGISTER' && (
                  <form onSubmit={handlePanelRegister} className="space-y-2.5 text-xs">
                    <div>
                      <label className="block font-semibold text-[#172B45] mb-1">CA Firm Name *</label>
                      <input
                        type="text"
                        required
                        value={firmForm.firmName}
                        onChange={(e) => setFirmForm({ ...firmForm, firmName: e.target.value })}
                        placeholder="e.g. Deshmukh & Associates"
                        className="w-full px-3 py-2 border border-[#E2E8F0] rounded-lg text-xs"
                      />
                    </div>
                    <div className="grid grid-cols-2 gap-2">
                      <div>
                        <label className="block font-semibold text-[#172B45] mb-1">ICAI FRN</label>
                        <input
                          type="text"
                          value={firmForm.icaiFrn}
                          onChange={(e) => setFirmForm({ ...firmForm, icaiFrn: e.target.value.toUpperCase() })}
                          placeholder="e.g. 123456W"
                          className="w-full px-3 py-2 border border-[#E2E8F0] rounded-lg text-xs font-mono"
                        />
                      </div>
                      <div>
                        <label className="block font-semibold text-[#172B45] mb-1">Partner Name *</label>
                        <input
                          type="text"
                          required
                          value={firmForm.partnerName}
                          onChange={(e) => setFirmForm({ ...firmForm, partnerName: e.target.value })}
                          placeholder="CA Name"
                          className="w-full px-3 py-2 border border-[#E2E8F0] rounded-lg text-xs"
                        />
                      </div>
                    </div>
                    <div>
                      <label className="block font-semibold text-[#172B45] mb-1">Partner Email *</label>
                      <input
                        type="email"
                        required
                        value={firmForm.email}
                        onChange={(e) => setFirmForm({ ...firmForm, email: e.target.value })}
                        placeholder="partner@cafirm.in"
                        className="w-full px-3 py-2 border border-[#E2E8F0] rounded-lg text-xs"
                      />
                    </div>
                    <div>
                      <label className="block font-semibold text-[#172B45] mb-1">Password (min 8 chars) *</label>
                      <input
                        type="password"
                        required
                        value={firmForm.password}
                        onChange={(e) => setFirmForm({ ...firmForm, password: e.target.value })}
                        placeholder="Create strong password"
                        className="w-full px-3 py-2 border border-[#E2E8F0] rounded-lg text-xs"
                      />
                    </div>
                    <button
                      type="submit"
                      disabled={panelBusy}
                      className="w-full py-2.5 rounded-lg bg-[#10243E] hover:bg-[#17375B] text-white font-bold inline-flex items-center justify-center gap-1.5 cursor-pointer disabled:opacity-60"
                    >
                      <Building2 className="w-3.5 h-3.5" />
                      <span>{panelBusy ? 'Creating Firm Workspace...' : 'Create CA Firm & Partner Account'}</span>
                    </button>
                  </form>
                )}

                {panelTab === 'PORTAL' && (
                  <div className="space-y-3 text-xs">
                    <div className="p-3.5 rounded-xl bg-[#F5F7FB] border border-[#E2E8F0] space-y-1.5">
                      <div className="flex items-center gap-2 font-bold text-[#10243E]">
                        <UserCheck className="w-4 h-4 text-[#0D9488]" />
                        <span>Taxpayer Self-Service Portal</span>
                      </div>
                      <p className="text-[#64748B] leading-relaxed">
                        Invited taxpayers sign in directly to confirm profile details, upload requested proofs, answer CA clarifications, and view verified acknowledgement copies.
                      </p>
                    </div>
                    <button
                      type="button"
                      onClick={() => navigate('/portal')}
                      className="w-full py-2.5 rounded-lg bg-[#0D9488] hover:bg-teal-700 text-white font-bold inline-flex items-center justify-center gap-1.5 cursor-pointer"
                    >
                      <span>Open Client Portal</span>
                      <ArrowRight className="w-3.5 h-3.5" />
                    </button>
                  </div>
                )}
              </div>
            )}

            {/* Synthetic Investor Demo Launcher */}
            <div className="pt-3 border-t border-[#E2E8F0]">
              <div className="rounded-xl bg-indigo-50/70 border border-indigo-200 p-3 flex items-center justify-between gap-3">
                <div className="min-w-0">
                  <span className="text-[10px] font-bold uppercase tracking-wider text-[#6366F1] block">
                    Synthetic Investor Demo
                  </span>
                  <p className="text-[11px] text-[#172B45] leading-snug mt-0.5">
                    Explore 4 curated taxpayer scenarios in an isolated demo sandbox.
                  </p>
                </div>
                <button
                  type="button"
                  onClick={() => navigate('/firm-clients?tab=CLIENTS')}
                  className="px-3 py-1.5 rounded-lg bg-[#6366F1] hover:bg-indigo-600 text-white text-xs font-semibold inline-flex items-center gap-1 shrink-0 cursor-pointer"
                >
                  <PlayCircle className="w-3.5 h-3.5" />
                  <span>Open Demo</span>
                </button>
              </div>
            </div>
          </div>
        </section>

        {/* Visual Workflow Pipeline: 8 Statutory Stages */}
        <section className="w-full space-y-3">
          <div className="flex items-center justify-between px-1">
            <span className="text-xs font-bold uppercase tracking-wider text-[#64748B]">
              {t('stage_overview_title')}
            </span>
            <span className="text-xs text-[#64748B] font-mono">AY 2026-27 · Rules Engine</span>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3 w-full">
            {workflowStages.map((stage, idx) => {
              const isLast = idx === workflowStages.length - 1
              return (
                <div
                  key={stage.number}
                  data-testid={`landing-stage-${stage.number}`}
                  onClick={() => navigate(stage.route)}
                  title={`Open Stage ${stage.number}: ${stage.title}`}
                  className="cb-card-interactive p-4 flex flex-col justify-between group cursor-pointer"
                >
                  <div>
                    <div className="flex items-center justify-between mb-1.5">
                      <span className="text-[10.5px] font-mono font-bold text-[#2563EB] group-hover:text-[#10243E] transition-colors">
                        STEP {stage.number}
                      </span>
                      {!isLast && (
                        <ChevronRight className="w-3.5 h-3.5 text-slate-300 group-hover:text-[#2563EB] transition-colors" />
                      )}
                    </div>
                    <h4 className="text-[13px] font-bold text-[#10243E] leading-snug">{stage.title}</h4>
                    <p className="text-[11px] text-[#64748B] mt-1 leading-snug">{stage.happens}</p>
                  </div>

                  <div className="mt-3 pt-2.5 border-t border-slate-100 space-y-1 text-[10.5px] leading-snug">
                    <div className="text-[#64748B]">
                      <span className="font-semibold text-[#172B45]">{t('label_need')}: </span>
                      <span>{stage.need}</span>
                    </div>
                    <div className="text-[#64748B]">
                      <span className="font-semibold text-[#0D9488]">{t('label_output')}: </span>
                      <span>{stage.output}</span>
                    </div>
                  </div>
                </div>
              )
            })}
          </div>
        </section>

        {/* Primary Customer Entry Actions */}
        <section className="w-full max-w-4xl mx-auto grid grid-cols-1 sm:grid-cols-2 gap-4 pt-1">
          <button
            type="button"
            data-testid="btn-add-new-customer"
            onClick={() => navigate('/firm-clients?action=add')}
            className="p-5 rounded-2xl bg-[#10243E] hover:bg-[#17375B] text-white border border-[#17375B] shadow-sm transition-all flex flex-col justify-between group cursor-pointer text-left"
          >
            <div className="space-y-3">
              <div className="w-11 h-11 rounded-xl bg-[#17375B] border border-[#2B4C7E] text-[#2DD4BF] flex items-center justify-center shrink-0">
                <UserPlus className="w-5 h-5" />
              </div>
              <div>
                <h3 className="text-base font-bold text-white font-display">{t('add_new_customer')}</h3>
                <p className="text-xs text-slate-300 mt-1 leading-relaxed">
                  Onboard a salaried individual, shopkeeper (44AD), freelancer, student, or private limited company with PAN verification.
                </p>
              </div>
            </div>
            <div className="pt-4 mt-4 border-t border-[#17375B] flex items-center justify-between text-xs font-semibold text-[#2DD4BF]">
              <span>{t('add_taxpayer_profile')}</span>
              <ArrowRight className="w-4 h-4 group-hover:translate-x-1 transition-transform" />
            </div>
          </button>

          <button
            type="button"
            data-testid="btn-existing-customers"
            onClick={() => setShowCustomersModal(true)}
            className="p-5 rounded-2xl bg-white hover:bg-[#F8FAFC] text-[#172B45] border border-[#E2E8F0] hover:border-[#2563EB]/50 shadow-xs transition-all flex flex-col justify-between group cursor-pointer text-left"
          >
            <div className="space-y-3">
              <div className="flex items-center justify-between">
                <div className="w-11 h-11 rounded-xl bg-blue-50 border border-blue-200 text-[#2563EB] flex items-center justify-center shrink-0">
                  <Users className="w-5 h-5" />
                </div>
                <span className="px-2.5 py-0.5 rounded-full bg-[#F5F7FB] text-[#10243E] text-[11px] font-mono font-bold border border-[#E2E8F0] cb-num">
                  {clients.length} Assessees
                </span>
              </div>
              <div>
                <h3 className="text-base font-bold text-[#10243E] font-display">{t('existing_customers')}</h3>
                <p className="text-xs text-[#64748B] mt-1 leading-relaxed">
                  Select a registered customer to continue document extraction, financial reconciliation, ITR preparation, or insights.
                </p>
              </div>
            </div>
            <div className="pt-4 mt-4 border-t border-slate-100 flex items-center justify-between text-xs font-semibold text-[#2563EB]">
              <span>Browse Customers</span>
              <ArrowRight className="w-4 h-4 group-hover:translate-x-1 transition-transform" />
            </div>
          </button>
        </section>
      </main>

      {/* MODAL: Existing Customers Selector */}
      <Modal
        isOpen={showCustomersModal}
        onClose={() => setShowCustomersModal(false)}
        title="Select Existing Customer"
        subtitle="Choose a customer to open their tax case and continue the filing workflow"
        maxWidth="max-w-2xl"
      >
        <div className="space-y-4 text-xs">
          <div className="relative">
            <Search className="w-4 h-4 text-[#64748B] absolute left-3 top-2.5" />
            <input
              type="text"
              value={customerSearch}
              onChange={(e) => setCustomerSearch(e.target.value)}
              placeholder="Search by customer name, PAN, or taxpayer category..."
              className="w-full pl-9 pr-3 py-2 border border-[#E2E8F0] rounded-lg text-xs focus:outline-hidden focus:border-[#2563EB]"
              autoFocus
            />
          </div>

          <div className="divide-y divide-slate-100 max-h-80 overflow-y-auto border border-[#E2E8F0] rounded-xl">
            {clients.length === 0 ? (
              <div className="p-6 text-center space-y-3">
                <p className="font-bold text-[#10243E] text-sm">No Customers Loaded in Current Workspace</p>
                <p className="text-xs text-[#64748B] max-w-md mx-auto leading-relaxed">
                  {!authSession?.access_token
                    ? 'Sign in to load saved customers from your firm workspace, or add a new customer profile.'
                    : 'Your directory is empty. Add a new customer to begin the filing workflow.'}
                </p>
                <div className="flex flex-wrap items-center justify-center gap-2 pt-1">
                  {appContext && !authSession?.access_token && (
                    <button
                      type="button"
                      onClick={() => {
                        setShowCustomersModal(false)
                        setShowAuthModal(true)
                      }}
                      className="px-3.5 py-2 rounded-lg bg-[#10243E] hover:bg-[#17375B] text-white font-semibold text-xs inline-flex items-center gap-1.5 cursor-pointer"
                    >
                      <KeyRound className="w-3.5 h-3.5" />
                      <span>Sign In to Load Saved Customers</span>
                    </button>
                  )}
                  <button
                    type="button"
                    onClick={() => {
                      setShowCustomersModal(false)
                      navigate('/firm-clients?action=add')
                    }}
                    className="px-3.5 py-2 rounded-lg bg-[#2563EB] hover:bg-blue-700 text-white font-semibold text-xs inline-flex items-center gap-1.5 cursor-pointer"
                  >
                    <UserPlus className="w-3.5 h-3.5" />
                    <span>Add New Customer</span>
                  </button>
                </div>
              </div>
            ) : filteredClients.length === 0 ? (
              <div className="p-6 text-center text-[#64748B]">
                No customers match your search criteria. Clear the search box or add a new customer.
              </div>
            ) : (
              filteredClients.map((client) => {
                const isCurrentActive = client.id === activeClient?.id
                return (
                  <div
                    key={client.id}
                    className={`p-3.5 hover:bg-[#F5F7FB] flex items-center justify-between gap-3 transition-colors ${
                      isCurrentActive ? 'bg-blue-50/50' : ''
                    }`}
                  >
                    <div className="space-y-0.5 min-w-0">
                      <div className="flex items-center gap-2">
                        <span className="font-bold text-[#10243E] truncate">{client.name}</span>
                        <span className="font-mono text-[11px] font-semibold text-[#172B45] bg-[#F5F7FB] px-1.5 py-0.2 rounded border border-[#E2E8F0]">
                          {client.pan}
                        </span>
                        {isCurrentActive && (
                          <span className="text-[10px] font-bold text-[#2563EB] bg-blue-100/80 px-1.5 py-0.2 rounded">
                            Active Case
                          </span>
                        )}
                      </div>
                      <p className="text-[11px] text-[#64748B]">
                        {client.category || 'Resident Taxpayer'} • Assigned: {client.assignedCa || 'CA Partner'}
                      </p>
                    </div>

                    <div className="flex items-center gap-1.5 shrink-0">
                      <button
                        type="button"
                        onClick={() => {
                          setActiveClientId(client.id)
                          setShowCustomersModal(false)
                          navigate('/document-intelligence')
                        }}
                        title={`Upload documents for ${client.name}`}
                        className="px-2.5 py-1.5 rounded-lg bg-blue-50 hover:bg-blue-100 text-[#2563EB] border border-blue-200 font-semibold text-xs flex items-center gap-1 cursor-pointer transition-colors"
                      >
                        <Upload className="w-3.5 h-3.5" />
                        <span>Upload Docs</span>
                      </button>
                      <button
                        type="button"
                        onClick={() => handleSelectCustomer(client.id)}
                        className="px-3 py-1.5 rounded-lg bg-[#2563EB] hover:bg-blue-700 text-white font-bold text-xs flex items-center gap-1 cursor-pointer transition-colors"
                      >
                        <span>Open Tax Case</span>
                        <ArrowRight className="w-3.5 h-3.5" />
                      </button>
                    </div>
                  </div>
                )
              })
            )}
          </div>

          <div className="flex items-center justify-between pt-2 border-t border-[#E2E8F0] text-[#64748B]">
            <span>Showing {filteredClients.length} of {clients.length} customers</span>
            <button
              type="button"
              onClick={() => {
                setShowCustomersModal(false)
                navigate('/firm-clients')
              }}
              className="text-xs font-semibold text-[#10243E] hover:underline cursor-pointer"
            >
              Open Full Customer Directory
            </button>
          </div>
        </div>
      </Modal>

      <footer className="border-t border-[#E2E8F0] bg-white py-4 text-xs text-[#64748B]">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 flex flex-col sm:flex-row items-center justify-between gap-2 text-[11px]">
          <div className="flex items-center gap-2 font-semibold text-[#10243E]">
            <span>CA Bharat AI</span>
            <span className="text-[#64748B] font-normal">File better. Understand more. Advise all year.</span>
          </div>
          <div>AI assists · Rules calculate · CA decides</div>
        </div>
      </footer>

      {appContext && <BackendAuthModal isOpen={showAuthModal} onClose={() => setShowAuthModal(false)} />}
    </div>
  )
}
