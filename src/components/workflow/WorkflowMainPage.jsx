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
} from 'lucide-react'
import { AppContext } from '../../context/AppContext'
import { LogoMark } from '../common/Logo'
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
  const clients = appContext ? (appContext.clients || []) : defaultClients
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

  // 8 Statutory Workflow Stages with clear beginner-friendly summaries
  const workflowStages = [
    {
      number: '01',
      title: t('stage_01'),
      happens: t('stage_01_happens'),
      need: t('stage_01_need'),
      output: t('stage_01_output'),
      route: '/firm-clients?action=add',
    },
    {
      number: '02',
      title: t('stage_02'),
      happens: t('stage_02_happens'),
      need: t('stage_02_need'),
      output: t('stage_02_output'),
      route: '/firm-clients',
    },
    {
      number: '03',
      title: t('stage_03'),
      happens: t('stage_03_happens'),
      need: t('stage_03_need'),
      output: t('stage_03_output'),
      route: '/document-intelligence',
    },
    {
      number: '04',
      title: t('stage_04'),
      happens: t('stage_04_happens'),
      need: t('stage_04_need'),
      output: t('stage_04_output'),
      route: '/document-intelligence',
    },
    {
      number: '05',
      title: t('stage_05'),
      happens: t('stage_05_happens'),
      need: t('stage_05_need'),
      output: t('stage_05_output'),
      route: '/tax-reconciliation',
    },
    {
      number: '06',
      title: t('stage_06'),
      happens: t('stage_06_happens'),
      need: t('stage_06_need'),
      output: t('stage_06_output'),
      route: '/tax-reconciliation',
    },
    {
      number: '07',
      title: t('stage_07'),
      happens: t('stage_07_happens'),
      need: t('stage_07_need'),
      output: t('stage_07_output'),
      route: '/tax-reconciliation',
    },
    {
      number: '08',
      title: t('stage_08'),
      happens: t('stage_08_happens'),
      need: t('stage_08_need'),
      output: t('stage_08_output'),
      route: '/tax-reconciliation',
    },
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
    <div className="min-h-screen bg-slate-50 text-slate-900 font-sans selection:bg-slate-200 flex flex-col justify-between antialiased">
      {/* Top Bar: Classic Full-Page Header */}
      <header className="border-b border-slate-200 bg-white sticky top-0 z-20">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 h-16 flex items-center justify-between gap-4">
          <div className="flex items-center gap-3">
            <LogoMark size={36} />
            <div className="flex items-center gap-2">
              <span className="font-extrabold text-slate-900 text-lg tracking-tight">CA Bharat</span>
              <span className="text-teal-700 font-bold text-lg">AI</span>
              <span className="px-2 py-0.5 rounded bg-slate-100 text-slate-700 text-[10px] font-mono font-semibold border border-slate-200">
                AY 2025-26
              </span>
            </div>
          </div>

          <div className="flex items-center gap-3">
            {activeClient && (
              <span className="text-xs text-slate-500 hidden md:inline-flex items-center gap-1.5">
                <span className="w-2 h-2 rounded-full bg-emerald-500"></span>
                <span>Active: <strong>{activeClient.name}</strong> ({activeClient.pan})</span>
              </span>
            )}
            <div className="flex items-center gap-1.5 px-2.5 py-1.5 rounded-lg bg-slate-50 border border-slate-200 text-xs">
              <Globe className="w-3.5 h-3.5 text-slate-500" />
              <select
                aria-label={t('language_label')}
                data-testid="landing-language-switcher"
                value={language}
                onChange={(e) => setLanguage(e.target.value)}
                className="bg-transparent text-xs font-semibold text-slate-800 focus:outline-hidden cursor-pointer"
              >
                {SUPPORTED_LANGUAGES.map((lang) => (
                  <option key={lang.code} value={lang.code}>
                    {lang.nativeLabel}
                  </option>
                ))}
              </select>
            </div>
            <button
              onClick={() => navigate('/tax-reconciliation')}
              className="px-3.5 py-1.5 text-xs font-semibold rounded-lg bg-slate-900 hover:bg-slate-800 text-white transition-colors cursor-pointer"
            >
              {t('nav_tax_recon')}
            </button>
          </div>
        </div>
      </header>

      {/* Main Content Area: Classic Spacious Full-Page Grid */}
      <main className="flex-1 max-w-7xl w-full mx-auto px-4 sm:px-6 lg:px-8 py-6 flex flex-col justify-center space-y-6">
        {/* Brand Hero & Workflow Header */}
        <div className="text-center space-y-2 max-w-3xl mx-auto">
          <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-white border border-slate-200 text-[11px] font-semibold text-slate-600">
            <LogoMark size={20} />
            <span>{t('hero_badge')}</span>
          </div>
          <h1 className="text-2xl sm:text-3xl font-extrabold tracking-tight text-slate-900">
            {t('hero_title')}
          </h1>
          <p className="text-xs sm:text-sm text-slate-600 leading-relaxed font-normal">
            {t('hero_subtitle')}
          </p>
        </div>

        {/* Visual Workflow Pipeline: 8 Statutory Stages */}
        <div className="w-full space-y-2.5">
          <div className="flex items-center justify-between px-1">
            <span className="text-[11px] font-semibold uppercase tracking-wider text-slate-500">
              {t('stage_overview_title')}
            </span>
            <span className="text-[11px] text-slate-400 font-mono">
              AY 2025-26
            </span>
          </div>

          {/* Stepper Grid / Flow (4 columns x 2 rows on desktop for clear readability) */}
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3 w-full">
            {workflowStages.map((stage, idx) => {
              const isLast = idx === workflowStages.length - 1
              return (
                <div
                  key={stage.number}
                  data-testid={`landing-stage-${stage.number}`}
                  onClick={() => navigate(stage.route)}
                  title={`Open Stage ${stage.number}: ${stage.title}`}
                  className="bg-white border border-slate-200 hover:border-slate-400 rounded-xl p-3.5 transition-all flex flex-col justify-between group cursor-pointer"
                >
                  <div>
                    <div className="flex items-center justify-between mb-1.5">
                      <span className="text-[10px] font-mono font-bold text-slate-500 group-hover:text-slate-900 transition-colors">
                        STEP {stage.number}
                      </span>
                      {!isLast && (
                        <ChevronRight className="w-3.5 h-3.5 text-slate-300 group-hover:text-slate-600 transition-colors" />
                      )}
                    </div>
                    <h4 className="text-[13px] font-bold text-slate-900 group-hover:text-slate-950 leading-snug">
                      {stage.title}
                    </h4>
                    <p className="text-[11px] text-slate-600 mt-1 leading-snug">
                      {stage.happens}
                    </p>
                  </div>

                  <div className="mt-2.5 pt-2 border-t border-slate-100 space-y-1 text-[10.5px] leading-snug">
                    <div className="text-slate-500">
                      <span className="font-semibold text-slate-700">{t('label_need')}: </span>
                      <span>{stage.need}</span>
                    </div>
                    <div className="text-slate-500">
                      <span className="font-semibold text-teal-700">{t('label_output')}: </span>
                      <span>{stage.output}</span>
                    </div>
                  </div>
                </div>
              )
            })}
          </div>
        </div>

        {/* The Two Primary Choices: Add New Customer | Existing Customers */}
        <div className="w-full max-w-3xl mx-auto grid grid-cols-1 sm:grid-cols-2 gap-4 pt-1">
          {/* Action 1: Add New Customer */}
          <button
            type="button"
            data-testid="btn-add-new-customer"
            onClick={() => navigate('/firm-clients?action=add')}
            className="p-5 rounded-xl bg-slate-900 hover:bg-slate-800 text-white border border-slate-900 transition-all flex flex-col justify-between group cursor-pointer text-left"
          >
            <div className="space-y-3">
              <div className="w-11 h-11 rounded-lg bg-slate-800 border border-slate-700 text-teal-400 flex items-center justify-center shrink-0">
                <UserPlus className="w-5 h-5" />
              </div>
              <div>
                <h3 className="text-base font-bold text-white">
                  {t('add_new_customer')}
                </h3>
                <p className="text-xs text-slate-300 mt-1 leading-relaxed">
                  Onboard a salaried individual, Kirana shopkeeper (44AD), professional, trader, or firm with valid PAN.
                </p>
              </div>
            </div>
            <div className="pt-4 mt-4 border-t border-slate-800 flex items-center justify-between text-xs font-semibold text-teal-400">
              <span>{t('add_taxpayer_profile')}</span>
              <ArrowRight className="w-4 h-4 group-hover:translate-x-1 transition-transform" />
            </div>
          </button>

          {/* Action 2: Existing Customers */}
          <button
            type="button"
            data-testid="btn-existing-customers"
            onClick={() => setShowCustomersModal(true)}
            className="p-5 rounded-xl bg-white hover:bg-slate-50 text-slate-900 border border-slate-200 hover:border-slate-400 transition-all flex flex-col justify-between group cursor-pointer text-left"
          >
            <div className="space-y-3">
              <div className="flex items-center justify-between">
                <div className="w-11 h-11 rounded-lg bg-slate-100 border border-slate-200 text-slate-700 flex items-center justify-center shrink-0">
                  <Users className="w-5 h-5" />
                </div>
                <span className="px-2 py-0.5 rounded-full bg-slate-100 text-slate-700 text-[11px] font-mono font-bold border border-slate-200">
                  {clients.length} Assessees
                </span>
              </div>
              <div>
                <h3 className="text-base font-bold text-slate-900">
                  {t('existing_customers')}
                </h3>
                <p className="text-xs text-slate-600 mt-1 leading-relaxed">
                  Select a registered taxpayer to continue 3-way reconciliation, tax computation, or filing preparation.
                </p>
              </div>
            </div>
            <div className="pt-4 mt-4 border-t border-slate-100 flex items-center justify-between text-xs font-semibold text-blue-700">
              <span>Browse Customers</span>
              <ArrowRight className="w-4 h-4 group-hover:translate-x-1 transition-transform" />
            </div>
          </button>
        </div>
      </main>

      {/* MODAL: Existing Customers Selector */}
      <Modal
        isOpen={showCustomersModal}
        onClose={() => setShowCustomersModal(false)}
        title="Select Existing Customer"
        subtitle="Choose an assessee to open their tax case and continue the compliance workflow"
        maxWidth="max-w-2xl"
      >
        <div className="space-y-4 text-xs">
          {/* Search Box */}
          <div className="relative">
            <Search className="w-4 h-4 text-slate-400 absolute left-3 top-2.5" />
            <input
              type="text"
              value={customerSearch}
              onChange={(e) => setCustomerSearch(e.target.value)}
              placeholder="Search by taxpayer name, PAN (e.g. ABCPA1092F), or entity type..."
              className="w-full pl-9 pr-3 py-2 border border-slate-300 rounded-lg text-xs focus:outline-hidden focus:border-blue-500"
              autoFocus
            />
          </div>

          {/* Customer List */}
          <div className="divide-y divide-slate-100 max-h-80 overflow-y-auto border border-slate-200 rounded-lg">
            {clients.length === 0 ? (
              <div className="p-6 text-center space-y-3">
                <p className="font-bold text-slate-800 text-sm">No Customers Loaded in Current Workspace</p>
                <p className="text-xs text-slate-500 max-w-md mx-auto leading-relaxed">
                  {!authSession?.access_token
                    ? 'Sign in to load your firm’s saved customers from the backend database, or add a new taxpayer profile.'
                    : 'Your directory is empty. Add a new customer to begin the 8-stage filing workflow.'}
                </p>
                <div className="flex flex-wrap items-center justify-center gap-2 pt-1">
                  {appContext && !authSession?.access_token && (
                    <button
                      type="button"
                      onClick={() => {
                        setShowCustomersModal(false)
                        setShowAuthModal(true)
                      }}
                      className="px-3.5 py-2 rounded-lg bg-slate-900 hover:bg-slate-800 text-white font-semibold text-xs inline-flex items-center gap-1.5 cursor-pointer"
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
                    className="px-3.5 py-2 rounded-lg bg-blue-600 hover:bg-blue-500 text-white font-semibold text-xs inline-flex items-center gap-1.5 cursor-pointer"
                  >
                    <UserPlus className="w-3.5 h-3.5" />
                    <span>Add New Customer</span>
                  </button>
                </div>
              </div>
            ) : filteredClients.length === 0 ? (
              <div className="p-6 text-center text-slate-500">
                No taxpayers match your search criteria. Clear the search box or add a new customer.
              </div>
            ) : (
              filteredClients.map((client) => {
                const isCurrentActive = client.id === activeClient?.id
                return (
                  <div
                    key={client.id}
                    className={`p-3.5 hover:bg-slate-50 flex items-center justify-between gap-3 transition-colors ${
                      isCurrentActive ? 'bg-blue-50/50' : ''
                    }`}
                  >
                    <div className="space-y-0.5 min-w-0">
                      <div className="flex items-center gap-2">
                        <span className="font-bold text-slate-900 truncate">{client.name}</span>
                        <span className="font-mono text-[11px] font-semibold text-slate-600 bg-slate-100 px-1.5 py-0.2 rounded border border-slate-200">
                          {client.pan}
                        </span>
                        {isCurrentActive && (
                          <span className="text-[10px] font-bold text-blue-700 bg-blue-100/70 px-1.5 py-0.2 rounded">
                            Active Case
                          </span>
                        )}
                      </div>
                      <p className="text-[11px] text-slate-500">
                        {client.category || 'Resident Taxpayer'} • Assigned: {client.assignedCa || 'CA Rajesh Sharma'}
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
                        className="px-2.5 py-1.5 rounded-lg bg-blue-50 hover:bg-blue-100 text-blue-700 border border-blue-200 font-semibold text-xs flex items-center gap-1 shadow-2xs cursor-pointer transition-colors"
                      >
                        <Upload className="w-3.5 h-3.5 text-blue-600" />
                        <span>Upload Docs</span>
                      </button>
                      <button
                        type="button"
                        onClick={() => handleSelectCustomer(client.id)}
                        className="px-3 py-1.5 rounded-lg bg-blue-600 hover:bg-blue-500 text-white font-bold text-xs flex items-center gap-1 shadow-2xs cursor-pointer transition-colors"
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

          {/* Directory Footer */}
          <div className="flex items-center justify-between pt-2 border-t border-slate-200 text-slate-500">
            <span>Showing {filteredClients.length} of {clients.length} assessees</span>
            <button
              type="button"
              onClick={() => {
                setShowCustomersModal(false)
                navigate('/firm-clients')
              }}
              className="text-xs font-semibold text-slate-700 hover:text-slate-950 underline cursor-pointer"
            >
              Open Full Customer Directory →
            </button>
          </div>
        </div>
      </Modal>

      {/* Minimal Footer */}
      <footer className="border-t border-slate-200 bg-white py-4 text-xs text-slate-500">
        <div className="max-w-6xl mx-auto px-4 sm:px-6 flex flex-col sm:flex-row items-center justify-between gap-2 text-[11px]">
          <div className="flex items-center gap-2 font-medium text-slate-700">
            <span>CA Bharat AI</span>
            <span>•</span>
            <span>Statutory AY 2025-26 Compliance Platform</span>
          </div>
          <div>
            Finance Act 2024 • Rule 12 Deterministic Engine • Chartered Audit Standards
          </div>
        </div>
      </footer>

      {appContext && (
        <BackendAuthModal
          isOpen={showAuthModal}
          onClose={() => setShowAuthModal(false)}
        />
      )}
    </div>
  )
}
