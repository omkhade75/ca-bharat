import React, { useState, useEffect, useContext, useRef } from 'react'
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
import ThemeSwitcher from '../common/ThemeSwitcher'
import { useTheme } from '../../context/ThemeContext'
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
    summary: 'Gather client statements in one vault.',
    icon: FolderOpen,
    gradient: 'from-[#2563EB] to-[#6155F5]',
  },
  {
    step: '02',
    title: 'UNDERSTAND',
    summary: 'Spot missing docs & TDS mismatches.',
    icon: Search,
    gradient: 'from-[#6155F5] to-[#0D9488]',
  },
  {
    step: '03',
    title: 'PREPARE',
    summary: 'Verify tax & finish draft schedules.',
    icon: FileCheck2,
    gradient: 'from-[#0D9488] to-[#10B981]',
  },
  {
    step: '04',
    title: 'ADVISE',
    summary: 'Share clear year-round insights.',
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
    surface:
      'bg-gradient-to-b from-[#EDF4FF] to-[#FFFFFF] border-[#CBD5E1] text-[#081B33] dark:from-[#1E1C18] dark:to-[#151412] dark:border-[#3D3A33] dark:text-white dark:shadow-[inset_0_1px_0_rgba(255,250,240,0.14)]',
    badgeClass:
      'bg-emerald-100 text-emerald-900 border-emerald-300 dark:bg-white dark:text-[#09090B] dark:border-white',
    iconClass: 'text-[#0D9488] dark:text-[#5EEAD4]',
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
    surface:
      'bg-gradient-to-b from-[#FFFDF7] via-[#FAF3DF] to-[#F6E8C6] border-[#DFC070] text-[#1E1605] dark:from-[#231E14] dark:via-[#1C1810] dark:to-[#14120D] dark:border-[#C59B42]/50 dark:text-[#FEF3C7] dark:shadow-[inset_0_1px_0_rgba(255,235,190,0.16)]',
    badgeClass:
      'bg-[#F5E6B8] text-[#784F09] border-[#D8B458] dark:bg-amber-500/20 dark:text-[#FDE68A] dark:border-amber-400/45',
    iconClass: 'text-[#B45309] dark:text-[#FCD34D]',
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
    surface:
      'bg-gradient-to-br from-[#0F173A] via-[#1C2359] to-[#3B339B] border-[#818CF8]/45 text-white dark:from-[#1A1916] dark:via-[#24211C] dark:to-[#12110F] dark:border-white/25 dark:shadow-[inset_0_1px_0_rgba(255,250,240,0.20)]',
    badgeClass: 'bg-white/15 text-[#E0E7FF] border-white/25 dark:bg-white/15 dark:text-white dark:border-white/30',
    iconClass: 'text-[#5EEAD4] dark:text-white',
    benefits: [
      'Comprehensive household & business view',
      'Goal-aligned financial planning visibility',
      'Compliant CA-led advisory partnerships',
    ],
  },
]

function Card3D({ as: Tag = 'div', className = '', children, maxTilt = 4.5, ...rest }) {
  const ref = useRef(null)
  const frameRef = useRef(0)

  const handleMouseMove = (e) => {
    if (
      typeof window !== 'undefined' &&
      window.matchMedia?.('(prefers-reduced-motion: reduce)').matches
    ) {
      return
    }
    const el = ref.current
    if (!el) return
    const rect = el.getBoundingClientRect()
    if (!rect.width || !rect.height) return
    const px = (e.clientX - rect.left) / rect.width
    const py = (e.clientY - rect.top) / rect.height
    const rx = (0.5 - py) * (maxTilt * 2)
    const ry = (px - 0.5) * (maxTilt * 2)
    const mx = `${Math.round(px * 100)}%`
    const my = `${Math.round(py * 100)}%`

    if (frameRef.current) cancelAnimationFrame(frameRef.current)
    frameRef.current = requestAnimationFrame(() => {
      el.style.setProperty('--rx', `${rx.toFixed(2)}deg`)
      el.style.setProperty('--ry', `${ry.toFixed(2)}deg`)
      el.style.setProperty('--mx', mx)
      el.style.setProperty('--my', my)
      el.style.setProperty('--glare', '1')
    })
  }

  const handleMouseLeave = () => {
    if (frameRef.current) cancelAnimationFrame(frameRef.current)
    const el = ref.current
    if (!el) return
    el.style.setProperty('--rx', '0deg')
    el.style.setProperty('--ry', '0deg')
    el.style.setProperty('--glare', '0')
  }

  return (
    <Tag
      ref={ref}
      onMouseMove={handleMouseMove}
      onMouseLeave={handleMouseLeave}
      className={`cb-card-3d ${className}`}
      {...rest}
    >
      {children}
    </Tag>
  )
}

