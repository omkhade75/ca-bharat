import React, { useState, useEffect, useContext } from 'react'
import { useNavigate } from 'react-router-dom'
import {
  ArrowRight,
  Briefcase,
  Building2,
  Calendar,
  Check,
  CheckCircle2,
  ChevronRight,
  Compass,
  Eye,
  FileCheck2,
  FileSpreadsheet,
  FileText,
  FolderOpen,
  Globe,
  KeyRound,
  Landmark,
  Layers,
  Lock,
  LogOut,
  Menu,
  PlayCircle,
  Scale,
  Search,
  ShieldCheck,
  TrendingUp,
  UserCheck,
  UserPlus,
  Users,
  X,
} from 'lucide-react'
import { AppContext } from '../../context/AppContext'
import Logo from '../common/Logo'
import Modal from '../common/Modal'
import BackendAuthModal from '../common/BackendAuthModal'
import { SUPPORTED_LANGUAGES, translate } from '../../i18n/translations'

const NAV_LINKS = [
  { id: 'home', label: 'Home' },
  { id: 'solutions', label: 'Our Solutions' },
  { id: 'how-it-works', label: 'How It Works' },
  { id: 'financial-intelligence', label: 'Financial Intelligence' },
  { id: 'about-us', label: 'About Us' },
]

const CA_PROBLEMS = [
  {
    icon: FolderOpen,
    accent: 'text-[#2563EB] bg-blue-50 border-blue-200',
    title: 'Scattered client documents.',
    description:
      'Salary proofs, bank statements, sales registers, and tax credit files arrive across emails, messages, and spreadsheets with missing pages.',
  },
  {
    icon: Layers,
    accent: 'text-[#0D9488] bg-teal-50 border-teal-200',
    title: 'Repetitive financial data entry.',
    description:
      'Manually keying figures from multi-page certificates, statements, and business ledgers takes valuable review time away from complex client matters.',
  },
  {
    icon: Scale,
    accent: 'text-[#F59E0B] bg-amber-50 border-amber-200',
    title: 'Time-consuming discrepancy checking.',
    description:
      'Cross-verifying salary, interest, GST supplies, bank credits, and tax deductions across different statements slows every filing cycle.',
  },
  {
    icon: Calendar,
    accent: 'text-[#6366F1] bg-indigo-50 border-indigo-200',
    title: 'Limited client engagement beyond tax season.',
    description:
      'After filing finishes, practices rarely have clear, client-ready annual financial summaries to turn compliance work into year-round advisory.',
  },
]

const HOW_IT_WORKS_STEPS = [
  {
    step: 'STEP 01',
    title: 'Collect',
    description: "Collect your client's financial documents.",
    icon: FolderOpen,
    tone: 'bg-blue-50 text-[#2563EB] border-blue-200',
  },
  {
    step: 'STEP 02',
    title: 'Understand',
    description: 'Organize financial information and identify discrepancies.',
    icon: Search,
    tone: 'bg-teal-50 text-[#0D9488] border-teal-200',
  },
  {
    step: 'STEP 03',
    title: 'Prepare',
    description: 'Review financial calculations and prepare the applicable income tax return.',
    icon: FileCheck2,
    tone: 'bg-[#10243E] text-white border-[#10243E]',
  },
  {
    step: 'STEP 04',
    title: 'Advise',
    description: 'Deliver financial insights and strengthen client relationships.',
    icon: TrendingUp,
    tone: 'bg-emerald-50 text-[#10B981] border-emerald-200',
  },
]

const CLIENT_SEGMENTS = [
  {
    label: 'SALARIED INDIVIDUALS',
    title: 'Salaried Employees & Executives',
    description:
      'Salary certificates, tax credits, interest income and personal income tax preparation.',
    icon: UserCheck,
    accent: 'bg-blue-50 text-[#2563EB] border-blue-200',
    badge: 'Supported ITR-1 / ITR-2',
    badgeTone: 'bg-blue-50 text-[#2563EB] border-blue-200',
  },
  {
    label: 'BUSINESS OWNERS',
    title: 'Proprietors & Retail Merchants',
    description: 'Sales, expenses, business profitability and financial discrepancies.',
    icon: Landmark,
    accent: 'bg-teal-50 text-[#0D9488] border-teal-200',
    badge: 'Supported ITR-3 / ITR-4',
    badgeTone: 'bg-teal-50 text-[#0D9488] border-teal-200',
  },
  {
    label: 'COMPANIES',
    title: 'Private Limited Companies',
    description: 'Financial statements, revenue reconciliation and corporate preparation preview.',
    icon: Building2,
    accent: 'bg-amber-50 text-amber-800 border-amber-200',
    badge: 'Preparation Preview Only',
    badgeTone: 'bg-amber-50 text-amber-800 border-amber-200',
  },
  {
    label: 'FREELANCERS & PROFESSIONALS',
    title: 'Independent Consultants & Practices',
    description: 'Professional receipts, business expenses and financial records.',
    icon: Briefcase,
    accent: 'bg-indigo-50 text-[#6366F1] border-indigo-200',
    badge: 'Supported ITR-3 / ITR-4',
    badgeTone: 'bg-indigo-50 text-[#6366F1] border-indigo-200',
  },
]

const PRODUCT_SHOWCASE_TABS = [
  {
    id: 'clients',
    label: 'Client management',
    title: 'Client Directory & Practice Overview',
    caption:
      'Keep every client profile, assessment period, document checklist, and review status organized in one place. Screen shown uses synthetic demonstration profiles.',
    image: '/previews/client-management.png',
    alt: 'CA Bharat AI client directory showing synthetic taxpayer profiles and scenario workspace',
  },
  {
    id: 'documents',
    label: 'Document review',
    title: 'Tailored Document Collection & Review',
    caption:
      'Track required documents by client income profile, inspect extracted amounts next to their source pages, and highlight missing evidence before filing.',
    image: '/previews/document-review.png',
    alt: 'CA Bharat AI document review screen displaying synthetic client document checklist and extracted summary',
  },
  {
    id: 'reconciliation',
    label: 'Financial reconciliation',
    title: 'Cross-Document Financial Reconciliation',
    caption:
      'Compare reported income, deductions, and bank or sales activity side by side so mismatched interest, rent, or tax credit differences stand out early.',
    image: '/previews/financial-reconciliation.png',
    alt: 'CA Bharat AI financial reconciliation screen comparing synthetic business figures and tax calculations',
  },
  {
    id: 'itr',
    label: 'ITR preparation',
    title: 'Schedule-by-Schedule ITR Preparation',
    caption:
      'Review source pages alongside prepared return schedules, copy clean figures for portal entry, and spot incomplete or manual review fields immediately.',
    image: '/previews/itr-preparation.png',
    alt: 'CA Bharat AI ITR preparation studio showing source document preview and return schedules for synthetic case',
  },
  {
    id: 'insights',
    label: 'Annual financial insights',
    title: 'Annual Financial Eye-Opener for Clients',
    caption:
      'Turn reviewed annual tax records into clear visual summaries covering gross income, tax posture, and key financial takeaways clients can act on.',
    image: '/previews/annual-insights.png',
    alt: 'CA Bharat AI annual financial insights view summarizing synthetic income, tax credits, and governance status',
  },
]

