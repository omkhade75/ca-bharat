import React, { useState, useEffect, useContext } from 'react'
import { useNavigate } from 'react-router-dom'
import {
  ArrowRight,
  Briefcase,
  Building2,
  CheckCircle2,
  Compass,
  Crown,
  FileCheck2,
  FileText,
  FolderOpen,
  Globe,
  KeyRound,
  Landmark,
  LogOut,
  Menu,
  PlayCircle,
  Scale,
  Search,
  ShieldCheck,
  Sparkles,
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
import GuidedDemoDrawer from '../common/GuidedDemoDrawer'
import { SUPPORTED_LANGUAGES, translate } from '../../i18n/translations'

const NAV_LINKS = [
  { id: 'solutions', label: 'Solutions' },
  { id: 'how-it-works', label: 'How It Works' },
  { id: 'our-vision', label: 'Our Vision' },
]

const HOW_IT_WORKS_STEPS = [
  {
    step: '01',
    title: 'COLLECT',
    summary: 'Gather client statements, invoices, and tax certificates in one vault.',
    icon: FolderOpen,
    gradient: 'from-[#2563EB] to-[#6155F5]',
  },
  {
    step: '02',
    title: 'UNDERSTAND',
    summary: 'Organize records clearly and spotlight mismatches before filing.',
    icon: Search,
    gradient: 'from-[#6155F5] to-[#0D9488]',
  },
  {
    step: '03',
    title: 'PREPARE',
    summary: 'Review tax calculations and complete draft return schedules.',
    icon: FileCheck2,
    gradient: 'from-[#0D9488] to-[#10B981]',
  },
  {
    step: '04',
    title: 'ADVISE',
    summary: 'Deliver annual financial insights that deepen year-round trust.',
    icon: TrendingUp,
    gradient: 'from-[#10B981] to-[#5EEAD4]',
  },
]

const CLIENT_SEGMENTS = [
  {
    caseKey: '01_salary',
    label: 'Salaried individuals',
    icon: UserCheck,
    tag: 'ITR-1 Draft',
    accent: 'text-[#5EEAD4] border-[#5EEAD4]/30 bg-[#5EEAD4]/10',
  },
  {
    caseKey: '02_shopkeeper',
    label: 'Business owners',
    icon: Landmark,
    tag: 'Proprietorship',
    accent: 'text-blue-200 border-blue-400/30 bg-blue-500/10',
  },
  {
    caseKey: '03_company',
    label: 'Companies',
    icon: Building2,
    tag: 'Preview',
    accent: 'text-amber-200 border-amber-400/35 bg-amber-500/15',
  },
  {
    caseKey: '04_student',
    label: 'Freelancers',
    icon: Briefcase,
    tag: 'Professionals',
    accent: 'text-indigo-200 border-indigo-400/30 bg-indigo-500/10',
  },
]

const VISION_TIERS = [
  {
    tier: 'SILVER',
    badge: 'Current Prototype',
    subtitle: 'Annual Financial Eye-Opener.',
    surface: 'bg-gradient-to-b from-[#EDF4FF] to-[#F8FAFC] border-slate-300 text-[#081B33]',
    badgeClass: 'bg-emerald-100 text-emerald-900 border-emerald-300',
    iconClass: 'text-[#0D9488]',
    benefits: [
      'Reviewed tax preparation workpapers',
      'Annual income and tax posture snapshot',
      'Client-friendly year-end summary report',
    ],
  },
  {
    tier: 'GOLD',
    badge: 'Future Offering',
    subtitle: 'Monthly Financial Intelligence.',
    surface: 'bg-gradient-to-b from-[#FFFDF7] via-[#FAF3DF] to-[#F6E8C6] border-[#DFC070] text-[#1E1605]',
    badgeClass: 'bg-[#F5E6B8] text-[#784F09] border-[#D8B458]',
    iconClass: 'text-[#B45309]',
    benefits: [
      'Monthly revenue and expense visibility',
      'Ongoing cash flow observations',
      'Proactive year-round tax readiness',
    ],
  },
  {
    tier: 'PLATINUM',
    badge: 'Future Offering',
    subtitle: 'Connected Wealth Guidance.',
    surface: 'bg-gradient-to-br from-[#0F173A] via-[#1C2359] to-[#3B339B] border-[#818CF8]/45 text-white',
    badgeClass: 'bg-white/15 text-[#E0E7FF] border-white/25',
    iconClass: 'text-[#5EEAD4]',
    benefits: [
      'Comprehensive household & business view',
      'Goal-aligned financial planning visibility',
      'Compliant CA-led advisory partnerships',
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
  const setIsGuidedDemoOpen = appContext?.setIsGuidedDemoOpen || null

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
  const [showSignInModal, setShowSignInModal] = useState(false)
  const [showCustomersModal, setShowCustomersModal] = useState(false)
  const [showAuthModal, setShowAuthModal] = useState(false)
  const [customerSearch, setCustomerSearch] = useState('')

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

  const handleOpenDemo = (caseKey = null) => {
    setMobileMenuOpen(false)
    if (caseKey) {
      try {
        window.sessionStorage.setItem('ca_bharat_demo_case_key', caseKey)
      } catch {
        // ignore
      }
    }
    if (setIsGuidedDemoOpen) {
      setIsGuidedDemoOpen(true)
      return
    }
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

  return (
    <div className="min-h-screen bg-[#081B33] text-[#172B45] font-sans flex flex-col justify-between antialiased">
      {/* SIMPLIFIED NAVIGATION BAR */}
      <header className="border-b border-white/10 bg-[#081B33]/92 backdrop-blur-md sticky top-0 z-30">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 h-16 flex items-center justify-between gap-4">
          <button
            type="button"
            onClick={() => scrollToSection('hero')}
            className="text-left focus:outline-hidden cursor-pointer shrink-0"
            aria-label="CA Bharat AI Home"
          >
            <Logo size="md" theme="dark" showSubtitle={false} />
          </button>

          {/* Center 3 Section Links */}
          <nav aria-label="Primary sections" className="hidden md:flex items-center gap-7">
            {NAV_LINKS.map((link) => (
              <a
                key={link.id}
                href={`#${link.id}`}
                onClick={(e) => {
                  e.preventDefault()
                  scrollToSection(link.id)
                }}
                className="text-xs font-semibold text-slate-200 hover:text-[#5EEAD4] transition-colors whitespace-nowrap"
              >
                {link.label}
              </a>
            ))}
          </nav>

          {/* Right Auth & Demo Actions */}
          <div className="hidden md:flex items-center gap-2.5 shrink-0">
            {authSession?.access_token ? (
              <>
                <button
                  type="button"
                  onClick={handleExploreWorkspace}
                  className="px-3.5 py-2 text-xs font-semibold rounded-lg border border-white/20 bg-white/10 hover:bg-white/15 text-white transition-colors cursor-pointer"
                >
                  Open Workspace
                </button>
                <button
                  type="button"
                  onClick={() => appContext?.signOutBackendSession?.()}
                  className="px-3 py-2 text-xs font-semibold rounded-lg border border-white/15 text-slate-300 hover:text-white hover:bg-white/10 transition-colors inline-flex items-center gap-1 cursor-pointer"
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
                className="px-3.5 py-2 text-xs font-semibold rounded-lg border border-white/20 bg-white/5 hover:bg-white/15 text-white transition-colors cursor-pointer"
              >
                Sign In
              </button>
            )}
            <button
              type="button"
              data-testid="landing-explore-demo-btn"
              onClick={() => {
                setMobileMenuOpen(false)
                navigate('/firm-clients?tab=CLIENTS')
              }}
              className="px-4 py-2 text-xs font-bold rounded-lg bg-gradient-to-r from-[#2563EB] to-[#6155F5] hover:opacity-95 text-white transition-opacity inline-flex items-center gap-1.5 shadow-sm cursor-pointer"
            >
              <PlayCircle className="w-3.5 h-3.5 text-[#5EEAD4]" />
              <span>Explore Demo</span>
            </button>
          </div>

          {/* Mobile Hamburger Toggle */}
          <button
            type="button"
            onClick={() => setMobileMenuOpen((prev) => !prev)}
            className="md:hidden p-2 rounded-lg text-white hover:bg-white/10 border border-white/15 cursor-pointer"
            aria-label={mobileMenuOpen ? 'Close navigation menu' : 'Open navigation menu'}
            aria-expanded={mobileMenuOpen}
          >
            {mobileMenuOpen ? <X className="w-5 h-5" /> : <Menu className="w-5 h-5" />}
          </button>
        </div>

        {/* Mobile Drawer */}
        {mobileMenuOpen && (
          <div className="md:hidden border-t border-white/10 bg-[#081B33] px-4 py-4 space-y-3 shadow-lg">
            <nav aria-label="Mobile navigation" className="flex flex-col gap-1.5">
              {NAV_LINKS.map((link) => (
                <a
                  key={link.id}
                  href={`#${link.id}`}
                  onClick={(e) => {
                    e.preventDefault()
                    scrollToSection(link.id)
                  }}
                  className="px-3 py-2 rounded-lg text-sm font-semibold text-slate-200 hover:bg-white/10 hover:text-[#5EEAD4]"
                >
                  {link.label}
                </a>
              ))}
            </nav>
            <div className="pt-2 border-t border-white/10 flex flex-col sm:flex-row gap-2">
              {authSession?.access_token ? (
                <button
                  type="button"
                  onClick={handleExploreWorkspace}
                  className="flex-1 py-2.5 rounded-lg border border-white/20 bg-white/10 text-white text-xs font-bold cursor-pointer"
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
                  className="flex-1 py-2.5 rounded-lg border border-white/20 bg-white/5 text-white text-xs font-bold cursor-pointer"
                >
                  Sign In
                </button>
              )}
              <button
                type="button"
                onClick={() => {
                  setMobileMenuOpen(false)
                  navigate('/firm-clients?tab=CLIENTS')
                }}
                className="flex-1 py-2.5 rounded-lg bg-gradient-to-r from-[#2563EB] to-[#6155F5] text-white text-xs font-bold cursor-pointer"
              >
                Explore Demo
              </button>
            </div>
          </div>
        )}
      </header>

      <main className="flex-1">
        {/* SECTION ONE — OUTSTANDING DARK NAVY HERO */}
        <section
          id="hero"
          className="scroll-mt-16 bg-[#081B33] text-white relative overflow-hidden"
        >
          {/* Radial fintech atmospheric illumination */}
          <div
            aria-hidden="true"
            className="pointer-events-none absolute inset-0"
            style={{
              backgroundImage:
                'radial-gradient(circle at 18% 20%, rgba(37, 99, 235, 0.28), transparent 48%), radial-gradient(circle at 82% 28%, rgba(97, 85, 245, 0.26), transparent 46%), radial-gradient(circle at 65% 82%, rgba(16, 185, 129, 0.18), transparent 45%)',
            }}
          />

          <div className="relative max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-12 sm:py-16 lg:py-20">
            <div className="grid grid-cols-1 lg:grid-cols-12 gap-10 lg:gap-8 items-center">
              {/* Left Copy Column */}
              <div className="lg:col-span-5 space-y-6">
                <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-white/10 border border-white/15 text-[11px] font-semibold text-[#5EEAD4]">
                  <Sparkles className="w-3.5 h-3.5 text-[#5EEAD4]" />
                  <span>Built for India&apos;s Chartered Accountants</span>
                </div>

                <h1 className="text-4xl sm:text-5xl lg:text-[3.35rem] font-extrabold font-display tracking-tight leading-[1.06]">
                  Your expertise.
                  <br />
                  Our intelligence.
                  <br />
                  <span className="bg-gradient-to-r from-[#38BDF8] via-[#2563EB] to-[#5EEAD4] bg-clip-text text-transparent">
                    Unlimited possibilities.
                  </span>
                </h1>

                <p className="text-base sm:text-lg text-slate-300 leading-relaxed max-w-md">
                  Simplify tax preparation. Understand client finances. Grow your practice.
                </p>

                <div className="flex flex-wrap items-center gap-3 pt-1">
                  <button
                    type="button"
                    data-testid="hero-explore-workspace-btn"
                    onClick={handleExploreWorkspace}
                    className="px-6 py-3.5 rounded-xl bg-gradient-to-r from-[#2563EB] to-[#6155F5] hover:opacity-95 text-white text-sm font-bold inline-flex items-center gap-2 shadow-lg shadow-blue-950/50 cursor-pointer"
                  >
                    <span>Explore CA Bharat AI</span>
                    <ArrowRight className="w-4 h-4 text-[#5EEAD4]" />
                  </button>

                  <button
                    type="button"
                    data-testid="hero-experience-demo-btn"
                    onClick={() => handleOpenDemo()}
                    className="px-6 py-3.5 rounded-xl bg-white/10 hover:bg-white/15 border border-white/20 text-white text-sm font-bold inline-flex items-center gap-2 cursor-pointer"
                  >
                    <PlayCircle className="w-4 h-4 text-[#5EEAD4]" />
                    <span>Experience a Demo</span>
                  </button>
                </div>

                <p className="text-xs font-medium text-slate-400 pt-1">
                  File better. Understand more. Advise all year. &nbsp;·&nbsp; AI assists · Rules calculate · CA decides
                </p>
              </div>

              {/* Right Visual Composition Column */}
              <div className="lg:col-span-7 relative">
                <div className="relative mx-auto max-w-2xl pt-4 pb-6 sm:px-4">
                  {/* Subtle connecting lines behind cards (desktop/tablet) */}
                  <svg
                    aria-hidden="true"
                    viewBox="0 0 640 420"
                    className="hidden sm:block pointer-events-none absolute inset-0 w-full h-full opacity-45"
                  >
                    <path
                      d="M 90 60 C 170 60, 175 130, 235 140"
                      fill="none"
                      stroke="#5EEAD4"
                      strokeWidth="1.5"
                      strokeDasharray="4 4"
                    />
                    <path
                      d="M 160 355 C 245 355, 290 305, 370 295"
                      fill="none"
                      stroke="#38BDF8"
                      strokeWidth="1.5"
                      strokeDasharray="4 4"
                    />
                  </svg>

                  {/* Top-Left Floating Document Card */}
                  <div className="sm:absolute sm:top-0 sm:left-0 z-20 mb-3 sm:mb-0 rounded-xl bg-[#0F2747]/95 backdrop-blur-md border border-[#5EEAD4]/35 px-4 py-3 shadow-xl cb-float max-w-xs">
                    <div className="flex items-center gap-2.5">
                      <div className="w-8 h-8 rounded-lg bg-[#0D9488]/25 border border-[#5EEAD4]/40 flex items-center justify-center text-[#5EEAD4]">
                        <FileText className="w-4 h-4" />
                      </div>
                      <div>
                        <p className="text-[11px] font-bold uppercase tracking-wider text-[#5EEAD4]">
                          Documents Organized
                        </p>
                        <p className="text-xs font-semibold text-white">
                          Form 16 · 26AS · AIS/TIS · ₹9,60,000
                        </p>
                      </div>
                    </div>
                  </div>

                  {/* Center Main Frosted Composition Card (Cropped Actual ITR-1 + Regime Chart) */}
                  <div className="relative z-10 rounded-2xl bg-white/98 text-[#081B33] border border-white/25 shadow-2xl overflow-hidden sm:mt-8">
                    <div className="px-4 py-2.5 bg-[#0F2747] text-white flex items-center justify-between gap-2 text-xs">
                      <div className="flex items-center gap-2 min-w-0">
                        <span className="px-2 py-0.5 rounded bg-[#2563EB] text-white font-bold text-[10px] shrink-0">
                          ITR-1
                        </span>
                        <span className="font-semibold truncate">
                          Rahul Sharma · AY 2026-27
                        </span>
                      </div>
                      <span className="px-2 py-0.5 rounded bg-amber-500/20 text-amber-200 border border-amber-400/35 text-[10px] font-semibold whitespace-nowrap shrink-0">
                        Synthetic Draft Preview
                      </span>
                    </div>

                    <div className="p-3 sm:p-4 space-y-3 bg-[#EDF4FF]/65">
                      <img
                        src="/previews/v2-studio-kpi-crop.png"
                        alt="Actual preparation studio readiness cards for synthetic ITR-1 case Rahul Sharma AY 2026-27"
                        width={746}
                        height={106}
                        className="w-full h-auto rounded-lg border border-[#E2E8F0] bg-white shadow-2xs"
                      />
                      <img
                        src="/previews/v2-recon-chart-crop.png"
                        alt="Side-by-side Old vs New Tax Regime comparison chart for synthetic ITR-1 case"
                        width={746}
                        height={259}
                        className="w-full h-auto rounded-lg border border-[#E2E8F0] bg-white shadow-2xs"
                      />
                    </div>
                  </div>

                  {/* Bottom Floating Financial Review Indicator */}
                  <div className="sm:absolute sm:-bottom-2 sm:left-4 z-20 mt-3 sm:mt-0 rounded-xl bg-[#0F2747]/95 backdrop-blur-md border border-[#10B981]/45 px-4 py-2.5 shadow-xl cb-float-delayed inline-flex items-center gap-2.5">
                    <div className="w-7 h-7 rounded-lg bg-[#10B981]/20 border border-[#10B981]/45 flex items-center justify-center text-[#10B981]">
                      <CheckCircle2 className="w-4 h-4" />
                    </div>
                    <div>
                      <p className="text-[10.5px] font-bold uppercase tracking-wider text-emerald-300">
                        Financial Review Match
                      </p>
                      <p className="text-xs font-semibold text-white">
                        TDS Variance Reconciled · ₹48,000 Credit
                      </p>
                    </div>
                  </div>

                  {/* Bottom-Right Floating Annual Insights Mini Card */}
                  <div className="hidden sm:block sm:absolute sm:-bottom-3 sm:right-0 z-20 w-44 rounded-xl bg-white border border-indigo-200 p-2 shadow-2xl cb-float">
                    <img
                      src="/previews/v2-insights-donut-crop.png"
                      alt="Annual income composition chart preview for Rahul Sharma"
                      loading="lazy"
                      decoding="async"
                      width={378}
                      height={335}
                      className="w-full h-auto rounded-lg"
                    />
                  </div>
                </div>
              </div>
            </div>
          </div>
        </section>

        {/* SECTION TWO — WHAT WE DO (Colorful Asymmetric Bento Grid) */}
        <section id="what-we-do" className="scroll-mt-16 py-14 sm:py-18 bg-[#EDF4FF]">
          <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 space-y-8">
            <div className="flex flex-col md:flex-row md:items-end justify-between gap-4">
              <div className="space-y-2 max-w-2xl">
                <span className="text-xs font-bold uppercase tracking-wider text-[#2563EB]">
                  What We Do
                </span>
                <h2 className="text-3xl sm:text-4xl font-extrabold text-[#081B33] font-display tracking-tight">
                  Less paperwork. More possibilities.
                </h2>
              </div>
              <p className="text-sm text-slate-600 max-w-md">
                Eliminate scattered client documents, manual re-entry, and tedious mismatch checks.
              </p>
            </div>

            {/* 4 Colorful Asymmetric Bento Feature Blocks */}
            <div className="grid grid-cols-1 md:grid-cols-12 gap-5">
              {/* 1. Document Intelligence (Midnight Navy -> Electric Blue) */}
              <div className="md:col-span-7 rounded-2xl bg-gradient-to-br from-[#081B33] via-[#102E5C] to-[#2563EB] text-white p-6 sm:p-7 flex flex-col justify-between gap-5 shadow-md">
                <div className="flex items-start justify-between gap-4">
                  <div className="space-y-2 max-w-lg">
                    <div className="w-10 h-10 rounded-xl bg-white/15 border border-white/20 flex items-center justify-center text-[#5EEAD4]">
                      <FolderOpen className="w-5 h-5" />
                    </div>
                    <h3 className="text-xl font-bold font-display">Document Intelligence</h3>
                    <p className="text-sm text-blue-100">
                      Turn scattered salary slips, bank statements, and business records into structured client figures automatically.
                    </p>
                  </div>
                </div>
                <div className="rounded-xl bg-white/95 p-2 border border-white/25 shadow-sm">
                  <img
                    src="/previews/v2-docs-kpi-crop.png"
                    alt="Document collection and extraction metrics card"
                    loading="lazy"
                    decoding="async"
                    width={746}
                    height={96}
                    className="w-full h-auto rounded-lg"
                  />
                </div>
              </div>

              {/* 2. Financial Review (Royal Indigo) */}
              <div className="md:col-span-5 rounded-2xl bg-gradient-to-br from-[#4338CA] to-[#6155F5] text-white p-6 sm:p-7 flex flex-col justify-between gap-5 shadow-md">
                <div className="space-y-2">
                  <div className="w-10 h-10 rounded-xl bg-white/15 border border-white/20 flex items-center justify-center text-[#5EEAD4]">
                    <Scale className="w-5 h-5" />
                  </div>
                  <h3 className="text-xl font-bold font-display">Financial Review</h3>
                  <p className="text-sm text-indigo-100">
                    Spot missing documents, duplicates, and tax credit mismatches before returns are prepared.
                  </p>
                </div>

                {/* Clean visual discrepancy comparison widget */}
                <div className="rounded-xl bg-[#081B33]/55 border border-white/15 p-4 space-y-2.5 text-xs">
                  <div className="flex items-center justify-between text-indigo-100">
                    <span>Salary Credit Check</span>
                    <span className="px-2 py-0.5 rounded-full bg-[#10B981]/25 text-[#5EEAD4] font-bold text-[10px]">
                      Resolved
                    </span>
                  </div>
                  <div className="grid grid-cols-3 gap-2 pt-1 font-mono text-[11px]">
                    <div className="rounded-lg bg-white/10 p-2">
                      <span className="text-indigo-200 block text-[10px]">Form 16</span>
                      <strong className="text-white">₹48,000</strong>
                    </div>
                    <div className="rounded-lg bg-white/10 p-2">
                      <span className="text-indigo-200 block text-[10px]">Initial 26AS</span>
                      <strong className="text-amber-200">₹46,000</strong>
                    </div>
                    <div className="rounded-lg bg-[#10B981]/25 border border-[#5EEAD4]/35 p-2">
                      <span className="text-[#5EEAD4] block text-[10px]">Verified</span>
                      <strong className="text-white">₹48,000</strong>
                    </div>
                  </div>
                </div>
              </div>

              {/* 3. Tax Preparation (Crisp Ice/White with Electric Blue border depth) */}
              <div className="md:col-span-5 rounded-2xl bg-white border border-blue-200/80 p-6 sm:p-7 flex flex-col justify-between gap-4 shadow-sm">
                <div className="space-y-2">
                  <div className="w-10 h-10 rounded-xl bg-[#EDF4FF] border border-blue-200 flex items-center justify-center text-[#2563EB]">
                    <FileCheck2 className="w-5 h-5" />
                  </div>
                  <h3 className="text-xl font-bold text-[#081B33] font-display">Tax Preparation</h3>
                  <p className="text-sm text-slate-600">
                    Compare tax regimes clearly and prepare accurate, CA-reviewed return schedules faster.
                  </p>
                </div>
                <div className="rounded-xl bg-[#EDF4FF]/80 p-2 border border-blue-100">
                  <img
                    src="/previews/v2-studio-kpi-crop.png"
                    alt="ITR-1 preparation completeness and net refund summary"
                    loading="lazy"
                    decoding="async"
                    width={746}
                    height={106}
                    className="w-full h-auto rounded-lg"
                  />
                </div>
              </div>

              {/* 4. Financial Insights (Emerald -> Mint Teal) */}
              <div className="md:col-span-7 rounded-2xl bg-gradient-to-br from-[#065F46] via-[#0D9488] to-[#10B981] text-white p-6 sm:p-7 flex flex-col justify-between gap-5 shadow-md">
                <div className="space-y-2 max-w-lg">
                  <div className="w-10 h-10 rounded-xl bg-white/15 border border-white/25 flex items-center justify-center text-[#5EEAD4]">
                    <TrendingUp className="w-5 h-5" />
                  </div>
                  <h3 className="text-xl font-bold font-display">Financial Insights</h3>
                  <p className="text-sm text-emerald-50">
                    Help clients understand income, tax posture, and financial health beyond annual compliance.
                  </p>
                </div>
                <div className="rounded-xl bg-white/95 p-2 border border-white/25 shadow-sm">
                  <img
                    src="/previews/v2-insights-kpi-crop.png"
                    alt="Annual financial insights KPI snapshot showing synthetic gross income and tax credits"
                    loading="lazy"
                    decoding="async"
                    width={746}
                    height={144}
                    className="w-full h-auto rounded-lg"
                  />
                </div>
              </div>
            </div>
          </div>
        </section>

        {/* SECTION THREE — TWO POWERFUL SOLUTIONS */}
        <section id="solutions" className="scroll-mt-16 py-14 sm:py-18 bg-white">
          <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 space-y-8">
            <div className="space-y-2 max-w-2xl">
              <span className="text-xs font-bold uppercase tracking-wider text-[#6155F5]">
                Core Solutions
              </span>
              <h2 className="text-3xl sm:text-4xl font-extrabold text-[#081B33] font-display tracking-tight">
                One platform. Two powerful solutions.
              </h2>
            </div>

            <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
              {/* Solution 1 — Intelligent Tax Preparation */}
              <div className="rounded-3xl bg-gradient-to-br from-[#081B33] via-[#173978] to-[#2563EB] text-white p-7 sm:p-8 flex flex-col justify-between gap-6 shadow-lg">
                <div className="space-y-4">
                  <span className="inline-flex px-3 py-1 rounded-full bg-white/15 border border-white/20 text-[11px] font-bold tracking-wider uppercase text-[#5EEAD4]">
                    Intelligent Tax Preparation
                  </span>
                  <h3 className="text-2xl sm:text-3xl font-extrabold font-display leading-snug">
                    From client documents to reviewed income tax returns.
                  </h3>

                  {/* Visual Document -> Review -> Prepared ITR Journey */}
                  <div className="flex flex-wrap items-center gap-2 pt-1 text-xs font-semibold">
                    <span className="px-3 py-1.5 rounded-lg bg-white/15 border border-white/20">
                      1. Client Docs
                    </span>
                    <ArrowRight className="w-4 h-4 text-[#5EEAD4]" />
                    <span className="px-3 py-1.5 rounded-lg bg-white/15 border border-white/20">
                      2. Financial Review
                    </span>
                    <ArrowRight className="w-4 h-4 text-[#5EEAD4]" />
                    <span className="px-3 py-1.5 rounded-lg bg-[#5EEAD4] text-[#081B33] font-bold">
                      3. Prepared ITR
                    </span>
                  </div>
                </div>

                <div className="rounded-2xl bg-white p-2.5 shadow-md">
                  <img
                    src="/previews/v2-recon-chart-crop.png"
                    alt="New vs Old tax regime computation preview for Rahul Sharma ITR-1"
                    loading="lazy"
                    decoding="async"
                    width={746}
                    height={259}
                    className="w-full h-auto rounded-lg"
                  />
                </div>

                <div>
                  <button
                    type="button"
                    onClick={() => navigate('/tax-reconciliation')}
                    className="px-5 py-2.5 rounded-xl bg-white text-[#081B33] hover:bg-[#EDF4FF] text-xs font-bold inline-flex items-center gap-2 cursor-pointer shadow-xs"
                  >
                    <span>Open Tax Preparation</span>
                    <ArrowRight className="w-4 h-4 text-[#2563EB]" />
                  </button>
                </div>
              </div>

              {/* Solution 2 — Financial Intelligence */}
              <div className="rounded-3xl bg-gradient-to-br from-[#064E3B] via-[#0D9488] to-[#10B981] text-white p-7 sm:p-8 flex flex-col justify-between gap-6 shadow-lg">
                <div className="space-y-4">
                  <span className="inline-flex px-3 py-1 rounded-full bg-white/15 border border-white/20 text-[11px] font-bold tracking-wider uppercase text-[#5EEAD4]">
                    Financial Intelligence
                  </span>
                  <h3 className="text-2xl sm:text-3xl font-extrabold font-display leading-snug">
                    Turn tax season into year-round client value.
                  </h3>
                  <p className="text-sm text-emerald-50">
                    Deliver annual financial snapshots, income composition charts, and clear takeaways clients act on.
                  </p>
                </div>

                <div className="grid grid-cols-1 sm:grid-cols-12 gap-3 items-center rounded-2xl bg-white p-3 shadow-md">
                  <div className="sm:col-span-7">
                    <img
                      src="/previews/v2-insights-kpi-crop.png"
                      alt="Annual financial overview summary tiles for synthetic case"
                      loading="lazy"
                      decoding="async"
                      width={746}
                      height={144}
                      className="w-full h-auto rounded-lg"
                    />
                  </div>
                  <div className="sm:col-span-5">
                    <img
                      src="/previews/v2-insights-donut-crop.png"
                      alt="Income composition chart in Financial Insights"
                      loading="lazy"
                      decoding="async"
                      width={378}
                      height={335}
                      className="w-full max-h-40 object-contain rounded-lg"
                    />
                  </div>
                </div>

                <div>
                  <button
                    type="button"
                    onClick={() => navigate('/insights-delivery')}
                    className="px-5 py-2.5 rounded-xl bg-[#081B33] text-white hover:bg-[#102E5C] text-xs font-bold inline-flex items-center gap-2 cursor-pointer shadow-xs"
                  >
                    <span>Explore Financial Insights</span>
                    <ArrowRight className="w-4 h-4 text-[#5EEAD4]" />
                  </button>
                </div>
              </div>
            </div>
          </div>
        </section>

        {/* SECTION FOUR — HOW IT WORKS + COMPACT CUSTOMER SEGMENT STRIP */}
        <section id="how-it-works" className="scroll-mt-16 py-14 sm:py-18 bg-[#081B33] text-white">
          <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 space-y-10">
            <div className="text-center max-w-2xl mx-auto space-y-2">
              <span className="text-xs font-bold uppercase tracking-wider text-[#5EEAD4]">
                Workflow
              </span>
              <h2 className="text-3xl sm:text-4xl font-extrabold font-display tracking-tight">
                Simple from start to finish.
              </h2>
            </div>

            {/* 4 Connected Visual Steps */}
            <div className="relative">
              <div
                aria-hidden="true"
                className="hidden md:block absolute top-8 left-[14%] right-[14%] h-0.5 bg-gradient-to-r from-[#2563EB] via-[#6155F5] to-[#5EEAD4] opacity-55"
              />
              <div
                aria-hidden="true"
                className="md:hidden absolute top-6 bottom-6 left-7 w-0.5 bg-gradient-to-b from-[#2563EB] via-[#6155F5] to-[#5EEAD4] opacity-55"
              />

              <div className="grid grid-cols-1 md:grid-cols-4 gap-6 relative">
                {HOW_IT_WORKS_STEPS.map((item) => {
                  const Icon = item.icon
                  return (
                    <div
                      key={item.title}
                      className="flex md:flex-col items-start md:items-center md:text-center gap-4"
                    >
                      <div
                        className={`w-14 h-14 rounded-2xl bg-gradient-to-br ${item.gradient} p-0.5 shadow-lg relative z-10 shrink-0`}
                      >
                        <div className="w-full h-full rounded-[14px] bg-[#081B33]/40 flex items-center justify-center text-white">
                          <Icon className="w-6 h-6" />
                        </div>
                      </div>

                      <div className="space-y-1.5">
                        <span className="text-[11px] font-bold tracking-widest text-[#5EEAD4]">
                          {item.title}
                        </span>
                        <p className="text-xs sm:text-sm text-slate-300 leading-relaxed max-w-xs">
                          {item.summary}
                        </p>
                      </div>
                    </div>
                  )
                })}
              </div>
            </div>

            {/* Compact Customer Segment Strip */}
            <div className="pt-4 border-t border-white/10">
              <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
                {CLIENT_SEGMENTS.map((seg) => {
                  const Icon = seg.icon
                  return (
                    <button
                      key={seg.caseKey}
                      type="button"
                      data-testid={`segment-${seg.caseKey}`}
                      onClick={() => handleOpenDemo(seg.caseKey)}
                      className="rounded-xl bg-white/6 hover:bg-white/12 border border-white/12 px-4 py-3.5 flex items-center justify-between gap-3 text-left transition-colors cursor-pointer group"
                    >
                      <div className="flex items-center gap-3 min-w-0">
                        <div
                          className={`w-9 h-9 rounded-lg border flex items-center justify-center shrink-0 ${seg.accent}`}
                        >
                          <Icon className="w-4 h-4" />
                        </div>
                        <div className="min-w-0">
                          <span className="text-xs font-bold text-white block truncate">
                            {seg.label}
                          </span>
                          <span className="text-[10.5px] font-semibold text-slate-300">
                            {seg.tag}
                          </span>
                        </div>
                      </div>
                      <ArrowRight className="w-4 h-4 text-slate-400 group-hover:text-[#5EEAD4] group-hover:translate-x-0.5 transition-all shrink-0" />
                    </button>
                  )
                })}
              </div>
            </div>
          </div>
        </section>

        {/* SECTION FIVE — BEYOND TAX SEASON */}
        <section
          id="our-vision"
          className="scroll-mt-16 py-14 sm:py-18 bg-gradient-to-b from-[#EDF4FF] to-white"
        >
          <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 space-y-8">
            <div className="text-center max-w-2xl mx-auto space-y-2">
              <span className="text-xs font-bold uppercase tracking-wider text-[#0D9488]">
                Our Vision
              </span>
              <h2 className="text-3xl sm:text-4xl font-extrabold text-[#081B33] font-display tracking-tight">
                Be more than a tax preparer.
              </h2>
              <p className="text-sm sm:text-base text-slate-600">
                Build stronger financial relationships with your clients throughout the year.
              </p>
            </div>

            <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
              {VISION_TIERS.map((tier) => (
                <div
                  key={tier.tier}
                  className={`rounded-3xl border p-7 flex flex-col justify-between gap-6 shadow-sm ${tier.surface}`}
                >
                  <div className="space-y-4">
                    <div className="flex items-center justify-between gap-2">
                      <span className="text-xs font-extrabold tracking-widest inline-flex items-center gap-1.5">
                        <Crown className={`w-3.5 h-3.5 ${tier.iconClass}`} />
                        <span>{tier.tier}</span>
                      </span>
                      <span
                        className={`text-[10.5px] font-bold px-2.5 py-0.5 rounded-full border ${tier.badgeClass}`}
                      >
                        {tier.badge}
                      </span>
                    </div>

                    <h3 className="text-xl font-extrabold font-display">{tier.subtitle}</h3>

                    <ul className="space-y-2.5 pt-2 border-t border-current/10">
                      {tier.benefits.map((b) => (
                        <li key={b} className="flex items-start gap-2.5 text-sm">
                          <CheckCircle2 className={`w-4 h-4 shrink-0 mt-0.5 ${tier.iconClass}`} />
                          <span>{b}</span>
                        </li>
                      ))}
                    </ul>
                  </div>
                </div>
              ))}
            </div>
          </div>
        </section>

        {/* SECTION SIX — FINAL CTA AND TRUST */}
        <section className="py-16 sm:py-20 bg-gradient-to-r from-[#081B33] via-[#132F6B] to-[#6155F5] text-white">
          <div className="max-w-4xl mx-auto px-4 sm:px-6 lg:px-8 text-center space-y-6">
            <h2 className="text-3xl sm:text-5xl font-extrabold font-display tracking-tight leading-[1.1]">
              File better.
              <br />
              Understand more.
              <br />
              <span className="text-[#5EEAD4]">Advise all year.</span>
            </h2>

            <p className="text-base sm:text-lg text-blue-100">
              Your expertise. Our assistance. Greater client value.
            </p>

            <div className="flex flex-wrap items-center justify-center gap-3 pt-1">
              <button
                type="button"
                data-testid="final-cta-experience-btn"
                onClick={handleExploreWorkspace}
                className="px-7 py-3.5 rounded-xl bg-white text-[#081B33] hover:bg-[#EDF4FF] text-sm font-bold inline-flex items-center gap-2 shadow-lg cursor-pointer"
              >
                <span>Experience CA Bharat AI</span>
                <ArrowRight className="w-4 h-4 text-[#2563EB]" />
              </button>
            </div>

            <div className="pt-4 border-t border-white/15 flex flex-wrap items-center justify-center gap-x-4 gap-y-2 text-xs font-medium text-blue-100">
              <span className="inline-flex items-center gap-1.5">
                <ShieldCheck className="w-3.5 h-3.5 text-[#5EEAD4]" />
                CA-led review
              </span>
              <span className="opacity-45">|</span>
              <span>Traceable information</span>
              <span className="opacity-45">|</span>
              <span>Client consent</span>
              <span className="opacity-45">|</span>
              <span className="inline-flex items-center gap-1.5">
                <Compass className="w-3.5 h-3.5 text-[#5EEAD4]" />
                Professional control
              </span>
            </div>
          </div>
        </section>
      </main>

      {/* COMPACT FOOTER WITH DISCLOSURES & ACCESSIBILITY UTILITIES */}
      <footer className="bg-[#061325] text-slate-300 border-t border-white/10 py-8 text-xs">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 space-y-6">
          <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-6">
            <div className="space-y-2 max-w-md">
              <Logo size="sm" theme="dark" showSubtitle={false} />
              <p className="text-[11.5px] text-slate-400 leading-relaxed">
                Prototype preparation platform built to assist Chartered Accountants in India. Not affiliated with the Income Tax Department, Government of India.
              </p>
            </div>

            <div className="flex flex-wrap items-center gap-x-6 gap-y-2 font-semibold text-slate-200">
              {NAV_LINKS.map((link) => (
                <a
                  key={link.id}
                  href={`#${link.id}`}
                  onClick={(e) => {
                    e.preventDefault()
                    scrollToSection(link.id)
                  }}
                  className="hover:text-[#5EEAD4]"
                >
                  {link.label}
                </a>
              ))}
              <button
                type="button"
                onClick={() => navigate('/portal')}
                className="hover:text-[#5EEAD4] cursor-pointer"
              >
                Client Portal
              </button>
              <button
                type="button"
                onClick={() => navigate('/help')}
                className="hover:text-[#5EEAD4] cursor-pointer"
              >
                Privacy &amp; Compliance
              </button>
            </div>
          </div>

          <div className="pt-5 border-t border-white/10 flex flex-col sm:flex-row sm:items-center justify-between gap-3 text-[11px] text-slate-400">
            <div className="flex flex-wrap items-center gap-3">
              <div className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-lg bg-white/5 border border-white/10 text-slate-200">
                <Globe className="w-3.5 h-3.5 text-[#5EEAD4]" />
                <select
                  aria-label={t('language_label')}
                  data-testid="landing-language-switcher"
                  value={language}
                  onChange={(e) => setLanguage(e.target.value)}
                  className="bg-transparent text-xs font-semibold text-slate-200 focus:outline-hidden cursor-pointer [&>option]:text-[#081B33]"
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
                data-testid="btn-add-new-customer"
                onClick={() => navigate('/firm-clients?action=add')}
                className="inline-flex items-center gap-1 hover:text-white cursor-pointer"
              >
                <UserPlus className="w-3 h-3 text-[#5EEAD4]" />
                <span>{t('add_new_customer')}</span>
              </button>
              <button
                type="button"
                data-testid="btn-existing-customers"
                onClick={() => setShowCustomersModal(true)}
                className="inline-flex items-center gap-1 hover:text-white cursor-pointer"
              >
                <Users className="w-3 h-3 text-[#5EEAD4]" />
                <span>{t('existing_customers')}</span>
              </button>
            </div>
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
          <div className="flex border border-[#E2E8F0] rounded-xl p-1 bg-[#EDF4FF] gap-1 text-xs">
            <button
              type="button"
              onClick={() => {
                setPanelTab('SIGN_IN')
                setPanelError(null)
              }}
              className={`flex-1 py-1.5 rounded-lg font-semibold transition-colors cursor-pointer ${
                panelTab === 'SIGN_IN'
                  ? 'bg-white text-[#081B33] shadow-2xs border border-[#E2E8F0]'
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
                  ? 'bg-white text-[#081B33] shadow-2xs border border-[#E2E8F0]'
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
                  ? 'bg-white text-[#081B33] shadow-2xs border border-[#E2E8F0]'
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
                className="w-full py-2.5 rounded-lg bg-[#081B33] hover:bg-[#17375B] text-white font-bold inline-flex items-center justify-center gap-1.5 cursor-pointer disabled:opacity-60"
              >
                <Building2 className="w-3.5 h-3.5" />
                <span>{panelBusy ? 'Creating Firm Workspace...' : 'Create CA Firm & Partner Account'}</span>
              </button>
            </form>
          )}

          {panelTab === 'PORTAL' && (
            <div className="space-y-3 text-xs">
              <div className="p-3.5 rounded-xl bg-[#EDF4FF] border border-blue-200 space-y-1.5">
                <div className="flex items-center gap-2 font-bold text-[#081B33]">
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
                <p className="font-bold text-[#081B33] text-sm">No Customers Loaded Yet</p>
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
                      className="px-3.5 py-2 rounded-lg bg-[#081B33] hover:bg-[#17375B] text-white font-semibold text-xs inline-flex items-center gap-1.5 cursor-pointer"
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
                    className={`p-3.5 hover:bg-[#EDF4FF]/50 flex items-center justify-between gap-3 transition-colors ${
                      isCurrentActive ? 'bg-blue-50/50' : ''
                    }`}
                  >
                    <div className="space-y-0.5 min-w-0">
                      <div className="flex items-center gap-2">
                        <span className="font-bold text-[#081B33] truncate">{client.name}</span>
                        <span className="font-mono text-[11px] font-semibold text-[#172B45] bg-[#EDF4FF] px-1.5 py-0.2 rounded border border-[#E2E8F0]">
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
              className="text-xs font-semibold text-[#081B33] hover:underline cursor-pointer"
            >
              Open Full Customer Directory
            </button>
          </div>
        </div>
      </Modal>

      {appContext && (
        <>
          <BackendAuthModal isOpen={showAuthModal} onClose={() => setShowAuthModal(false)} />
          <GuidedDemoDrawer />
        </>
      )}
    </div>
  )
}