export default function WorkflowMainPage() {
  const navigate = useNavigate()
  const { isDark } = useTheme()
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
  const [pendingTargetRoute, setPendingTargetRoute] = useState('/dashboard')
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

  const handleExploreWorkspace = (targetRoute = '/dashboard') => {
    setMobileMenuOpen(false)
    const destination =
      typeof targetRoute === 'string' && targetRoute.startsWith('/') ? targetRoute : '/dashboard'
    if (authSession?.access_token) {
      navigate(destination)
      return
    }
    setPendingTargetRoute(destination)
    setPanelError(null)
    setPanelTab('SIGN_IN')
    setShowSignInModal(true)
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
      navigate(session?.role === 'CLIENT' ? '/portal' : pendingTargetRoute || '/dashboard')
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
      navigate(
        pendingTargetRoute && pendingTargetRoute !== '/dashboard' ? pendingTargetRoute : '/firm-clients'
      )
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
    <div className="min-h-screen bg-[#F5F8FF] dark:bg-[#09090B] text-[#10243E] dark:text-white font-sans flex flex-col justify-between antialiased">
      {/* FLOATING FROSTED GLASS NAVIGATION BAR */}
      <header className="sticky top-0 z-30 border-b border-white/60 dark:border-white/10 bg-white/70 dark:bg-[#09090B]/70 backdrop-blur-xl backdrop-saturate-150 shadow-[0_6px_30px_rgba(15,23,42,0.06)] dark:shadow-[0_6px_30px_rgba(0,0,0,0.5)]">
        <div className="max-w-[1620px] mx-auto px-4 sm:px-8 lg:px-10 xl:px-14 h-[68px] flex items-center justify-between gap-4">
          <button
            type="button"
            onClick={() => scrollToSection('hero')}
            className="text-left focus:outline-hidden cursor-pointer shrink-0"
            aria-label="CA Bharat AI Home"
          >
            <Logo size="md" theme="auto" compactSubtitle />
          </button>

          {/* Center Frosted Glass Navigation Pill */}
          <nav
            aria-label="Primary sections"
            className="hidden lg:flex items-center gap-1 p-1 rounded-full bg-slate-100/80 dark:bg-white/[0.06] border border-slate-200/80 dark:border-white/10 shadow-2xs"
          >
            {NAV_LINKS.map((link) => (
              <a
                key={link.id}
                href={`#${link.id}`}
                onClick={(e) => {
                  e.preventDefault()
                  scrollToSection(link.id)
                }}
                className="px-4 py-1.5 rounded-full text-xs font-semibold text-[#334155] dark:text-[#EAE6DC] hover:text-[#10243E] dark:hover:text-white hover:bg-white dark:hover:bg-white/12 hover:shadow-2xs transition-all whitespace-nowrap"
              >
                {link.label}
              </a>
            ))}
          </nav>

          {/* Right Theme, Auth & Demo Actions */}
          <div className="hidden lg:flex items-center gap-2.5 shrink-0">
            <ThemeSwitcher variant="segmented" size="xs" testId="landing-theme-switcher" />
            {authSession?.access_token ? (
              <>
                <button
                  type="button"
                  onClick={() => handleExploreWorkspace('/dashboard')}
                  className="px-4 py-2 text-xs font-semibold rounded-full border border-slate-200 dark:border-white/20 bg-white/90 dark:bg-white/10 hover:bg-slate-50 dark:hover:bg-white/15 text-[#10243E] dark:text-white transition-colors cursor-pointer"
                >
                  Open Workspace
                </button>
                <button
                  type="button"
                  onClick={() => appContext?.signOutBackendSession?.()}
                  className="px-3.5 py-2 text-xs font-semibold rounded-full border border-slate-200 dark:border-white/15 text-[#64748B] dark:text-slate-300 hover:text-[#10243E] dark:hover:text-white hover:bg-white dark:hover:bg-white/10 transition-colors inline-flex items-center gap-1 cursor-pointer"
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
                className="px-4 py-2 text-xs font-semibold rounded-full border border-slate-200/90 dark:border-white/20 bg-white/90 dark:bg-white/5 hover:bg-white dark:hover:bg-white/15 text-[#10243E] dark:text-white transition-colors cursor-pointer shadow-2xs"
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
              className="px-4 py-2 text-xs font-bold rounded-full bg-gradient-to-r from-[#2563EB] to-[#6155F5] hover:opacity-95 text-white transition-all inline-flex items-center gap-1.5 shadow-md shadow-blue-600/20 hover:-translate-y-0.5 cursor-pointer"
            >
              <PlayCircle className="w-3.5 h-3.5 text-[#5EEAD4]" />
              <span>Explore Demo</span>
            </button>
          </div>

          {/* Mobile/Tablet Controls & Hamburger Toggle */}
          <div className="flex lg:hidden items-center gap-2 shrink-0">
            <ThemeSwitcher variant="dropdown" size="xs" testId="landing-theme-switcher-mobile" />
            <button
              type="button"
              onClick={() => setMobileMenuOpen((prev) => !prev)}
              className="p-2 rounded-lg text-[#10243E] dark:text-white hover:bg-[#EDF4FF] dark:hover:bg-white/10 border border-[#E2E8F0] dark:border-white/15 cursor-pointer"
              aria-label={mobileMenuOpen ? 'Close navigation menu' : 'Open navigation menu'}
              aria-expanded={mobileMenuOpen}
            >
              {mobileMenuOpen ? <X className="w-5 h-5" /> : <Menu className="w-5 h-5" />}
            </button>
          </div>
        </div>

        {/* Mobile/Tablet Drawer */}
        {mobileMenuOpen && (
          <div className="lg:hidden border-t border-[#E2E8F0] dark:border-[#2B2823] bg-white dark:bg-[#11100E] px-4 py-4 space-y-3 shadow-lg">
            <nav aria-label="Mobile navigation" className="flex flex-col gap-1.5">
              {NAV_LINKS.map((link) => (
                <a
                  key={link.id}
                  href={`#${link.id}`}
                  onClick={(e) => {
                    e.preventDefault()
                    scrollToSection(link.id)
                  }}
                  className="px-3 py-2 rounded-lg text-sm font-semibold text-[#10243E] dark:text-slate-200 hover:bg-[#EDF4FF] dark:hover:bg-white/10 hover:text-[#2563EB] dark:hover:text-[#5EEAD4]"
                >
                  {link.label}
                </a>
              ))}
            </nav>
            <div className="pt-2 border-t border-[#E2E8F0] dark:border-white/10 space-y-2.5">
              <ThemeSwitcher
                variant="segmented"
                showLabels
                size="xs"
                className="w-full"
                testId="landing-mobile-theme-switcher"
              />
              <div className="flex flex-col sm:flex-row gap-2">
                {authSession?.access_token ? (
                  <button
                    type="button"
                    onClick={handleExploreWorkspace}
                    className="flex-1 py-2.5 rounded-lg border border-[#CBD5E1] dark:border-white/20 bg-white dark:bg-white/10 text-[#10243E] dark:text-white text-xs font-bold cursor-pointer"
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
                    className="flex-1 py-2.5 rounded-lg border border-[#CBD5E1] dark:border-white/20 bg-white dark:bg-white/5 text-[#10243E] dark:text-white text-xs font-bold cursor-pointer"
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
          </div>
        )}
      </header>

      <main className="flex-1">
        {/* SECTION ONE — OUTSTANDING DUAL-THEME HERO */}
        <section
          id="hero"
          className="scroll-mt-16 bg-gradient-to-br from-[#F5F8FF] via-[#EDF4FF] to-[#E6FAF5] text-[#10243E] dark:from-[#09090B] dark:via-[#0F0E0C] dark:to-[#171512] dark:text-white relative overflow-hidden"
        >
          {/* Radial fintech atmospheric illumination */}
          <div
            aria-hidden="true"
            className="pointer-events-none absolute inset-0"
            style={{
              backgroundImage: isDark
                ? 'radial-gradient(circle at 18% 20%, rgba(255, 250, 240, 0.08), transparent 45%), radial-gradient(circle at 80% 25%, rgba(255, 245, 220, 0.07), transparent 48%), radial-gradient(circle at 60% 85%, rgba(94, 234, 212, 0.06), transparent 45%)'
                : 'radial-gradient(circle at 18% 20%, rgba(37, 99, 235, 0.14), transparent 48%), radial-gradient(circle at 82% 28%, rgba(97, 85, 245, 0.12), transparent 46%), radial-gradient(circle at 65% 82%, rgba(13, 148, 136, 0.14), transparent 48%)',
            }}
          />

          <div className="relative max-w-[1620px] mx-auto px-4 sm:px-8 lg:px-10 xl:px-14 py-12 sm:py-16 lg:py-20">
            <div className="grid grid-cols-1 lg:grid-cols-12 gap-8 lg:gap-10 items-center">
              {/* Left Copy Column — Dominant Hero Typography */}
              <div className="lg:col-span-7 space-y-6">
                <div className="inline-flex items-center gap-2 px-3.5 py-1.5 rounded-full bg-white/90 border border-blue-200 text-[#2563EB] shadow-2xs dark:bg-[#191815] dark:border-[#3D3A33] dark:text-[#F5F2EB] dark:shadow-[inset_0_1px_0_rgba(255,250,240,0.12)] text-xs font-semibold">
                  <Sparkles className="w-3.5 h-3.5 text-[#0D9488] dark:text-[#5EEAD4]" />
                  <span>Built for India&apos;s Chartered Accountants</span>
                </div>

                <h1 className="text-[2.65rem] sm:text-[3.6rem] lg:text-[3.85rem] xl:text-[4.55rem] 2xl:text-[5rem] font-extrabold font-hero-display leading-[0.98] tracking-[-0.04em] text-[#10243E] dark:text-white">
                  <span className="block font-extrabold text-[#10243E] dark:text-[#F5F2EB]">Your expertise.</span>
                  <span className="block font-extrabold text-[#10243E] dark:text-[#F5F2EB]">Our intelligence.</span>
                  <span className="block mt-1.5 font-extrabold bg-gradient-to-r from-[#2563EB] via-[#6155F5] to-[#059669] dark:from-[#FFFFFF] dark:via-[#EAE6DC] dark:to-[#5EEAD4] bg-clip-text text-transparent">
                    Unlimited possibilities.
                  </span>
                </h1>

                <p className="text-lg sm:text-xl text-[#475569] dark:text-[#EAE6DC] leading-relaxed max-w-xl font-medium">
                  Tax preparation, review, and client insights in one intelligent workspace.
                </p>

                <div className="flex flex-wrap items-center gap-3.5 pt-1">
                  <button
                    type="button"
                    data-testid="hero-explore-workspace-btn"
                    onClick={() => handleExploreWorkspace('/dashboard')}
                    className="px-7 py-4 rounded-xl bg-gradient-to-r from-[#2563EB] to-[#6155F5] dark:from-white dark:to-[#EAE6DC] hover:opacity-95 text-white dark:text-[#09090B] text-[15px] font-bold inline-flex items-center gap-2.5 shadow-lg shadow-blue-600/20 dark:shadow-black/60 cursor-pointer hover:-translate-y-0.5 transition-all"
                  >
                    <span>Explore CA Bharat AI</span>
                    <ArrowRight className="w-4 h-4 text-[#5EEAD4] dark:text-[#09090B]" />
                  </button>

                  <button
                    type="button"
                    data-testid="hero-experience-demo-btn"
                    onClick={() => handleOpenDemo()}
                    className="px-7 py-4 rounded-xl bg-white/95 hover:bg-white border border-[#CBD5E1] text-[#10243E] shadow-xs dark:bg-[#191815] dark:hover:bg-[#24211D] dark:border-[#3D3A33] dark:text-white dark:shadow-[inset_0_1px_0_rgba(255,250,240,0.12)] text-[15px] font-bold inline-flex items-center gap-2.5 cursor-pointer hover:-translate-y-0.5 transition-all"
                  >
                    <PlayCircle className="w-4 h-4 text-[#2563EB] dark:text-[#5EEAD4]" />
                    <span>Experience a Demo</span>
                  </button>
                </div>

                <p className="text-xs font-semibold tracking-wide text-[#64748B] dark:text-[#B6B0A4] pt-0.5">
                  AI assists · Rules calculate · CA decides
                </p>
              </div>

              {/* Right Visual Composition Column — Compact Focused Preview */}
              <div className="lg:col-span-5 relative">
                <div className="relative mx-auto lg:ml-auto lg:mr-0 w-full max-w-[440px] xl:max-w-[475px] pt-4 pb-5 sm:px-3">
                  {/* Subtle connecting lines behind cards (desktop/tablet) */}
                  <svg
                    aria-hidden="true"
                    viewBox="0 0 640 420"
                    className="hidden sm:block pointer-events-none absolute inset-0 w-full h-full opacity-50 dark:opacity-40"
                  >
                    <path
                      d="M 80 55 C 150 55, 165 115, 220 125"
                      fill="none"
                      stroke={isDark ? '#EAE6DC' : '#0D9488'}
                      strokeWidth="1.5"
                      strokeDasharray="4 4"
                    />
                    <path
                      d="M 150 355 C 235 355, 280 305, 350 295"
                      fill="none"
                      stroke={isDark ? '#5EEAD4' : '#2563EB'}
                      strokeWidth="1.5"
                      strokeDasharray="4 4"
                    />
                  </svg>

                  {/* Top-Left Floating Document Card */}
                  <div className="sm:absolute sm:-top-1 sm:left-0 z-20 mb-2.5 sm:mb-0 rounded-xl bg-white/95 border border-[#CBD5E1] text-[#10243E] dark:bg-[#191815]/95 dark:border-[#47433B] dark:text-white dark:shadow-[inset_0_1px_0_rgba(255,250,240,0.14)] backdrop-blur-md px-3 py-2 shadow-lg cb-float max-w-[270px]">
                    <div className="flex items-center gap-2">
                      <div className="w-7 h-7 rounded-lg bg-[#EDF4FF] border border-blue-200 text-[#0D9488] dark:bg-[#24211D] dark:border-[#47433B] dark:text-[#5EEAD4] flex items-center justify-center shrink-0">
                        <FileText className="w-3.5 h-3.5" />
                      </div>
                      <div>
                        <p className="text-[10px] font-bold uppercase tracking-wider text-[#0D9488] dark:text-[#5EEAD4]">
                          Documents Organized
                        </p>
                        <p className="text-[11px] font-semibold text-[#10243E] dark:text-white">
                          Form 16 · 26AS · AIS/TIS · ₹9,60,000
                        </p>
                      </div>
                    </div>
                  </div>

                  {/* Center Main Frosted Composition Card (Compact ITR-1 + Regime Chart) */}
                  <div className="relative z-10 rounded-2xl bg-white dark:bg-[#191815] text-[#081B33] dark:text-white border border-blue-200/85 dark:border-[#3D3A33] shadow-xl dark:shadow-[inset_0_1px_0_rgba(255,250,240,0.14),0_18px_42px_rgba(0,0,0,0.75)] overflow-hidden sm:mt-6">
                    <div className="px-3.5 py-2 bg-[#10243E] dark:bg-[#11100E] text-white flex items-center justify-between gap-2 text-[11px] border-b border-transparent dark:border-[#302D27]">
                      <div className="flex items-center gap-2 min-w-0">
                        <span className="px-1.5 py-0.5 rounded bg-[#2563EB] dark:bg-white dark:text-[#09090B] text-white font-bold text-[9.5px] shrink-0">
                          ITR-1
                        </span>
                        <span className="font-semibold truncate">
                          Rahul Sharma · AY 2026-27
                        </span>
                      </div>
                      <span className="px-1.5 py-0.5 rounded bg-amber-500/20 text-amber-200 border border-amber-400/35 text-[9.5px] font-semibold whitespace-nowrap shrink-0">
                        Draft Preview
                      </span>
                    </div>

                    <div className="p-2.5 sm:p-3 space-y-2 bg-[#EDF4FF]/65 dark:bg-[#141311]">
                      <img
                        src="/previews/v2-studio-kpi-crop.png"
                        alt="Actual preparation studio readiness cards for synthetic ITR-1 case Rahul Sharma AY 2026-27"
                        width={746}
                        height={106}
                        className="cb-preserve-light w-full h-auto rounded-lg border border-[#E2E8F0] dark:border-[#3A3730] bg-white shadow-2xs"
                      />
                      <img
                        src="/previews/v2-recon-chart-crop.png"
                        alt="Side-by-side Old vs New Tax Regime comparison chart for synthetic ITR-1 case"
                        width={746}
                        height={259}
                        className="cb-preserve-light w-full h-auto rounded-lg border border-[#E2E8F0] dark:border-[#3A3730] bg-white shadow-2xs"
                      />
                    </div>
                  </div>

                  {/* Bottom Floating Financial Review Indicator */}
                  <div className="sm:absolute sm:-bottom-2 sm:left-2 z-20 mt-2.5 sm:mt-0 rounded-xl bg-white/95 border border-emerald-200 text-[#10243E] dark:bg-[#191815]/95 dark:border-[#47433B] dark:text-white dark:shadow-[inset_0_1px_0_rgba(255,250,240,0.14)] backdrop-blur-md px-3 py-2 shadow-lg cb-float-delayed inline-flex items-center gap-2">
                    <div className="w-6 h-6 rounded-lg bg-emerald-50 border border-emerald-200 text-[#059669] dark:bg-[#24211D] dark:border-[#47433B] dark:text-[#34D399] flex items-center justify-center shrink-0">
                      <CheckCircle2 className="w-3.5 h-3.5" />
                    </div>
                    <div>
                      <p className="text-[9.5px] font-bold uppercase tracking-wider text-[#059669] dark:text-[#34D399]">
                        Financial Review Match
                      </p>
                      <p className="text-[11px] font-semibold text-[#10243E] dark:text-white">
                        TDS Reconciled · ₹48,000 Credit
                      </p>
                    </div>
                  </div>

                  {/* Bottom-Right Floating Annual Insights Mini Card */}
                  <div className="cb-preserve-light hidden sm:block sm:absolute sm:-bottom-3 sm:right-0 z-20 w-32 xl:w-36 rounded-xl bg-white border border-indigo-200 dark:border-[#47433B] p-1.5 shadow-xl cb-float">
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
        <section id="what-we-do" className="scroll-mt-16 py-14 sm:py-18 bg-[#EDF4FF] dark:bg-[#11100E] dark:border-y dark:border-[#292622]">
          <div className="max-w-[1620px] mx-auto px-4 sm:px-8 lg:px-10 xl:px-14 space-y-8">
            <div className="space-y-2 max-w-2xl">
              <span className="text-xs font-bold uppercase tracking-wider text-[#2563EB] dark:text-[#5EEAD4]">
                What We Do
              </span>
              <h2 className="text-3xl sm:text-4xl font-extrabold text-[#10243E] dark:text-white font-display tracking-tight">
                Less paperwork. More possibilities.
              </h2>
            </div>

            {/* 4 Colorful Asymmetric Bento Feature Blocks with Interactive 3D Hover */}
            <div className="grid grid-cols-1 md:grid-cols-12 gap-5 [perspective:1200px]">
              {/* 1. Document Intelligence (Midnight Navy -> Electric Blue Light | Glossy Obsidian Cream Dark) */}
              <Card3D className="md:col-span-7 rounded-2xl bg-gradient-to-br from-[#081B33] via-[#102E5C] to-[#2563EB] dark:from-[#1E1C18] dark:via-[#191815] dark:to-[#12110F] dark:border dark:border-[#3D3A33] dark:shadow-[inset_0_1px_0_rgba(255,250,240,0.14)] text-white p-6 sm:p-7 flex flex-col justify-between gap-5 shadow-md hover:shadow-2xl hover:shadow-blue-900/25 dark:hover:shadow-black/80">
                <div className="flex items-start justify-between gap-4">
                  <div className="space-y-2 max-w-lg">
                    <div className="w-10 h-10 rounded-xl bg-white/15 dark:bg-white dark:text-[#09090B] border border-white/20 dark:border-white flex items-center justify-center text-[#5EEAD4]">
                      <FolderOpen className="w-5 h-5" />
                    </div>
                    <h3 className="text-xl font-bold font-display text-white">Document Intelligence</h3>
                    <p className="text-sm text-blue-100 dark:text-[#EAE6DC]">
                      Turn salary slips, bank statements, and invoices into structured figures.
                    </p>
                  </div>
                </div>
                <div className="cb-preserve-light rounded-xl bg-white/95 p-2 border border-white/25 dark:border-[#3A3730] shadow-sm">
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
              </Card3D>

              {/* 2. Financial Review (Royal Indigo Light | Warm Creamy Espresso Satin Dark) */}
              <Card3D className="md:col-span-5 rounded-2xl bg-gradient-to-br from-[#4338CA] to-[#6155F5] dark:from-[#23201B] dark:to-[#171512] dark:border dark:border-[#47433B] dark:shadow-[inset_0_1px_0_rgba(255,250,240,0.14)] text-white p-6 sm:p-7 flex flex-col justify-between gap-5 shadow-md hover:shadow-2xl hover:shadow-indigo-900/30 dark:hover:shadow-black/80">
                <div className="space-y-2">
                  <div className="w-10 h-10 rounded-xl bg-white/15 dark:bg-white/10 border border-white/20 dark:border-[#47433B] flex items-center justify-center text-[#5EEAD4]">
                    <Scale className="w-5 h-5" />
                  </div>
                  <h3 className="text-xl font-bold font-display text-white">Financial Review</h3>
                  <p className="text-sm text-indigo-100 dark:text-[#EAE6DC]">
                    Spot missing documents, duplicates, and TDS mismatches early.
                  </p>
                </div>

                {/* Clean visual discrepancy comparison widget */}
                <div className="rounded-xl bg-[#081B33]/55 dark:bg-[#0D0C0B] border border-white/15 dark:border-[#302D27] p-4 space-y-2.5 text-xs">
                  <div className="flex items-center justify-between text-indigo-100 dark:text-white">
                    <span>Salary Credit Check</span>
                    <span className="px-2 py-0.5 rounded-full bg-[#10B981]/25 text-[#5EEAD4] font-bold text-[10px]">
                      Resolved
                    </span>
                  </div>
                  <div className="grid grid-cols-3 gap-2 pt-1 font-mono text-[11px]">
                    <div className="rounded-lg bg-white/10 dark:bg-[#191815] p-2">
                      <span className="text-indigo-200 dark:text-[#B6B0A4] block text-[10px]">Form 16</span>
                      <strong className="text-white">₹48,000</strong>
                    </div>
                    <div className="rounded-lg bg-white/10 dark:bg-[#191815] p-2">
                      <span className="text-indigo-200 dark:text-[#B6B0A4] block text-[10px]">Initial 26AS</span>
                      <strong className="text-amber-200">₹46,000</strong>
                    </div>
                    <div className="rounded-lg bg-[#10B981]/25 border border-[#5EEAD4]/35 p-2">
                      <span className="text-[#5EEAD4] block text-[10px]">Verified</span>
                      <strong className="text-white">₹48,000</strong>
                    </div>
                  </div>
                </div>
              </Card3D>

              {/* 3. Tax Preparation (Crisp Ice/White in Light, Dark Creamy Onyx in Dark) */}
              <Card3D className="md:col-span-5 rounded-2xl bg-white border border-blue-200/80 text-[#10243E] dark:bg-[#191815] dark:border-[#3D3A33] dark:text-white dark:shadow-[inset_0_1px_0_rgba(255,250,240,0.12)] p-6 sm:p-7 flex flex-col justify-between gap-4 shadow-sm hover:shadow-2xl hover:shadow-blue-900/15 dark:hover:shadow-black/80">
                <div className="space-y-2">
                  <div className="w-10 h-10 rounded-xl bg-[#EDF4FF] border border-blue-200 text-[#2563EB] dark:bg-[#24211D] dark:border-[#47433B] dark:text-white flex items-center justify-center">
                    <FileCheck2 className="w-5 h-5" />
                  </div>
                  <h3 className="text-xl font-bold text-[#10243E] dark:text-white font-display">Tax Preparation</h3>
                  <p className="text-sm text-[#64748B] dark:text-[#EAE6DC]">
                    Compare tax regimes and finish CA-reviewed schedules faster.
                  </p>
                </div>
                <div className="rounded-xl bg-[#EDF4FF]/80 dark:bg-[#12110F] p-2 border border-blue-100 dark:border-[#302D27]">
                  <img
                    src="/previews/v2-studio-kpi-crop.png"
                    alt="ITR-1 preparation completeness and net refund summary"
                    loading="lazy"
                    decoding="async"
                    width={746}
                    height={106}
                    className="cb-preserve-light w-full h-auto rounded-lg"
                  />
                </div>
              </Card3D>

              {/* 4. Financial Insights (Emerald -> Mint Teal Light | Obsidian Charcoal & Cream/Emerald Accent Dark) */}
              <Card3D className="md:col-span-7 rounded-2xl bg-gradient-to-br from-[#065F46] via-[#0D9488] to-[#10B981] dark:from-[#161B19] dark:via-[#151816] dark:to-[#111210] dark:border dark:border-[#3A433E] dark:shadow-[inset_0_1px_0_rgba(255,250,240,0.12)] text-white p-6 sm:p-7 flex flex-col justify-between gap-5 shadow-md hover:shadow-2xl hover:shadow-emerald-950/25 dark:hover:shadow-black/80">
                <div className="space-y-2 max-w-lg">
                  <div className="w-10 h-10 rounded-xl bg-white/15 dark:bg-[#34D399]/15 border border-white/25 dark:border-[#34D399]/35 flex items-center justify-center text-[#5EEAD4]">
                    <TrendingUp className="w-5 h-5" />
                  </div>
                  <h3 className="text-xl font-bold font-display text-white">Financial Insights</h3>
                  <p className="text-sm text-emerald-50 dark:text-[#EAE6DC]">
                    Turn annual tax records into clear client financial snapshots.
                  </p>
                </div>
                <div className="cb-preserve-light rounded-xl bg-white/95 p-2 border border-white/25 dark:border-[#3A3730] shadow-sm">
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
              </Card3D>
            </div>
          </div>
        </section>

        {/* SECTION THREE — TWO POWERFUL SOLUTIONS */}
        <section id="solutions" className="scroll-mt-16 py-14 sm:py-18 bg-[#F5F8FF] dark:bg-[#09090B]">
          <div className="max-w-[1620px] mx-auto px-4 sm:px-8 lg:px-10 xl:px-14 space-y-8">
            <div className="space-y-2 max-w-2xl">
              <span className="text-xs font-bold uppercase tracking-wider text-[#6155F5] dark:text-[#EAE6DC]">
                Core Solutions
              </span>
              <h2 className="text-3xl sm:text-4xl font-extrabold text-[#10243E] dark:text-white font-display tracking-tight">
                One platform. Two powerful solutions.
              </h2>
            </div>

            <div className="grid grid-cols-1 lg:grid-cols-2 gap-6 [perspective:1200px]">
              {/* Solution 1 — Intelligent Tax Preparation */}
              <Card3D className="rounded-3xl bg-gradient-to-br from-[#081B33] via-[#173978] to-[#2563EB] dark:from-[#1E1C18] dark:via-[#171512] dark:to-[#11100E] dark:border dark:border-[#3D3A33] dark:shadow-[inset_0_1px_0_rgba(255,250,240,0.16),0_18px_40px_rgba(0,0,0,0.6)] text-white p-7 sm:p-8 flex flex-col justify-between gap-6 shadow-lg hover:shadow-2xl dark:hover:shadow-black/85">
                <div className="space-y-4">
                  <span className="inline-flex px-3 py-1 rounded-full bg-white/15 dark:bg-white dark:text-[#09090B] border border-white/20 dark:border-white text-[11px] font-bold tracking-wider uppercase text-[#5EEAD4]">
                    Intelligent Tax Preparation
                  </span>
                  <h3 className="text-2xl sm:text-3xl font-extrabold font-display leading-snug text-white">
                    From client documents to reviewed income tax returns.
                  </h3>

                  {/* Visual Document -> Review -> Prepared ITR Journey */}
                  <div className="flex flex-wrap items-center gap-2 pt-1 text-xs font-semibold">
                    <span className="px-3 py-1.5 rounded-lg bg-white/15 dark:bg-[#24211D] border border-white/20 dark:border-[#3D3A33]">
                      1. Client Docs
                    </span>
                    <ArrowRight className="w-4 h-4 text-[#5EEAD4]" />
                    <span className="px-3 py-1.5 rounded-lg bg-white/15 dark:bg-[#24211D] border border-white/20 dark:border-[#3D3A33]">
                      2. Financial Review
                    </span>
                    <ArrowRight className="w-4 h-4 text-[#5EEAD4]" />
                    <span className="px-3 py-1.5 rounded-lg bg-[#5EEAD4] text-[#081B33] font-bold">
                      3. Prepared ITR
                    </span>
                  </div>
                </div>

                <div className="cb-preserve-light rounded-2xl bg-white p-2.5 shadow-md">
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
                    onClick={() => handleExploreWorkspace('/tax-reconciliation')}
                    className="px-5 py-2.5 rounded-xl bg-white text-[#081B33] hover:bg-[#EDF4FF] dark:bg-white dark:text-[#09090B] dark:hover:bg-[#EAE6DC] text-xs font-bold inline-flex items-center gap-2 cursor-pointer shadow-xs"
                  >
                    <span>Open Tax Preparation</span>
                    <ArrowRight className="w-4 h-4 text-[#2563EB] dark:text-[#09090B]" />
                  </button>
                </div>
              </Card3D>

              {/* Solution 2 — Financial Intelligence */}
              <Card3D className="rounded-3xl bg-gradient-to-br from-[#064E3B] via-[#0D9488] to-[#10B981] dark:from-[#1B1A17] dark:via-[#161512] dark:to-[#10100E] dark:border dark:border-[#3D3A33] dark:shadow-[inset_0_1px_0_rgba(255,250,240,0.16),0_18px_40px_rgba(0,0,0,0.6)] text-white p-7 sm:p-8 flex flex-col justify-between gap-6 shadow-lg hover:shadow-2xl dark:hover:shadow-black/85">
                <div className="space-y-4">
                  <span className="inline-flex px-3 py-1 rounded-full bg-white/15 dark:bg-[#5EEAD4] dark:text-[#09090B] border border-white/20 dark:border-[#5EEAD4] text-[11px] font-bold tracking-wider uppercase text-[#5EEAD4]">
                    Financial Intelligence
                  </span>
                  <h3 className="text-2xl sm:text-3xl font-extrabold font-display leading-snug text-white">
                    Turn tax season into year-round client value.
                  </h3>
                  <p className="text-sm text-emerald-50 dark:text-[#EAE6DC]">
                    Annual income snapshots, composition charts, and clear client takeaways.
                  </p>
                </div>

                <div className="cb-preserve-light grid grid-cols-1 sm:grid-cols-12 gap-3 items-center rounded-2xl bg-white p-3 shadow-md">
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
                    onClick={() => handleExploreWorkspace('/insights-delivery')}
                    className="px-5 py-2.5 rounded-xl bg-[#081B33] text-white hover:bg-[#102E5C] dark:bg-white dark:text-[#09090B] dark:hover:bg-[#EAE6DC] text-xs font-bold inline-flex items-center gap-2 cursor-pointer shadow-xs"
                  >
                    <span>Explore Financial Insights</span>
                    <ArrowRight className="w-4 h-4 text-[#5EEAD4] dark:text-[#09090B]" />
                  </button>
                </div>
              </Card3D>
            </div>
          </div>
        </section>

        {/* SECTION FOUR — HOW IT WORKS + COMPACT CUSTOMER SEGMENT STRIP */}
        <section
          id="how-it-works"
          className="scroll-mt-16 py-16 sm:py-20 bg-gradient-to-b from-[#081B33] via-[#0B2240] to-[#081B33] dark:from-[#11100E] dark:via-[#141311] dark:to-[#0C0B0A] dark:border-y dark:border-[#292622] text-white relative overflow-hidden"
        >
          {/* Subtle atmospheric illumination & grid depth */}
          <div
            aria-hidden="true"
            className="pointer-events-none absolute inset-0"
            style={{
              backgroundImage: isDark
                ? 'radial-gradient(circle at 20% 15%, rgba(255, 250, 240, 0.05), transparent 45%), radial-gradient(circle at 80% 80%, rgba(94, 234, 212, 0.05), transparent 42%)'
                : 'radial-gradient(circle at 22% 18%, rgba(37, 99, 235, 0.16), transparent 46%), radial-gradient(circle at 82% 82%, rgba(94, 234, 212, 0.10), transparent 44%)',
            }}
          />

          <div className="relative max-w-[1620px] mx-auto px-4 sm:px-8 lg:px-10 xl:px-14 space-y-10">
            <div className="text-center max-w-2xl mx-auto space-y-2.5">
              <span className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full bg-white/8 dark:bg-[#191815] border border-white/15 dark:border-[#3D3A33] text-[11px] font-bold uppercase tracking-widest text-[#5EEAD4]">
                Workflow
              </span>
              <h2 className="text-3xl sm:text-4xl font-extrabold font-display tracking-tight text-white">
                Simple from start to finish.
              </h2>
            </div>

            {/* 4 Connected Glassmorphic Step Cards with 3D Hover */}
            <div className="relative [perspective:1200px]">
              <div
                aria-hidden="true"
                className="hidden md:block absolute top-11 left-[12%] right-[12%] h-px bg-gradient-to-r from-[#2563EB]/60 via-[#6155F5]/70 to-[#5EEAD4]/75 dark:from-white/25 dark:via-[#EAE6DC]/50 dark:to-[#5EEAD4]/60"
              />

              <div className="grid grid-cols-1 md:grid-cols-4 gap-4 relative">
                {HOW_IT_WORKS_STEPS.map((item) => {
                  const Icon = item.icon
                  return (
                    <Card3D
                      key={item.title}
                      maxTilt={4}
                      className="rounded-2xl bg-white/[0.05] hover:bg-white/[0.09] dark:bg-[#191815]/95 dark:hover:bg-[#22201C] border border-white/12 hover:border-white/25 dark:border-[#3D3A33] dark:hover:border-white/40 dark:shadow-[inset_0_1px_0_rgba(255,250,240,0.12)] backdrop-blur-sm p-5 flex md:flex-col items-start md:items-center md:text-center gap-4 shadow-lg"
                    >
                      <div className="flex items-center md:justify-center relative shrink-0">
                        <div
                          className={`w-13 h-13 rounded-2xl bg-gradient-to-br ${item.gradient} p-0.5 shadow-lg relative z-10`}
                        >
                          <div className="w-full h-full rounded-[14px] bg-[#081B33]/55 dark:bg-[#09090B]/75 flex items-center justify-center text-white">
                            <Icon className="w-5 h-5" />
                          </div>
                        </div>
                        <span className="hidden md:inline-flex -mt-9 -ml-2 z-20 px-1.5 py-0.5 rounded-full bg-[#0F2A4D] dark:bg-white text-[#5EEAD4] dark:text-[#09090B] border border-white/20 dark:border-white text-[9.5px] font-mono font-bold shadow-xs">
                          {item.step}
                        </span>
                      </div>

                      <div className="space-y-1.5">
                        <div className="flex items-center md:justify-center gap-2">
                          <span className="md:hidden text-[10px] font-mono font-bold px-1.5 py-0.5 rounded bg-white/10 text-[#5EEAD4]">
                            {item.step}
                          </span>
                          <span className="text-[11px] font-extrabold tracking-widest text-[#5EEAD4]">
                            {item.title}
                          </span>
                        </div>
                        <p className="text-xs sm:text-sm text-slate-200 dark:text-[#EAE6DC] leading-relaxed">
                          {item.summary}
                        </p>
                      </div>
                    </Card3D>
                  )
                })}
              </div>
            </div>

            {/* Compact Customer Segment Strip */}
            <div className="pt-6 border-t border-white/10 dark:border-[#292622] space-y-3 [perspective:1200px]">
              <div className="text-[11px] font-semibold uppercase tracking-widest text-slate-300/80 dark:text-[#B6B0A4]">
                <span>Explore By Client Profile</span>
              </div>
              <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3.5">
                {CLIENT_SEGMENTS.map((seg) => {
                  const Icon = seg.icon
                  return (
                    <Card3D
                      as="button"
                      key={seg.caseKey}
                      type="button"
                      maxTilt={4}
                      data-testid={`segment-${seg.caseKey}`}
                      onClick={() => handleOpenDemo(seg.caseKey)}
                      className="rounded-xl bg-white/[0.06] hover:bg-white/[0.12] dark:bg-[#191815] dark:hover:bg-[#23211C] border border-white/14 hover:border-[#5EEAD4]/50 dark:border-[#3D3A33] dark:hover:border-white/50 dark:shadow-[inset_0_1px_0_rgba(255,250,240,0.10)] px-4 py-3.5 flex items-center justify-between gap-3 text-left cursor-pointer group shadow-sm"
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
                          <span className="inline-block mt-0.5 text-[10px] font-semibold px-1.5 py-0.5 rounded bg-white/8 dark:bg-[#24211D] text-slate-200 dark:text-[#EAE6DC]">
                            {seg.tag}
                          </span>
                        </div>
                      </div>
                      <ArrowRight className="w-4 h-4 text-slate-300 group-hover:text-[#5EEAD4] dark:group-hover:text-white group-hover:translate-x-1 transition-all shrink-0" />
                    </Card3D>
                  )
                })}
              </div>
            </div>
          </div>
        </section>

        {/* SECTION FIVE — BEYOND TAX SEASON */}
        <section
          id="our-vision"
          className="scroll-mt-16 py-14 sm:py-18 bg-gradient-to-b from-[#EDF4FF] to-[#F5F8FF] dark:from-[#09090B] dark:to-[#11100E]"
        >
          <div className="max-w-[1620px] mx-auto px-4 sm:px-8 lg:px-10 xl:px-14 space-y-8">
            <div className="text-center max-w-2xl mx-auto space-y-2">
              <span className="text-xs font-bold uppercase tracking-wider text-[#0D9488] dark:text-[#5EEAD4]">
                Our Vision
              </span>
              <h2 className="text-3xl sm:text-4xl font-extrabold text-[#10243E] dark:text-white font-display tracking-tight">
                Be more than a tax preparer.
              </h2>
              <p className="text-sm sm:text-base text-[#64748B] dark:text-[#EAE6DC]">
                Build stronger financial relationships with your clients throughout the year.
              </p>
            </div>

            <div className="grid grid-cols-1 lg:grid-cols-3 gap-6 [perspective:1200px]">
              {VISION_TIERS.map((tier) => (
                <Card3D
                  key={tier.tier}
                  maxTilt={4.5}
                  className={`rounded-3xl border p-7 flex flex-col justify-between gap-6 shadow-sm hover:shadow-2xl ${tier.surface}`}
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
                </Card3D>
              ))}
            </div>
          </div>
        </section>

        {/* SECTION SIX — FINAL CTA AND PRACTICE VALUE SPLIT */}
        <section className="py-16 sm:py-20 bg-gradient-to-r from-[#0F2A5C] via-[#2563EB] to-[#6155F5] dark:from-[#191815] dark:via-[#141311] dark:to-[#09090B] dark:border-t dark:border-[#302D27] text-white relative overflow-hidden">
          <div
            aria-hidden="true"
            className="pointer-events-none absolute inset-0"
            style={{
              backgroundImage: isDark
                ? 'radial-gradient(circle at 22% 20%, rgba(255, 250, 240, 0.08), transparent 52%), radial-gradient(circle at 82% 80%, rgba(94, 234, 212, 0.06), transparent 45%)'
                : 'radial-gradient(circle at 20% 25%, rgba(94, 234, 212, 0.20), transparent 52%), radial-gradient(circle at 85% 75%, rgba(255, 255, 255, 0.14), transparent 45%)',
            }}
          />
          <div className="relative max-w-[1620px] mx-auto px-4 sm:px-8 lg:px-10 xl:px-14">
            <div className="grid grid-cols-1 lg:grid-cols-12 gap-8 lg:gap-12 items-center">
              <div className="lg:col-span-6 space-y-6 text-center lg:text-left">
                <h2 className="text-3xl sm:text-5xl font-extrabold font-hero-display leading-[1.08]">
                  File better.
                  <br />
                  Understand more.
                  <br />
                  <span className="text-[#5EEAD4]">Advise all year.</span>
                </h2>

                <div className="flex flex-wrap items-center justify-center lg:justify-start gap-3 pt-1">
                  <button
                    type="button"
                    data-testid="final-cta-experience-btn"
                    onClick={() => handleExploreWorkspace('/dashboard')}
                    className="px-7 py-3.5 rounded-xl bg-white text-[#081B33] hover:bg-[#EDF4FF] dark:bg-white dark:text-[#09090B] dark:hover:bg-[#EAE6DC] text-sm font-bold inline-flex items-center gap-2 shadow-xl hover:-translate-y-0.5 cursor-pointer"
                  >
                    <span>Experience CA Bharat AI</span>
                    <ArrowRight className="w-4 h-4 text-[#2563EB] dark:text-[#09090B]" />
                  </button>
                  <button
                    type="button"
                    onClick={() => handleOpenDemo()}
                    className="px-5 py-3.5 rounded-xl bg-white/10 hover:bg-white/18 border border-white/25 text-white text-sm font-semibold inline-flex items-center gap-2 cursor-pointer transition-colors"
                  >
                    <PlayCircle className="w-4 h-4 text-[#5EEAD4]" />
                    <span>Explore Demo</span>
                  </button>
                </div>

                <div className="pt-4 border-t border-white/15 flex flex-wrap items-center justify-center lg:justify-start gap-x-4 gap-y-2 text-xs font-medium text-blue-100 dark:text-[#EAE6DC]">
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

              <div className="lg:col-span-6 space-y-3 [perspective:1200px]">
                {[
                  {
                    num: '01',
                    title: 'Tax Ready',
                    detail: 'Clean return schedules structured directly from client PDFs & statements.',
                    icon: FileCheck2,
                  },
                  {
                    num: '02',
                    title: 'Discrepancy Free',
                    detail: 'Spot Form 16, 26AS & AIS differences before review & filing.',
                    icon: Scale,
                  },
                  {
                    num: '03',
                    title: 'Year-Round Advisory',
                    detail: 'Share clear annual financial insights with every client after tax season.',
                    icon: TrendingUp,
                  },
                ].map((pillar) => {
                  const Icon = pillar.icon
                  return (
                    <Card3D
                      key={pillar.num}
                      maxTilt={3.5}
                      className="rounded-2xl bg-white/10 hover:bg-white/14 dark:bg-[#191815]/95 dark:hover:bg-[#22201C] border border-white/20 dark:border-[#3D3A33] backdrop-blur-md p-4 sm:p-5 flex items-center gap-4 shadow-lg"
                    >
                      <div className="w-11 h-11 rounded-xl bg-white/15 dark:bg-white/10 border border-white/20 flex items-center justify-center text-[#5EEAD4] shrink-0">
                        <Icon className="w-5 h-5" />
                      </div>
                      <div className="min-w-0 flex-1">
                        <div className="flex items-center gap-2">
                          <span className="text-[10px] font-mono font-bold px-1.5 py-0.5 rounded bg-white/15 text-[#5EEAD4]">
                            {pillar.num}
                          </span>
                          <h3 className="text-sm sm:text-base font-bold text-white font-display">
                            {pillar.title}
                          </h3>
                        </div>
                        <p className="text-xs sm:text-[13px] text-blue-100 dark:text-[#EAE6DC] mt-0.5 leading-snug">
                          {pillar.detail}
                        </p>
                      </div>
                    </Card3D>
                  )
                })}
              </div>
            </div>
          </div>
        </section>
      </main>

      {/* COMPACT FOOTER WITH DISCLOSURES & ACCESSIBILITY UTILITIES */}
      <footer className="bg-white text-[#64748B] border-t border-[#E2E8F0] dark:bg-[#060607] dark:text-[#B6B0A4] dark:border-[#292622] py-7 text-xs">
        <div className="max-w-[1620px] mx-auto px-4 sm:px-8 lg:px-10 xl:px-14 space-y-5">
          <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-5">
            <div className="space-y-1.5 max-w-md">
              <Logo size="sm" theme="auto" compactSubtitle />
              <p className="text-[11.5px] text-[#64748B] dark:text-[#B6B0A4] leading-relaxed">
                Independent practice software for India&apos;s Chartered Accountants.
              </p>
            </div>

            <div className="flex flex-wrap items-center gap-x-6 gap-y-2 font-semibold text-[#10243E] dark:text-white">
              {NAV_LINKS.map((link) => (
                <a
                  key={link.id}
                  href={`#${link.id}`}
                  onClick={(e) => {
                    e.preventDefault()
                    scrollToSection(link.id)
                  }}
                  className="hover:text-[#2563EB] dark:hover:text-[#5EEAD4]"
                >
                  {link.label}
                </a>
              ))}
              <button
                type="button"
                onClick={() => navigate('/portal')}
                className="hover:text-[#2563EB] dark:hover:text-[#5EEAD4] cursor-pointer"
              >
                Client Portal
              </button>
              <button
                type="button"
                onClick={() => navigate('/help')}
                className="hover:text-[#2563EB] dark:hover:text-[#5EEAD4] cursor-pointer"
              >
                Privacy &amp; Compliance
              </button>
            </div>
          </div>

          <div className="pt-4 border-t border-[#E2E8F0] dark:border-[#292622] flex flex-col sm:flex-row sm:items-center justify-between gap-3 text-[11px] text-[#64748B] dark:text-[#B6B0A4]">
            <div className="flex flex-wrap items-center gap-3">
              <div className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-lg bg-[#EDF4FF] border border-[#E2E8F0] text-[#10243E] dark:bg-white/5 dark:border-white/10 dark:text-slate-200 w-fit">
                <Globe className="w-3.5 h-3.5 text-[#0D9488] dark:text-[#5EEAD4]" />
                <select
                  aria-label={t('language_label')}
                  data-testid="landing-language-switcher"
                  value={language}
                  onChange={(e) => setLanguage(e.target.value)}
                  className="bg-transparent text-xs font-semibold text-[#10243E] dark:text-slate-200 focus:outline-hidden cursor-pointer"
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
                onClick={() => handleExploreWorkspace('/firm-clients?action=add')}
                className="inline-flex items-center gap-1 hover:text-[#10243E] dark:hover:text-white cursor-pointer"
              >
                <UserPlus className="w-3 h-3 text-[#0D9488] dark:text-[#5EEAD4]" />
                <span>{t('add_new_customer')}</span>
              </button>
              <button
                type="button"
                data-testid="btn-existing-customers"
                onClick={() => setShowCustomersModal(true)}
                className="inline-flex items-center gap-1 hover:text-[#10243E] dark:hover:text-white cursor-pointer"
              >
                <Users className="w-3 h-3 text-[#0D9488] dark:text-[#5EEAD4]" />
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
        subtitle="Authenticate once to open your practice workspace"
        maxWidth="max-w-md"
      >
        <div className="space-y-4">
          <div className="flex items-center justify-between gap-2 pb-1">
            <span className="text-[11px] font-semibold text-[var(--cb-text-secondary)]">Appearance</span>
            <ThemeSwitcher variant="segmented" size="xs" testId="landing-signin-theme-switcher" />
          </div>
          <div className="flex border border-[var(--cb-border)] rounded-xl p-1 bg-[var(--cb-bg-subtle)] gap-1 text-xs">
            <button
              type="button"
              onClick={() => {
                setPanelTab('SIGN_IN')
                setPanelError(null)
              }}
              className={`flex-1 py-1.5 rounded-lg font-semibold transition-colors cursor-pointer ${
                panelTab === 'SIGN_IN'
                  ? 'bg-[var(--cb-card)] dark:bg-white text-[var(--cb-text)] dark:text-[#09090B] shadow-2xs border border-[var(--cb-border)]'
                  : 'text-[var(--cb-text-secondary)]'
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
                  ? 'bg-[var(--cb-card)] dark:bg-white text-[var(--cb-text)] dark:text-[#09090B] shadow-2xs border border-[var(--cb-border)]'
                  : 'text-[var(--cb-text-secondary)]'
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
                  ? 'bg-[var(--cb-card)] dark:bg-white text-[var(--cb-text)] dark:text-[#09090B] shadow-2xs border border-[var(--cb-border)]'
                  : 'text-[var(--cb-text-secondary)]'
              }`}
            >
              Client Portal
            </button>
          </div>

          {panelError && (
            <div
              role="alert"
              className="bg-[var(--cb-error-bg)] border border-[var(--cb-error-border)] text-[var(--cb-error-text)] rounded-lg p-2.5 text-xs"
            >
              {panelError}
            </div>
          )}

          {panelTab === 'SIGN_IN' && (
            <form onSubmit={handlePanelLogin} className="space-y-3 text-xs">
              <div>
                <label htmlFor="landing-login-user" className="block font-semibold text-[var(--cb-text)] mb-1">
                  Account Username / Email
                </label>
                <input
                  id="landing-login-user"
                  type="text"
                  autoComplete="username"
                  value={loginUsername}
                  onChange={(e) => setLoginUsername(e.target.value)}
                  placeholder="partner@firm.in"
                  className="w-full px-3 py-2 border border-[var(--cb-input-border)] rounded-lg bg-[var(--cb-input-bg)] text-[var(--cb-input-text)] text-xs"
                />
              </div>
              <div>
                <label htmlFor="landing-login-pass" className="block font-semibold text-[var(--cb-text)] mb-1">
                  Password
                </label>
                <input
                  id="landing-login-pass"
                  type="password"
                  autoComplete="current-password"
                  value={loginPassword}
                  onChange={(e) => setLoginPassword(e.target.value)}
                  placeholder="Enter password"
                  className="w-full px-3 py-2 border border-[var(--cb-input-border)] rounded-lg bg-[var(--cb-input-bg)] text-[var(--cb-input-text)] text-xs"
                />
              </div>
              <button
                type="submit"
                disabled={panelBusy}
                className="w-full py-2.5 rounded-lg bg-[#2563EB] dark:bg-white hover:bg-blue-700 dark:hover:bg-[#EAE6DC] text-white dark:text-[#09090B] font-bold transition-colors cursor-pointer disabled:opacity-60"
              >
                {panelBusy ? 'Signing In...' : 'Sign In & Open Workspace'}
              </button>
              <div className="flex items-center justify-between text-[11px] text-[var(--cb-text-secondary)] pt-1">
                <button
                  type="button"
                  onClick={() => {
                    setShowSignInModal(false)
                    navigate(pendingTargetRoute || '/dashboard')
                  }}
                  className="hover:text-[var(--cb-text)] hover:underline cursor-pointer"
                >
                  Continue as Preview &rarr;
                </button>
                <button
                  type="button"
                  onClick={() => {
                    setShowSignInModal(false)
                    setShowAuthModal(true)
                  }}
                  className="text-[var(--cb-royal)] font-semibold hover:underline cursor-pointer"
                >
                  Token Sign-In
                </button>
              </div>
            </form>
          )}

          {panelTab === 'REGISTER' && (
            <form onSubmit={handlePanelRegister} className="space-y-2.5 text-xs">
              <div>
                <label className="block font-semibold text-[var(--cb-text)] mb-1">CA Firm Name *</label>
                <input
                  type="text"
                  required
                  value={firmForm.firmName}
                  onChange={(e) => setFirmForm({ ...firmForm, firmName: e.target.value })}
                  placeholder="e.g. Deshmukh & Associates"
                  className="w-full px-3 py-2 border border-[var(--cb-input-border)] rounded-lg bg-[var(--cb-input-bg)] text-[var(--cb-input-text)] text-xs"
                />
              </div>
              <div className="grid grid-cols-2 gap-2">
                <div>
                  <label className="block font-semibold text-[var(--cb-text)] mb-1">ICAI FRN</label>
                  <input
                    type="text"
                    value={firmForm.icaiFrn}
                    onChange={(e) => setFirmForm({ ...firmForm, icaiFrn: e.target.value.toUpperCase() })}
                    placeholder="e.g. 123456W"
                    className="w-full px-3 py-2 border border-[var(--cb-input-border)] rounded-lg bg-[var(--cb-input-bg)] text-[var(--cb-input-text)] text-xs font-mono"
                  />
                </div>
                <div>
                  <label className="block font-semibold text-[var(--cb-text)] mb-1">Partner Name *</label>
                  <input
                    type="text"
                    required
                    value={firmForm.partnerName}
                    onChange={(e) => setFirmForm({ ...firmForm, partnerName: e.target.value })}
                    placeholder="CA Name"
                    className="w-full px-3 py-2 border border-[var(--cb-input-border)] rounded-lg bg-[var(--cb-input-bg)] text-[var(--cb-input-text)] text-xs"
                  />
                </div>
              </div>
              <div>
                <label className="block font-semibold text-[var(--cb-text)] mb-1">Partner Email *</label>
                <input
                  type="email"
                  required
                  value={firmForm.email}
                  onChange={(e) => setFirmForm({ ...firmForm, email: e.target.value })}
                  placeholder="partner@cafirm.in"
                  className="w-full px-3 py-2 border border-[var(--cb-input-border)] rounded-lg bg-[var(--cb-input-bg)] text-[var(--cb-input-text)] text-xs"
                />
              </div>
              <div>
                <label className="block font-semibold text-[var(--cb-text)] mb-1">Password (min 8 chars) *</label>
                <input
                  type="password"
                  required
                  value={firmForm.password}
                  onChange={(e) => setFirmForm({ ...firmForm, password: e.target.value })}
                  placeholder="Create strong password"
                  className="w-full px-3 py-2 border border-[var(--cb-input-border)] rounded-lg bg-[var(--cb-input-bg)] text-[var(--cb-input-text)] text-xs"
                />
              </div>
              <button
                type="submit"
                disabled={panelBusy}
                className="w-full py-2.5 rounded-lg bg-[#081B33] dark:bg-white hover:bg-[#17375B] dark:hover:bg-[#EAE6DC] text-white dark:text-[#09090B] font-bold inline-flex items-center justify-center gap-1.5 cursor-pointer disabled:opacity-60"
              >
                <Building2 className="w-3.5 h-3.5" />
                <span>{panelBusy ? 'Creating Firm Workspace...' : 'Create CA Firm & Enter Workspace'}</span>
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
          <BackendAuthModal
            isOpen={showAuthModal}
            onClose={() => setShowAuthModal(false)}
            onAuthenticated={() => navigate(pendingTargetRoute || '/dashboard')}
          />
          <GuidedDemoDrawer />
        </>
      )}
    </div>
  )
}