const VISION_TIERS = [
  {
    tier: 'SILVER',
    badge: 'Current prototype',
    badgeStyle: 'bg-emerald-50 text-emerald-800 border-emerald-200',
    cardAccent: 'border-t-4 border-t-[#10B981]',
    title: 'Annual Financial Eye-Opener.',
    items: [
      'Income tax preparation.',
      'Annual financial review.',
      'Financial snapshot.',
      'Customer-friendly reports.',
    ],
  },
  {
    tier: 'GOLD',
    badge: 'Future offering',
    badgeStyle: 'bg-slate-100 text-slate-700 border-slate-200',
    cardAccent: 'border-t-4 border-t-[#2563EB]',
    title: 'Monthly Financial Intelligence.',
    items: [
      'Monthly financial overview.',
      'Expense analysis.',
      'Cash flow insights.',
      'Financial observations.',
    ],
  },
  {
    tier: 'PLATINUM',
    badge: 'Future offering',
    badgeStyle: 'bg-slate-100 text-slate-700 border-slate-200',
    cardAccent: 'border-t-4 border-t-[#10243E]',
    title: 'Connected Wealth Guidance.',
    items: [
      'Comprehensive financial overview.',
      'Financial planning.',
      'Investment visibility.',
      'Compliant advisory partnerships.',
    ],
  },
]

export default function WorkflowMainPage() {
  const navigate = useNavigate()
  const appContext = useContext(AppContext)
  const clients = appContext ? appContext.clients || [] : []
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

  const [mobileMenuOpen, setMobileMenuOpen] = useState(false)
  const [activeProductTab, setActiveProductTab] = useState('itr')
  const [showSignInModal, setShowSignInModal] = useState(false)
  const [showCustomersModal, setShowCustomersModal] = useState(false)
  const [showAuthModal, setShowAuthModal] = useState(false)
  const [customerSearch, setCustomerSearch] = useState('')

  // Login & Firm Registration modal state (preserves full existing auth capabilities)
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

  useEffect(() => {
    if (!mobileMenuOpen) return undefined
    const onKeyDown = (event) => {
      if (event.key === 'Escape') {
        setMobileMenuOpen(false)
      }
    }
    window.addEventListener('keydown', onKeyDown)
    return () => window.removeEventListener('keydown', onKeyDown)
  }, [mobileMenuOpen])

  const scrollToSection = (sectionId) => {
    setMobileMenuOpen(false)
    if (typeof document === 'undefined' || typeof window === 'undefined') return
    const target = document.getElementById(sectionId)
    if (target) {
      const top = Math.max(0, target.getBoundingClientRect().top + window.scrollY - 68)
      window.scrollTo({ top, behavior: 'smooth' })
    }
  }

  const handleOpenDemo = () => {
    setMobileMenuOpen(false)
    navigate('/firm-clients?tab=CLIENTS')
  }

  const handleExploreWorkspace = () => {
    setMobileMenuOpen(false)
    navigate('/dashboard')
  }

  const handlePanelLogin = async (e) => {
    e.preventDefault()
    if (!appContext?.signInBackendSession) {
      setShowSignInModal(false)
      setShowAuthModal(true)
      return
    }
    setPanelError(null)
    if (!loginUsername.trim() || !loginPassword) {
      setPanelError('Enter both account username or email and password.')
      return
    }
    setPanelBusy(true)
    try {
      const session = await appContext.signInBackendSession({
        username: loginUsername.trim(),
        credential: loginPassword,
      })
      setLoginPassword('')
      setShowSignInModal(false)
      navigate(session?.role === 'CLIENT' ? '/portal' : '/dashboard')
    } catch (err) {
      setPanelError(err?.message || 'Unable to sign in. Please verify your credentials.')
    } finally {
      setPanelBusy(false)
    }
  }

  const handlePanelRegister = async (e) => {
    e.preventDefault()
    if (!appContext?.registerFirmAccount) {
      setShowSignInModal(false)
      setShowAuthModal(true)
      return
    }
    setPanelError(null)
    if (
      !firmForm.firmName.trim() ||
      !firmForm.partnerName.trim() ||
      !firmForm.email.trim() ||
      firmForm.password.length < 8
    ) {
      setPanelError('Firm name, partner name, email, and an 8+ character password are required.')
      return
    }
    setPanelBusy(true)
    try {
      await appContext.registerFirmAccount(firmForm)
      setFirmForm({ firmName: '', icaiFrn: '', partnerName: '', email: '', password: '' })
      setShowSignInModal(false)
      navigate('/firm-clients')
    } catch (err) {
      setPanelError(err?.message || 'Unable to register CA firm.')
    } finally {
      setPanelBusy(false)
    }
  }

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

  const activeShowcase =
    PRODUCT_SHOWCASE_TABS.find((tab) => tab.id === activeProductTab) || PRODUCT_SHOWCASE_TABS[0]

  return (
    <div className="min-h-screen bg-[#F5F7FB] text-[#172B45] font-sans flex flex-col justify-between antialiased">
      {/* SECTION 1 — PREMIUM NAVIGATION */}
      <header className="border-b border-[#E2E8F0] bg-white/95 backdrop-blur-xs sticky top-0 z-30">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 h-16 flex items-center justify-between gap-4">
          <button
            type="button"
            onClick={() => scrollToSection('home')}
            className="text-left focus:outline-hidden cursor-pointer shrink-0"
            aria-label="CA Bharat AI Home"
          >
            <Logo size="md" theme="light" showSubtitle={false} />
          </button>

          {/* Center Section Links */}
          <nav aria-label="Primary sections" className="hidden lg:flex items-center gap-6">
            {NAV_LINKS.map((link) => (
              <a
                key={link.id}
                href={`#${link.id}`}
                onClick={(e) => {
                  e.preventDefault()
                  scrollToSection(link.id)
                }}
                className="text-xs font-semibold text-[#172B45] hover:text-[#2563EB] transition-colors whitespace-nowrap"
              >
                {link.label}
              </a>
            ))}
          </nav>

          {/* Right Actions */}
          <div className="hidden md:flex items-center gap-2.5 shrink-0">
            {authSession?.access_token ? (
              <>
                <button
                  type="button"
                  onClick={handleExploreWorkspace}
                  className="px-3.5 py-2 text-xs font-semibold rounded-lg border border-[#E2E8F0] bg-white hover:bg-[#F5F7FB] text-[#10243E] transition-colors cursor-pointer"
                >
                  Open Workspace
                </button>
                <button
                  type="button"
                  onClick={() => appContext?.signOutBackendSession?.()}
                  className="px-3 py-2 text-xs font-semibold rounded-lg border border-[#E2E8F0] text-[#64748B] hover:text-[#DC2626] hover:bg-red-50 transition-colors inline-flex items-center gap-1 cursor-pointer"
                >
                  <LogOut className="w-3.5 h-3.5" />
                  <span>Sign Out</span>
                </button>
              </>
            ) : (
              <button
                type="button"
                data-testid="landing-signin-btn"
                onClick={() => {
                  setPanelError(null)
                  setPanelTab('SIGN_IN')
                  setShowSignInModal(true)
                }}
                className="px-3.5 py-2 text-xs font-semibold rounded-lg border border-[#E2E8F0] bg-white hover:bg-[#F5F7FB] text-[#10243E] transition-colors cursor-pointer"
              >
                Sign In
              </button>
            )}
            <button
              type="button"
              data-testid="landing-explore-demo-btn"
              onClick={handleOpenDemo}
              className="px-4 py-2 text-xs font-bold rounded-lg bg-[#10243E] hover:bg-[#17375B] text-white transition-colors inline-flex items-center gap-1.5 cursor-pointer"
            >
              <PlayCircle className="w-3.5 h-3.5 text-[#10B981]" />
              <span>Explore Demo</span>
            </button>
          </div>

          {/* Mobile Menu Toggle */}
          <button
            type="button"
            onClick={() => setMobileMenuOpen((prev) => !prev)}
            className="lg:hidden p-2 rounded-lg text-[#10243E] hover:bg-[#F5F7FB] border border-[#E2E8F0] cursor-pointer"
            aria-label={mobileMenuOpen ? 'Close navigation menu' : 'Open navigation menu'}
            aria-expanded={mobileMenuOpen}
          >
            {mobileMenuOpen ? <X className="w-5 h-5" /> : <Menu className="w-5 h-5" />}
          </button>
        </div>

        {/* Mobile Drawer Menu */}
        {mobileMenuOpen && (
          <div className="lg:hidden border-t border-[#E2E8F0] bg-white px-4 py-4 space-y-3 shadow-sm">
            <nav aria-label="Mobile navigation" className="flex flex-col gap-1.5">
              {NAV_LINKS.map((link) => (
                <a
                  key={link.id}
                  href={`#${link.id}`}
                  onClick={(e) => {
                    e.preventDefault()
                    scrollToSection(link.id)
                  }}
                  className="px-3 py-2 rounded-lg text-sm font-semibold text-[#172B45] hover:bg-[#F5F7FB] hover:text-[#2563EB]"
                >
                  {link.label}
                </a>
              ))}
            </nav>
            <div className="pt-2 border-t border-[#E2E8F0] flex flex-col sm:flex-row gap-2">
              {authSession?.access_token ? (
                <button
                  type="button"
                  onClick={handleExploreWorkspace}
                  className="flex-1 py-2.5 rounded-lg border border-[#E2E8F0] bg-white text-[#10243E] text-xs font-bold cursor-pointer"
                >
                  Open Workspace
                </button>
              ) : (
                <button
                  type="button"
                  onClick={() => {
                    setMobileMenuOpen(false)
                    setPanelTab('SIGN_IN')
                    setShowSignInModal(true)
                  }}
                  className="flex-1 py-2.5 rounded-lg border border-[#E2E8F0] bg-white text-[#10243E] text-xs font-bold cursor-pointer"
                >
                  Sign In
                </button>
              )}
              <button
                type="button"
                onClick={handleOpenDemo}
                className="flex-1 py-2.5 rounded-lg bg-[#10243E] text-white text-xs font-bold cursor-pointer"
              >
                Explore Demo
              </button>
            </div>
          </div>
        )}
      </header>

      <main className="flex-1">
        {/* SECTION 2 — HERO */}
        <section
          id="home"
          className="scroll-mt-20 bg-[#FAF9F6] border-b border-[#E2E8F0] relative overflow-hidden"
        >
          <div
            aria-hidden="true"
            className="pointer-events-none absolute inset-0 opacity-45"
            style={{
              backgroundImage:
                'radial-gradient(circle at 15% 15%, rgba(37, 99, 235, 0.08), transparent 45%), radial-gradient(circle at 85% 20%, rgba(13, 148, 136, 0.08), transparent 40%)',
            }}
          />

          <div className="relative max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-12 sm:py-16 lg:py-20">
            <div className="grid grid-cols-1 lg:grid-cols-12 gap-10 lg:gap-12 items-center">
              {/* Hero Left Copy */}
              <div className="lg:col-span-6 space-y-6">
                <p className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-white border border-[#E2E8F0] text-[11px] font-bold tracking-wider uppercase text-[#0D9488] shadow-2xs">
                  <ShieldCheck className="w-3.5 h-3.5 text-[#10B981]" />
                  <span>BUILT FOR INDIA&apos;S CHARTERED ACCOUNTANTS</span>
                </p>

                <h1 className="text-4xl sm:text-5xl font-extrabold text-[#10243E] font-display tracking-tight leading-[1.08]">
                  Less paperwork.
                  <br />
                  More practice.
                  <br />
                  Greater client value.
                </h1>

                <p className="text-base sm:text-lg text-[#172B45]/90 leading-relaxed max-w-xl">
                  Simplify tax preparation, uncover financial discrepancies and deliver meaningful
                  financial insights to every client — all from one intelligent workspace.
                </p>

                <div className="flex flex-wrap items-center gap-3 pt-1">
                  <button
                    type="button"
                    data-testid="hero-explore-workspace-btn"
                    onClick={handleExploreWorkspace}
                    className="px-6 py-3 rounded-xl bg-[#10243E] hover:bg-[#17375B] text-white text-sm font-bold inline-flex items-center gap-2 shadow-sm transition-colors cursor-pointer"
                  >
                    <span>Explore Your Workspace</span>
                    <ArrowRight className="w-4 h-4 text-[#10B981]" />
                  </button>

                  <button
                    type="button"
                    data-testid="hero-experience-demo-btn"
                    onClick={handleOpenDemo}
                    className="px-6 py-3 rounded-xl bg-white hover:bg-[#F5F7FB] text-[#10243E] border border-[#E2E8F0] text-sm font-bold inline-flex items-center gap-2 shadow-2xs transition-colors cursor-pointer"
                  >
                    <PlayCircle className="w-4 h-4 text-[#2563EB]" />
                    <span>Experience a Demo</span>
                  </button>
                </div>

                <div className="pt-2 flex flex-wrap items-center gap-x-4 gap-y-1.5 text-xs">
                  <span className="font-bold text-[#2563EB]">
                    File better. Understand more. Advise all year.
                  </span>
                  <span className="hidden sm:inline text-[#64748B]" aria-hidden="true">•</span>
                  <span className="text-[#64748B] font-medium">
                    AI assists · Rules calculate · CA decides
                  </span>
                </div>

                {/* Accessible Client Management Entry Links */}
                <div className="pt-2 flex flex-wrap items-center gap-3 text-xs border-t border-[#E2E8F0]/80">
                  <button
                    type="button"
                    data-testid="btn-add-new-customer"
                    onClick={() => navigate('/firm-clients?action=add')}
                    className="inline-flex items-center gap-1.5 font-semibold text-[#10243E] hover:text-[#2563EB] transition-colors cursor-pointer py-1"
                  >
                    <UserPlus className="w-3.5 h-3.5 text-[#2563EB]" />
                    <span>{t('add_new_customer')}</span>
                  </button>
                  <span className="text-[#E2E8F0]">|</span>
                  <button
                    type="button"
                    data-testid="btn-existing-customers"
                    onClick={() => setShowCustomersModal(true)}
                    className="inline-flex items-center gap-1.5 font-semibold text-[#10243E] hover:text-[#2563EB] transition-colors cursor-pointer py-1"
                  >
                    <Users className="w-3.5 h-3.5 text-[#0D9488]" />
                    <span>{t('existing_customers')}</span>
                  </button>
                </div>
              </div>

              {/* Hero Right Real Workspace Showcase */}
              <div className="lg:col-span-6">
                <div className="rounded-2xl bg-white border border-[#E2E8F0] shadow-xl overflow-hidden">
                  <div className="px-4 py-2.5 bg-[#10243E] text-white flex items-center justify-between gap-2">
                    <div className="flex items-center gap-1.5">
                      <span className="w-2.5 h-2.5 rounded-full bg-slate-500/70" />
                      <span className="w-2.5 h-2.5 rounded-full bg-slate-500/70" />
                      <span className="w-2.5 h-2.5 rounded-full bg-slate-500/70" />
                    </div>
                    <span className="text-[11px] font-medium text-slate-300 truncate">
                      CA Bharat AI Workspace · Synthetic Case Preview
                    </span>
                    <span className="px-2 py-0.5 rounded bg-[#17375B] text-[10px] font-semibold text-emerald-300 whitespace-nowrap shrink-0">
                      CA Reviewed
                    </span>
                  </div>
                  <div className="bg-[#F5F7FB] p-2 sm:p-3">
                    <img
                      src="/previews/itr-preparation.png"
                      alt="CA Bharat AI preparation studio displaying source financial document alongside return schedules"
                      width={1024}
                      height={640}
                      className="w-full h-auto rounded-lg border border-[#E2E8F0] object-cover"
                    />
                  </div>
                  <div className="px-4 py-3 bg-white border-t border-[#E2E8F0] flex flex-wrap items-center justify-between gap-2 text-xs text-[#64748B]">
                    <span>Actual workspace view showing synthetic client review</span>
                    <button
                      type="button"
                      onClick={() => scrollToSection('product-showcase')}
                      className="font-semibold text-[#2563EB] hover:underline inline-flex items-center gap-1 cursor-pointer"
                    >
                      <span>View all workspace screens</span>
                      <ChevronRight className="w-3.5 h-3.5" />
                    </button>
                  </div>
                </div>
              </div>
            </div>
          </div>
        </section>

        {/* SECTION 3 — UNDERSTAND THE CA'S PROBLEMS */}
        <section className="py-16 sm:py-20 bg-white border-b border-[#E2E8F0]">
          <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 space-y-10">
            <div className="max-w-3xl space-y-3">
              <h2 className="text-3xl sm:text-4xl font-extrabold text-[#10243E] font-display tracking-tight">
                Your expertise deserves more than paperwork.
              </h2>
              <p className="text-base text-[#64748B] leading-relaxed">
                Every tax season brings hours of collecting documents, checking financial records,
                resolving discrepancies and preparing returns. CA Bharat AI helps simplify this work
                so you can focus on professional judgment and client relationships.
              </p>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-5">
              {CA_PROBLEMS.map((problem) => {
                const Icon = problem.icon
                return (
                  <article
                    key={problem.title}
                    className="rounded-2xl border border-[#E2E8F0] bg-[#FAF9F6] p-6 flex flex-col justify-between gap-4 hover:border-[#2563EB]/40 transition-colors"
                  >
                    <div className="space-y-3">
                      <div
                        className={`w-10 h-10 rounded-xl border flex items-center justify-center ${problem.accent}`}
                      >
                        <Icon className="w-5 h-5" />
                      </div>
                      <h3 className="text-base font-bold text-[#10243E] font-display leading-snug">
                        {problem.title}
                      </h3>
                      <p className="text-sm text-[#64748B] leading-relaxed">
                        {problem.description}
                      </p>
                    </div>
                  </article>
                )
              })}
            </div>
          </div>
        </section>

        {/* SECTION 4 — OUR SOLUTIONS (Bento Layout) */}
        <section id="solutions" className="scroll-mt-20 py-16 sm:py-20 bg-[#F5F7FB] border-b border-[#E2E8F0]">
          <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 space-y-10">
            <div className="max-w-3xl space-y-2">
              <p className="text-xs font-bold uppercase tracking-wider text-[#2563EB]">
                Our Solutions
              </p>
              <h2 className="text-3xl sm:text-4xl font-extrabold text-[#10243E] font-display tracking-tight">
                One intelligent workspace for your entire practice.
              </h2>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-12 gap-5">
              {/* Card 1: Wide feature with Document preview */}
              <div className="md:col-span-7 cb-card p-6 sm:p-7 flex flex-col justify-between gap-5">
                <div className="space-y-2.5 max-w-xl">
                  <div className="w-10 h-10 rounded-xl bg-blue-50 text-[#2563EB] border border-blue-200 flex items-center justify-center">
                    <FolderOpen className="w-5 h-5" />
                  </div>
                  <h3 className="text-xl font-bold text-[#10243E] font-display">
                    Effortless Document Handling
                  </h3>
                  <p className="text-sm text-[#64748B] leading-relaxed">
                    Organize information from salary certificates, bank statements, invoices and
                    business records.
                  </p>
                </div>
                <div className="rounded-xl overflow-hidden border border-[#E2E8F0] bg-[#FAF9F6]">
                  <img
                    src="/previews/document-review.png"
                    alt="Organized client document checklist preview"
                    loading="lazy"
                    decoding="async"
                    width={1024}
                    height={640}
                    className="w-full h-52 sm:h-60 object-cover object-top"
                  />
                </div>
              </div>

              {/* Card 2 + Card 3 stacked right */}
              <div className="md:col-span-5 flex flex-col gap-5">
                <div className="cb-card p-6 sm:p-7 flex-1 flex flex-col justify-center space-y-3 bg-white">
                  <div className="w-10 h-10 rounded-xl bg-teal-50 text-[#0D9488] border border-teal-200 flex items-center justify-center">
                    <ShieldCheck className="w-5 h-5" />
                  </div>
                  <h3 className="text-lg font-bold text-[#10243E] font-display">
                    Financial Accuracy
                  </h3>
                  <p className="text-sm text-[#64748B] leading-relaxed">
                    Identify missing information, inconsistencies and duplicate entries before
                    preparing returns.
                  </p>
                </div>

                <div className="rounded-2xl border border-[#17375B] bg-[#10243E] text-white shadow-xs p-6 sm:p-7 flex-1 flex flex-col justify-center space-y-3">
                  <div className="w-10 h-10 rounded-xl bg-[#17375B] text-[#10B981] border border-[#2B4C7E] flex items-center justify-center">
                    <Scale className="w-5 h-5" />
                  </div>
                  <h3 className="text-lg font-bold text-white font-display">
                    Smart Financial Review
                  </h3>
                  <p className="text-sm text-slate-300 leading-relaxed">
                    Compare financial records and resolve mismatched income, expenses and tax
                    credits.
                  </p>
                </div>
              </div>

              {/* Card 4: Simplified Tax Preparation */}
              <div className="md:col-span-5 cb-card p-6 sm:p-7 flex flex-col justify-between gap-4 bg-white">
                <div className="space-y-3">
                  <div className="w-10 h-10 rounded-xl bg-blue-50 text-[#2563EB] border border-blue-200 flex items-center justify-center">
                    <FileCheck2 className="w-5 h-5" />
                  </div>
                  <h3 className="text-lg font-bold text-[#10243E] font-display">
                    Simplified Tax Preparation
                  </h3>
                  <p className="text-sm text-[#64748B] leading-relaxed">
                    Review organized calculations and prepare applicable income tax returns with
                    greater ease.
                  </p>
                </div>
                <div className="pt-3 border-t border-[#E2E8F0] flex items-center justify-between text-xs text-[#64748B]">
                  <span>Side-by-side source review &amp; edit history</span>
                  <CheckCircle2 className="w-4 h-4 text-[#10B981]" />
                </div>
              </div>

              {/* Card 5: Ready-to-Review Financial Reports */}
              <div className="md:col-span-4 cb-card p-6 sm:p-7 flex flex-col justify-between gap-4 bg-white">
                <div className="space-y-3">
                  <div className="w-10 h-10 rounded-xl bg-emerald-50 text-[#10B981] border border-emerald-200 flex items-center justify-center">
                    <FileSpreadsheet className="w-5 h-5" />
                  </div>
                  <h3 className="text-lg font-bold text-[#10243E] font-display">
                    Ready-to-Review Financial Reports
                  </h3>
                  <p className="text-sm text-[#64748B] leading-relaxed">
                    Receive organized financial workpapers, preparation reports and filing
                    worksheets.
                  </p>
                </div>
                <div className="pt-3 border-t border-[#E2E8F0] flex items-center justify-between text-xs text-[#64748B]">
                  <span>Prepared for CA verification</span>
                  <FileText className="w-4 h-4 text-[#0D9488]" />
                </div>
              </div>

              {/* Card 6: Financial Intelligence */}
              <div className="md:col-span-3 cb-card p-6 sm:p-7 flex flex-col justify-between gap-4 bg-[#FAF9F6]">
                <div className="space-y-3">
                  <div className="w-10 h-10 rounded-xl bg-teal-50 text-[#0D9488] border border-teal-200 flex items-center justify-center">
                    <TrendingUp className="w-5 h-5" />
                  </div>
                  <h3 className="text-lg font-bold text-[#10243E] font-display">
                    Financial Intelligence
                  </h3>
                  <p className="text-sm text-[#64748B] leading-relaxed">
                    Help clients understand their income, expenses, profitability and overall
                    financial position.
                  </p>
                </div>
                <button
                  type="button"
                  onClick={() => scrollToSection('financial-intelligence')}
                  className="text-xs font-bold text-[#0D9488] hover:underline inline-flex items-center gap-1 cursor-pointer self-start"
                >
                  <span>Explore Advisory Vision</span>
                  <ArrowRight className="w-3.5 h-3.5" />
                </button>
              </div>
            </div>
          </div>
        </section>

        {/* SECTION 5 — TWO CONNECTED SOLUTIONS */}
        <section className="py-16 sm:py-20 bg-[#FAF9F6] border-b border-[#E2E8F0]">
          <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 space-y-10">
            <div className="max-w-2xl space-y-2">
              <p className="text-xs font-bold uppercase tracking-wider text-[#0D9488]">
                Connected Practice Growth
              </p>
              <h2 className="text-3xl sm:text-4xl font-extrabold text-[#10243E] font-display tracking-tight">
                One relationship. Two opportunities.
              </h2>
            </div>

            <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
              {/* Solution One — Intelligent Tax Preparation */}
              <div className="rounded-2xl bg-white border border-[#E2E8F0] border-t-4 border-t-[#2563EB] p-7 sm:p-8 shadow-xs flex flex-col justify-between space-y-6">
                <div className="space-y-4">
                  <div className="flex items-center justify-between gap-2">
                    <span className="px-2.5 py-1 rounded-md bg-blue-50 text-[#2563EB] border border-blue-200 text-[11px] font-bold uppercase tracking-wider">
                      Solution One
                    </span>
                    <FileCheck2 className="w-5 h-5 text-[#2563EB]" />
                  </div>
                  <div>
                    <h3 className="text-2xl font-extrabold text-[#10243E] font-display">
                      Intelligent Tax Preparation
                    </h3>
                    <p className="text-sm font-medium text-[#2563EB] mt-1">
                      From client documents to reviewed income tax returns.
                    </p>
                  </div>
                  <ul className="grid grid-cols-1 sm:grid-cols-2 gap-2.5 pt-2">
                    {[
                      'Client onboarding.',
                      'Document collection.',
                      'Financial information organization.',
                      'Financial discrepancy identification.',
                      'Tax calculations.',
                      'ITR preparation.',
                      'Professional review.',
                      'Filing workpapers.',
                    ].map((item) => (
                      <li key={item} className="flex items-start gap-2 text-sm text-[#172B45]">
                        <Check className="w-4 h-4 text-[#2563EB] shrink-0 mt-0.5" />
                        <span>{item}</span>
                      </li>
                    ))}
                  </ul>
                </div>

                <div className="pt-4 border-t border-[#E2E8F0]">
                  <button
                    type="button"
                    onClick={() => navigate('/tax-reconciliation')}
                    className="inline-flex items-center gap-1.5 text-sm font-bold text-[#2563EB] hover:text-blue-700 cursor-pointer"
                  >
                    <span>Open Tax Preparation Workspace</span>
                    <ArrowRight className="w-4 h-4" />
                  </button>
                </div>
              </div>

              {/* Solution Two — Financial Intelligence */}
              <div className="rounded-2xl bg-white border border-[#E2E8F0] border-t-4 border-t-[#0D9488] p-7 sm:p-8 shadow-xs flex flex-col justify-between space-y-6">
                <div className="space-y-4">
                  <div className="flex items-center justify-between gap-2">
                    <span className="px-2.5 py-1 rounded-md bg-teal-50 text-[#0D9488] border border-teal-200 text-[11px] font-bold uppercase tracking-wider">
                      Solution Two
                    </span>
                    <TrendingUp className="w-5 h-5 text-[#0D9488]" />
                  </div>
                  <div>
                    <h3 className="text-2xl font-extrabold text-[#10243E] font-display">
                      Financial Intelligence
                    </h3>
                    <p className="text-sm font-medium text-[#0D9488] mt-1">
                      Beyond tax filing. Towards year-round client value.
                    </p>
                  </div>
                  <ul className="grid grid-cols-1 sm:grid-cols-2 gap-2.5 pt-2">
                    {[
                      'Annual financial overview.',
                      'Income and expense insights.',
                      'Business profitability.',
                      'Tax position.',
                      'Customer-friendly financial reports.',
                      'Future monthly financial monitoring.',
                    ].map((item) => (
                      <li key={item} className="flex items-start gap-2 text-sm text-[#172B45]">
                        <Check className="w-4 h-4 text-[#10B981] shrink-0 mt-0.5" />
                        <span>{item}</span>
                      </li>
                    ))}
                  </ul>
                </div>

                <div className="pt-4 border-t border-[#E2E8F0]">
                  <button
                    type="button"
                    onClick={() => navigate('/insights-delivery')}
                    className="inline-flex items-center gap-1.5 text-sm font-bold text-[#0D9488] hover:text-teal-800 cursor-pointer"
                  >
                    <span>Open Financial Insights</span>
                    <ArrowRight className="w-4 h-4" />
                  </button>
                </div>
              </div>
            </div>
          </div>
        </section>

        {/* SECTION 6 — HOW IT WORKS (Horizontal Desktop / Vertical Mobile) */}
        <section id="how-it-works" className="scroll-mt-20 py-16 sm:py-20 bg-white border-b border-[#E2E8F0]">
          <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 space-y-10">
            <div className="max-w-2xl space-y-2">
              <p className="text-xs font-bold uppercase tracking-wider text-[#2563EB]">
                How It Works
              </p>
              <h2 className="text-3xl sm:text-4xl font-extrabold text-[#10243E] font-display tracking-tight">
                Four simple steps to a smarter practice.
              </h2>
            </div>

            <div className="relative">
              {/* Desktop horizontal connector */}
              <div
                aria-hidden="true"
                className="hidden lg:block absolute top-11 left-[12%] right-[12%] h-0.5 bg-[#E2E8F0]"
              />

              {/* Mobile vertical timeline spine */}
              <div
                aria-hidden="true"
                className="lg:hidden absolute top-6 bottom-6 left-6 w-0.5 bg-[#E2E8F0]"
              />

              <div className="grid grid-cols-1 lg:grid-cols-4 gap-6 relative">
                {HOW_IT_WORKS_STEPS.map((item) => {
                  const Icon = item.icon
                  return (
                    <div
                      key={item.step}
                      className="flex lg:flex-col items-start lg:items-stretch gap-4 lg:gap-4"
                    >
                      <div
                        className={`w-12 h-12 rounded-2xl border flex items-center justify-center shrink-0 relative z-10 shadow-2xs ${item.tone}`}
                      >
                        <Icon className="w-5 h-5" />
                      </div>
                      <div className="cb-card p-5 flex-1 w-full bg-[#FAF9F6]">
                        <span className="text-[11px] font-bold tracking-wider uppercase text-[#2563EB] block mb-1">
                          {item.step}
                        </span>
                        <h3 className="text-lg font-bold text-[#10243E] font-display">
                          {item.title}
                        </h3>
                        <p className="text-sm text-[#64748B] mt-1.5 leading-relaxed">
                          {item.description}
                        </p>
                      </div>
                    </div>
                  )
                })}
              </div>
            </div>
          </div>
        </section>

        {/* SECTION 7 — BUILT FOR DIFFERENT CLIENTS */}
        <section className="py-16 sm:py-20 bg-[#F5F7FB] border-b border-[#E2E8F0]">
          <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 space-y-10">
            <div className="flex flex-col md:flex-row md:items-end justify-between gap-4">
              <div className="max-w-2xl space-y-2">
                <p className="text-xs font-bold uppercase tracking-wider text-[#0D9488]">
                  Client Coverage
                </p>
                <h2 className="text-3xl sm:text-4xl font-extrabold text-[#10243E] font-display tracking-tight">
                  Every client is different. Your workspace should understand that.
                </h2>
              </div>

              <button
                type="button"
                onClick={handleOpenDemo}
                className="px-5 py-2.5 rounded-xl bg-[#10243E] hover:bg-[#17375B] text-white text-xs font-bold inline-flex items-center gap-2 self-start md:self-auto cursor-pointer shrink-0"
              >
                <PlayCircle className="w-4 h-4 text-[#10B981]" />
                <span>Explore Demo</span>
              </button>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-5">
              {CLIENT_SEGMENTS.map((segment) => {
                const Icon = segment.icon
                return (
                  <div
                    key={segment.label}
                    className="cb-card p-6 flex flex-col justify-between gap-5 bg-white hover:border-[#2563EB]/40 transition-colors"
                  >
                    <div className="space-y-3">
                      <div className="flex items-center justify-between gap-2">
                        <div
                          className={`w-10 h-10 rounded-xl border flex items-center justify-center ${segment.accent}`}
                        >
                          <Icon className="w-5 h-5" />
                        </div>
                        <span
                          className={`text-[10.5px] font-bold px-2.5 py-0.5 rounded-full border ${segment.badgeTone}`}
                        >
                          {segment.badge}
                        </span>
                      </div>
                      <p className="text-[11px] font-bold tracking-wider uppercase text-[#64748B] pt-1">
                        {segment.label}
                      </p>
                      <h3 className="text-base font-bold text-[#10243E] font-display leading-snug">
                        {segment.title}
                      </h3>
                      <p className="text-sm text-[#64748B] leading-relaxed">
                        {segment.description}
                      </p>
                    </div>

                    <button
                      type="button"
                      onClick={handleOpenDemo}
                      className="text-xs font-bold text-[#2563EB] hover:underline inline-flex items-center gap-1 cursor-pointer self-start"
                    >
                      <span>Explore Demo Scenario</span>
                      <ArrowRight className="w-3.5 h-3.5" />
                    </button>
                  </div>
                )
              })}
            </div>
          </div>
        </section>

        {/* SECTION 8 — SHOW THE PRODUCT */}
        <section id="product-showcase" className="scroll-mt-20 py-16 sm:py-20 bg-white border-b border-[#E2E8F0]">
          <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 space-y-8">
            <div className="max-w-2xl space-y-2">
              <p className="text-xs font-bold uppercase tracking-wider text-[#2563EB]">
                Product Preview
              </p>
              <h2 className="text-3xl sm:text-4xl font-extrabold text-[#10243E] font-display tracking-tight">
                See what a smarter CA practice looks like.
              </h2>
            </div>

            {/* Interactive Tabs */}
            <div
              role="tablist"
              aria-label="CA Bharat AI product screens"
              className="flex flex-wrap items-center gap-2"
            >
              {PRODUCT_SHOWCASE_TABS.map((tab) => {
                const selected = tab.id === activeShowcase.id
                return (
                  <button
                    key={tab.id}
                    role="tab"
                    type="button"
                    aria-selected={selected}
                    onClick={() => setActiveProductTab(tab.id)}
                    className={`px-4 py-2 rounded-xl text-xs sm:text-sm font-semibold border transition-colors cursor-pointer ${
                      selected
                        ? 'bg-[#10243E] text-white border-[#10243E] shadow-xs'
                        : 'bg-[#F5F7FB] text-[#172B45] border-[#E2E8F0] hover:bg-slate-100'
                    }`}
                  >
                    {tab.label}
                  </button>
                )
              })}
            </div>

            {/* Desktop Browser Frame */}
            <div
              role="tabpanel"
              aria-label={activeShowcase.title}
              className="rounded-2xl border border-[#E2E8F0] bg-[#FAF9F6] shadow-lg overflow-hidden"
            >
              <div className="px-4 py-3 bg-[#10243E] text-white flex flex-wrap items-center justify-between gap-3">
                <div className="flex items-center gap-2">
                  <span className="w-2.5 h-2.5 rounded-full bg-slate-500/70" />
                  <span className="w-2.5 h-2.5 rounded-full bg-slate-500/70" />
                  <span className="w-2.5 h-2.5 rounded-full bg-slate-500/70" />
                  <span className="ml-2 text-xs font-semibold text-white">{activeShowcase.title}</span>
                </div>
                <span className="text-[11px] px-2.5 py-0.5 rounded bg-[#17375B] text-slate-200 border border-[#2B4C7E]">
                  Synthetic Client Sample
                </span>
              </div>

              <div className="p-3 sm:p-5 bg-[#F5F7FB]">
                <img
                  src={activeShowcase.image}
                  alt={activeShowcase.alt}
                  loading="lazy"
                  decoding="async"
                  width={1024}
                  height={640}
                  className="w-full h-auto rounded-xl border border-[#E2E8F0] shadow-xs"
                />
              </div>

              <div className="px-5 py-4 bg-white border-t border-[#E2E8F0] flex flex-col sm:flex-row sm:items-center justify-between gap-3">
                <p className="text-sm text-[#64748B]">{activeShowcase.caption}</p>
                <button
                  type="button"
                  onClick={handleExploreWorkspace}
                  className="text-xs font-bold text-[#2563EB] hover:underline inline-flex items-center gap-1 shrink-0 cursor-pointer"
                >
                  <span>Open in Workspace</span>
                  <ArrowRight className="w-3.5 h-3.5" />
                </button>
              </div>
            </div>
          </div>
        </section>

        {/* SECTION 9 — OUR LONG-TERM VISION */}
        <section
          id="financial-intelligence"
          className="scroll-mt-20 py-16 sm:py-20 bg-[#FAF9F6] border-b border-[#E2E8F0]"
        >
          <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 space-y-10">
            <div className="max-w-3xl space-y-3">
              <p className="text-xs font-bold uppercase tracking-wider text-[#0D9488]">
                Financial Intelligence Vision
              </p>
              <h2 className="text-3xl sm:text-4xl font-extrabold text-[#10243E] font-display tracking-tight">
                Beyond tax season. With your clients all year.
              </h2>
              <p className="text-base text-[#64748B] leading-relaxed">
                CA Bharat AI aims to help Chartered Accountants build stronger, continuous financial
                relationships with their clients.
              </p>
            </div>

            <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
              {VISION_TIERS.map((card) => (
                <div
                  key={card.tier}
                  className={`cb-card p-7 bg-white flex flex-col justify-between gap-6 ${card.cardAccent}`}
                >
                  <div className="space-y-4">
                    <div className="flex items-center justify-between gap-2">
                      <span className="text-xs font-extrabold tracking-widest text-[#10243E]">
                        {card.tier}
                      </span>
                      <span
                        className={`text-[11px] font-bold px-2.5 py-0.5 rounded-full border ${card.badgeStyle}`}
                      >
                        {card.badge}
                      </span>
                    </div>

                    <h3 className="text-xl font-bold text-[#10243E] font-display">{card.title}</h3>

                    <ul className="space-y-2.5 pt-2 border-t border-[#E2E8F0]">
                      {card.items.map((item) => (
                        <li key={item} className="flex items-start gap-2.5 text-sm text-[#172B45]">
                          <CheckCircle2 className="w-4 h-4 text-[#0D9488] shrink-0 mt-0.5" />
                          <span>{item}</span>
                        </li>
                      ))}
                    </ul>
                  </div>
                </div>
              ))}
            </div>
          </div>
        </section>

        {/* SECTION 10 — PROFESSIONAL CONTROL AND TRUST */}
        <section id="about-us" className="scroll-mt-20 py-16 sm:py-20 bg-white border-b border-[#E2E8F0]">
          <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
            <div className="grid grid-cols-1 lg:grid-cols-12 gap-8 lg:gap-12 items-start">
              <div className="lg:col-span-5 space-y-3">
                <p className="text-xs font-bold uppercase tracking-wider text-[#2563EB]">
                  Governance &amp; Trust
                </p>
                <h2 className="text-3xl sm:text-4xl font-extrabold text-[#10243E] font-display tracking-tight">
                  Your judgment. Always in control.
                </h2>
                <p className="text-base text-[#64748B] leading-relaxed">
                  CA Bharat AI assists with financial preparation while keeping professional
                  verification, corrections, approval and filing decisions with the Chartered
                  Accountant.
                </p>
              </div>

              <div className="lg:col-span-7 grid grid-cols-1 sm:grid-cols-2 gap-4">
                {[
                  {
                    icon: ShieldCheck,
                    title: 'CA-led review.',
                    detail: 'Every tax position and adjustment remains under partner oversight.',
                  },
                  {
                    icon: Eye,
                    title: 'Traceable financial information.',
                    detail: 'Extracted values stay linked to source pages and review notes.',
                  },
                  {
                    icon: Lock,
                    title: 'Controlled client access.',
                    detail: 'Separate client portal access keeps practice work organized.',
                  },
                  {
                    icon: CheckCircle2,
                    title: 'Review before filing.',
                    detail: 'Structured pre-filing checklists ensure nothing leaves unverified.',
                  },
                  {
                    icon: Compass,
                    title: 'Client consent and confidentiality.',
                    detail: 'Designed around explicit client consent and clear record boundaries.',
                  },
                ].map((pillar) => {
                  const Icon = pillar.icon
                  return (
                    <div
                      key={pillar.title}
                      className="rounded-xl border border-[#E2E8F0] bg-[#F5F7FB] p-5 flex items-start gap-3.5"
                    >
                      <div className="w-9 h-9 rounded-lg bg-white border border-[#E2E8F0] text-[#0D9488] flex items-center justify-center shrink-0">
                        <Icon className="w-4 h-4" />
                      </div>
                      <div className="space-y-1">
                        <h3 className="text-sm font-bold text-[#10243E]">{pillar.title}</h3>
                        <p className="text-xs text-[#64748B] leading-relaxed">{pillar.detail}</p>
                      </div>
                    </div>
                  )
                })}
              </div>
            </div>
          </div>
        </section>

        {/* SECTION 11 — FINAL CALL TO ACTION */}
        <section className="py-16 sm:py-20 bg-[#10243E] text-white">
          <div className="max-w-4xl mx-auto px-4 sm:px-6 lg:px-8 text-center space-y-6">
            <h2 className="text-3xl sm:text-4xl font-extrabold font-display tracking-tight">
              The future of your CA practice starts here.
            </h2>
            <p className="text-base sm:text-lg text-slate-300 max-w-2xl mx-auto leading-relaxed">
              Spend less time preparing financial information and more time delivering value to your
              clients.
            </p>
            <div className="flex flex-wrap items-center justify-center gap-3 pt-1">
              <button
                type="button"
                onClick={handleExploreWorkspace}
                className="px-6 py-3 rounded-xl bg-[#2563EB] hover:bg-blue-600 text-white text-sm font-bold inline-flex items-center gap-2 transition-colors cursor-pointer"
              >
                <span>Explore CA Bharat AI</span>
                <ArrowRight className="w-4 h-4" />
              </button>
              <button
                type="button"
                onClick={handleOpenDemo}
                className="px-6 py-3 rounded-xl bg-[#17375B] hover:bg-[#1E4470] border border-[#2B4C7E] text-white text-sm font-bold inline-flex items-center gap-2 transition-colors cursor-pointer"
              >
                <PlayCircle className="w-4 h-4 text-[#10B981]" />
                <span>Experience a Demo</span>
              </button>
            </div>
            <p className="text-xs font-semibold text-emerald-300 tracking-wide pt-1">
              File better. Understand more. Advise all year.
            </p>
          </div>
        </section>
      </main>

      {/* SECTION 12 — PROFESSIONAL FOOTER */}
      <footer className="border-t border-[#E2E8F0] bg-white py-10 text-xs text-[#64748B]">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 space-y-8">
          <div className="grid grid-cols-1 md:grid-cols-12 gap-8">
            <div className="md:col-span-5 space-y-3">
              <Logo size="md" theme="light" showSubtitle={false} />
              <p className="text-xs text-[#64748B] leading-relaxed max-w-sm">
                An intelligent, CA-led tax preparation and financial intelligence workspace built to
                help practicing Chartered Accountants in India organize client finances and deliver
                clear advice all year.
              </p>
              <div className="flex flex-wrap items-center gap-2 pt-1">
                <div className="inline-flex items-center gap-1.5 px-2.5 py-1.5 rounded-lg bg-[#F5F7FB] border border-[#E2E8F0]">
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
              </div>
            </div>

            <div className="md:col-span-3 space-y-2.5">
              <h4 className="font-bold text-[#10243E] uppercase tracking-wider text-[11px]">
                Platform
              </h4>
              <ul className="space-y-2">
                <li>
                  <a
                    href="#solutions"
                    onClick={(e) => {
                      e.preventDefault()
                      scrollToSection('solutions')
                    }}
                    className="hover:text-[#2563EB]"
                  >
                    Our Solutions
                  </a>
                </li>
                <li>
                  <a
                    href="#how-it-works"
                    onClick={(e) => {
                      e.preventDefault()
                      scrollToSection('how-it-works')
                    }}
                    className="hover:text-[#2563EB]"
                  >
                    How It Works
                  </a>
                </li>
                <li>
                  <a
                    href="#financial-intelligence"
                    onClick={(e) => {
                      e.preventDefault()
                      scrollToSection('financial-intelligence')
                    }}
                    className="hover:text-[#2563EB]"
                  >
                    Financial Intelligence
                  </a>
                </li>
                <li>
                  <button
                    type="button"
                    onClick={() => {
                      setPanelTab('SIGN_IN')
                      setShowSignInModal(true)
                    }}
                    className="hover:text-[#2563EB] cursor-pointer"
                  >
                    Sign In
                  </button>
                </li>
                <li>
                  <button
                    type="button"
                    onClick={() => navigate('/portal')}
                    className="hover:text-[#2563EB] cursor-pointer"
                  >
                    Client Portal
                  </button>
                </li>
              </ul>
            </div>

            <div className="md:col-span-4 space-y-2.5">
              <h4 className="font-bold text-[#10243E] uppercase tracking-wider text-[11px]">
                Practice Resources &amp; Disclosure
              </h4>
              <ul className="space-y-2">
                <li>
                  <button
                    type="button"
                    onClick={() => navigate('/help')}
                    className="hover:text-[#2563EB] cursor-pointer"
                  >
                    Privacy &amp; Compliance Guide
                  </button>
                </li>
              </ul>
              <p className="text-[11.5px] leading-relaxed text-[#64748B] pt-1">
                CA Bharat AI assists Chartered Accountants in preparing client financial records
                and tax reviews. It does not perform automated return filing and is not affiliated
                with the Income Tax Department, Government of India.
              </p>
            </div>
          </div>

          <div className="pt-6 border-t border-[#E2E8F0] flex flex-col sm:flex-row items-center justify-between gap-2 text-[11px]">
            <span className="font-semibold text-[#10243E]">
              CA Bharat AI · File better. Understand more. Advise all year.
            </span>
            <span>AI assists · Rules calculate · CA decides</span>
          </div>
        </div>
      </footer>

      {/* SIGN IN / REGISTER FIRM / PORTAL MODAL */}
      <Modal
        isOpen={showSignInModal}
        onClose={() => setShowSignInModal(false)}
        title="Sign In to CA Bharat AI"
        subtitle="Access your firm practice workspace, register a CA firm, or open the client portal"
        maxWidth="max-w-md"
      >
        <div className="space-y-4">
          <div className="flex border border-[#E2E8F0] rounded-xl p-1 bg-[#F5F7FB] gap-1 text-xs">
            <button
              type="button"
              onClick={() => {
                setPanelTab('SIGN_IN')
                setPanelError(null)
              }}
              className={`flex-1 py-1.5 rounded-lg font-semibold transition-colors cursor-pointer ${
                panelTab === 'SIGN_IN'
                  ? 'bg-white text-[#10243E] shadow-2xs border border-[#E2E8F0]'
                  : 'text-[#64748B]'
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
                panelTab === 'REGISTER'
                  ? 'bg-white text-[#10243E] shadow-2xs border border-[#E2E8F0]'
                  : 'text-[#64748B]'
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
                panelTab === 'PORTAL'
                  ? 'bg-white text-[#10243E] shadow-2xs border border-[#E2E8F0]'
                  : 'text-[#64748B]'
              }`}
            >
              Client Portal
            </button>
          </div>

          {panelError && (
            <div
              role="alert"
              className="bg-red-50 border border-red-200 text-[#DC2626] rounded-lg p-2.5 text-xs"
            >
              {panelError}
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
                <span>Role &amp; firm session protected</span>
                <button
                  type="button"
                  onClick={() => {
                    setShowSignInModal(false)
                    setShowAuthModal(true)
                  }}
                  className="text-[#2563EB] font-semibold hover:underline cursor-pointer"
                >
                  Token / Session Sign-In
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
                  Invited clients sign in directly to confirm profile details, upload requested
                  documents, answer CA clarifications, and view review summaries.
                </p>
              </div>
              <button
                type="button"
                onClick={() => {
                  setShowSignInModal(false)
                  navigate('/portal')
                }}
                className="w-full py-2.5 rounded-lg bg-[#0D9488] hover:bg-teal-700 text-white font-bold inline-flex items-center justify-center gap-1.5 cursor-pointer"
              >
                <span>Open Client Portal</span>
                <ArrowRight className="w-3.5 h-3.5" />
              </button>
            </div>
          )}
        </div>
      </Modal>

      {/* EXISTING CUSTOMERS SELECTOR MODAL */}
      <Modal
        isOpen={showCustomersModal}
        onClose={() => setShowCustomersModal(false)}
        title="Select Existing Customer"
        subtitle="Choose a customer to open their tax case in your workspace"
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
                <p className="font-bold text-[#10243E] text-sm">No Customers Loaded Yet</p>
                <p className="text-xs text-[#64748B] max-w-md mx-auto leading-relaxed">
                  {!authSession?.access_token
                    ? 'Sign in to load saved customers from your firm workspace, or explore our synthetic demonstration cases.'
                    : 'Your directory is empty. Add a new customer or open the synthetic demo scenarios.'}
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
                      <span>Sign In</span>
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
                        className="px-2.5 py-1.5 rounded-lg bg-blue-50 hover:bg-blue-100 text-[#2563EB] border border-blue-200 font-semibold text-xs cursor-pointer transition-colors"
                      >
                        Documents
                      </button>
                      <button
                        type="button"
                        onClick={() => handleSelectCustomer(client.id)}
                        className="px-3 py-1.5 rounded-lg bg-[#2563EB] hover:bg-blue-700 text-white font-bold text-xs flex items-center gap-1 cursor-pointer transition-colors"
                      >
                        <span>Open Case</span>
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

      {appContext && <BackendAuthModal isOpen={showAuthModal} onClose={() => setShowAuthModal(false)} />}
    </div>
  )
}
