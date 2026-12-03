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
    gradient: 'from-[#2563EB] to-[#6155F5] dark:from-[#8B5CF6] dark:to-[#D8A47F]',
  },
  {
    step: '02',
    title: 'UNDERSTAND',
    summary: 'Spot missing docs & TDS mismatches.',
    icon: Search,
    gradient: 'from-[#6155F5] to-[#0D9488] dark:from-[#A78BFA] dark:to-[#7C3AED]',
  },
  {
    step: '03',
    title: 'PREPARE',
    summary: 'Verify tax & finish draft schedules.',
    icon: FileCheck2,
    gradient: 'from-[#0D9488] to-[#10B981] dark:from-[#D8A47F] dark:to-[#8B5CF6]',
  },
  {
    step: '04',
    title: 'ADVISE',
    summary: 'Share clear year-round insights.',
    icon: TrendingUp,
    gradient: 'from-[#10B981] to-[#5EEAD4] dark:from-[#C4B5FD] dark:to-[#E2B485]',
  },
]

const CLIENT_SEGMENTS = [
  {
    caseKey: '01_salary',
    label: 'Salaried individuals',
    icon: UserCheck,
    tag: 'ITR-1 Draft',
    accent:
      'text-[#5EEAD4] border-[#5EEAD4]/30 bg-[#5EEAD4]/10 dark:text-[#C4B5FD] dark:border-[#A78BFA]/35 dark:bg-[#8B5CF6]/15',
  },
  {
    caseKey: '02_shopkeeper',
    label: 'Business owners',
    icon: Landmark,
    tag: 'Proprietorship',
    accent:
      'text-blue-200 border-blue-400/30 bg-blue-500/10 dark:text-[#E6C29F] dark:border-[#D8A47F]/35 dark:bg-[#D8A47F]/15',
  },
  {
    caseKey: '03_company',
    label: 'Companies',
    icon: Building2,
    tag: 'Preview',
    accent: 'text-amber-200 border-amber-400/35 bg-amber-500/15 dark:text-[#FCD34D] dark:border-[#D8A47F]/40 dark:bg-[#D8A47F]/15',
  },
  {
    caseKey: '04_student',
    label: 'Freelancers',
    icon: Briefcase,
    tag: 'Professionals',
    accent: 'text-indigo-200 border-indigo-400/30 bg-indigo-500/10 dark:text-[#DDD6FE] dark:border-[#C4B5FD]/35 dark:bg-[#7C3AED]/15',
  },
]

const VISION_TIERS = [
  {
    tier: 'SILVER',
    badge: 'Current Prototype',
    subtitle: 'Annual Financial Eye-Opener.',
    surface:
      'bg-gradient-to-b from-[#EDF4FF] to-[#FFFFFF] border-[#CBD5E1] text-[#081B33] dark:from-[#231920] dark:to-[#171115] dark:border-[#4A3642] dark:text-[#FAF5F0] dark:shadow-[inset_0_1px_0_rgba(248,232,214,0.14)]',
    badgeClass:
      'bg-emerald-100 text-emerald-900 border-emerald-300 dark:bg-[#8B5CF6]/20 dark:text-[#DDD6FE] dark:border-[#A78BFA]/40',
    iconClass: 'text-[#0D9488] dark:text-[#C4B5FD]',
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
      'bg-gradient-to-b from-[#FFFDF7] via-[#FAF3DF] to-[#F6E8C6] border-[#DFC070] text-[#1E1605] dark:from-[#2C1E19] dark:via-[#211613] dark:to-[#16100E] dark:border-[#D8A47F]/45 dark:text-[#F7E7D4] dark:shadow-[inset_0_1px_0_rgba(248,232,214,0.16)]',
    badgeClass:
      'bg-[#F5E6B8] text-[#784F09] border-[#D8B458] dark:bg-[#D8A47F]/20 dark:text-[#F0C9A4] dark:border-[#D8A47F]/45',
    iconClass: 'text-[#B45309] dark:text-[#E6C29F]',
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
      'bg-gradient-to-br from-[#0F173A] via-[#1C2359] to-[#3B339B] border-[#818CF8]/45 text-white dark:from-[#291B33] dark:via-[#1F1524] dark:to-[#140E13] dark:border-[#A78BFA]/40 dark:shadow-[inset_0_1px_0_rgba(221,214,254,0.20)]',
    badgeClass: 'bg-white/15 text-[#E0E7FF] border-white/25 dark:bg-[#A78BFA]/20 dark:text-[#EDE9FE] dark:border-[#C4B5FD]/40',
    iconClass: 'text-[#5EEAD4] dark:text-[#C4B5FD]',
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

const AMBIENT_BUBBLES = [
  { id: 'b1', top: '12%', left: '6%', size: 54, dur: '13s', delay: '0s', op: 0.44, tone: 'violet', mobile: true },
  { id: 'b2', top: '24%', left: '42%', size: 28, dur: '10.5s', delay: '-2.5s', op: 0.36, tone: 'bronze', mobile: false },
  { id: 'b3', top: '66%', left: '14%', size: 68, dur: '15s', delay: '-4s', op: 0.34, tone: 'bronze', mobile: true },
  { id: 'b4', top: '16%', left: '84%', size: 46, dur: '12s', delay: '-1.5s', op: 0.42, tone: 'violet', mobile: true },
  { id: 'b5', top: '76%', left: '78%', size: 58, dur: '14.5s', delay: '-6s', op: 0.38, tone: 'violet', mobile: false },
  { id: 'b6', top: '52%', left: '53%', size: 22, dur: '9.5s', delay: '-3s', op: 0.32, tone: 'bronze', mobile: true },
  { id: 'b7', top: '82%', left: '34%', size: 34, dur: '11.5s', delay: '-5s', op: 0.35, tone: 'violet', mobile: false },
  { id: 'b8', top: '38%', left: '91%', size: 26, dur: '10s', delay: '-2s', op: 0.34, tone: 'bronze', mobile: true },
]

const AMBIENT_STARS = [
  { id: 's1', top: '14%', left: '16%', size: 3, dur: '4.6s', delay: '0.2s', cross: true },
  { id: 's2', top: '22%', left: '29%', size: 2, dur: '5.8s', delay: '-1.2s', cross: false },
  { id: 's3', top: '11%', left: '63%', size: 3.5, dur: '5.2s', delay: '-2.4s', cross: true },
  { id: 's4', top: '31%', left: '74%', size: 2, dur: '6.4s', delay: '-0.8s', cross: false },
  { id: 's5', top: '44%', left: '9%', size: 2.5, dur: '5.1s', delay: '-3.1s', cross: false },
  { id: 's6', top: '57%', left: '25%', size: 3, dur: '4.9s', delay: '-1.7s', cross: true },
  { id: 's7', top: '69%', left: '48%', size: 2, dur: '6.8s', delay: '-2.9s', cross: false },
  { id: 's8', top: '35%', left: '54%', size: 2.5, dur: '5.5s', delay: '-0.4s', cross: false },
  { id: 's9', top: '20%', left: '92%', size: 3, dur: '4.8s', delay: '-1.9s', cross: true },
  { id: 's10', top: '79%', left: '89%', size: 2.5, dur: '6.1s', delay: '-3.6s', cross: false },
  { id: 's11', top: '86%', left: '19%', size: 2, dur: '5.9s', delay: '-2.1s', cross: false },
  { id: 's12', top: '63%', left: '68%', size: 3.5, dur: '5.3s', delay: '-1.1s', cross: true },
]

/**
 * Subtle GPU-composited 3D translucent water-bubble spheres & moving micro-stars.
 * Strictly pointer-events-none inside overflow-hidden containers so layout/scroll never shifts.
 */
function AmbientDepthField({ isDark, variant = 'hero' }) {
  const showAllBubbles = variant !== 'cta'
  return (
    <div aria-hidden="true" className="pointer-events-none select-none absolute inset-0 overflow-hidden">
      {(showAllBubbles ? AMBIENT_BUBBLES : AMBIENT_BUBBLES.slice(0, 5)).map((b) => {
        const darkBg =
          b.tone === 'violet'
            ? 'radial-gradient(circle at 30% 28%, rgba(245, 240, 255, 0.36) 0%, rgba(167, 139, 250, 0.20) 36%, rgba(124, 58, 237, 0.06) 70%, transparent 100%)'
            : 'radial-gradient(circle at 30% 28%, rgba(255, 245, 232, 0.34) 0%, rgba(216, 164, 127, 0.20) 36%, rgba(130, 82, 54, 0.06) 72%, transparent 100%)'
        const lightBg =
          variant === 'hero'
            ? 'radial-gradient(circle at 30% 28%, rgba(255, 255, 255, 0.85) 0%, rgba(147, 197, 253, 0.22) 45%, rgba(99, 102, 241, 0.05) 75%, transparent 100%)'
            : 'radial-gradient(circle at 30% 28%, rgba(255, 255, 255, 0.30) 0%, rgba(94, 234, 212, 0.14) 48%, transparent 80%)'

        const borderRing = isDark
          ? b.tone === 'violet'
            ? '1px solid rgba(221, 214, 254, 0.24)'
            : '1px solid rgba(230, 194, 159, 0.24)'
          : variant === 'hero'
            ? '1px solid rgba(148, 163, 184, 0.26)'
            : '1px solid rgba(255, 255, 255, 0.22)'

        const sphereShadow = isDark
          ? 'inset -4px -6px 12px rgba(10, 6, 8, 0.45), inset 2px 3px 6px rgba(255, 250, 245, 0.22), 0 8px 22px rgba(14, 10, 12, 0.28)'
          : 'inset -3px -5px 10px rgba(37, 99, 235, 0.08), inset 2px 3px 6px rgba(255, 255, 255, 0.72), 0 6px 16px rgba(16, 36, 62, 0.06)'

        return (
          <span
            key={b.id}
            className={`cb-ambient-bubble absolute rounded-full ${b.mobile ? '' : 'hidden sm:block'}`}
            style={{
              top: b.top,
              left: b.left,
              width: `${b.size}px`,
              height: `${b.size}px`,
              background: isDark ? darkBg : lightBg,
              border: borderRing,
              boxShadow: sphereShadow,
              '--dur': b.dur,
              '--delay': b.delay,
              '--b-opacity': isDark ? b.op : variant === 'hero' ? b.op * 0.95 : b.op * 0.65,
            }}
          />
        )
      })}

      {AMBIENT_STARS.map((s) => {
        const starColor = isDark
          ? s.cross
            ? '#DDD6FE'
            : '#E6C29F'
          : variant === 'hero'
            ? '#6155F5'
            : '#A5F3FC'
        return (
          <span
            key={s.id}
            className="cb-ambient-star absolute rounded-full"
            style={{
              top: s.top,
              left: s.left,
              width: `${s.size}px`,
              height: `${s.size}px`,
              backgroundColor: starColor,
              boxShadow: isDark
                ? `0 0 ${s.cross ? 8 : 5}px ${starColor}`
                : `0 0 6px ${starColor}66`,
              '--dur': s.dur,
              '--delay': s.delay,
            }}
          />
        )
      })}
    </div>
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

  const handleOpenDemo = async (caseKey = null) => {
    setMobileMenuOpen(false)
    if (caseKey) {
      try {
        window.sessionStorage.setItem('ca_bharat_demo_case_key', caseKey)
      } catch {
        // ignore
      }
    }
    if (appContext?.bootstrapInvestorDemo) {
      await appContext.bootstrapInvestorDemo(caseKey || null).catch(() => null)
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
    <div className="min-h-screen bg-[#F5F8FF] dark:bg-[#0E0A0C] text-[#10243E] dark:text-[#FAF5F0] font-sans flex flex-col justify-between antialiased">
      {/* FLOATING FROSTED GLASS NAVIGATION BAR */}
      <header className="sticky top-0 z-30 border-b border-white/60 dark:border-[#382831] bg-white/70 dark:bg-[#0E0A0C]/80 backdrop-blur-xl backdrop-saturate-150 shadow-[0_6px_30px_rgba(15,23,42,0.06)] dark:shadow-[0_6px_30px_rgba(8,4,6,0.55)]">
        <div className="max-w-[1620px] mx-auto px-4 sm:px-8 lg:px-10 xl:px-14 h-[64px] sm:h-[68px] flex items-center justify-between gap-3 sm:gap-4">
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
            className="hidden lg:flex items-center gap-1 p-1 rounded-full bg-slate-100/80 dark:bg-[#1E151B]/90 border border-slate-200/80 dark:border-[#3D2B36] shadow-2xs"
          >
            {NAV_LINKS.map((link) => (
              <a
                key={link.id}
                href={`#${link.id}`}
                onClick={(e) => {
                  e.preventDefault()
                  scrollToSection(link.id)
                }}
                className="px-4 py-1.5 rounded-full text-xs font-semibold text-[#334155] dark:text-[#E6DBD5] hover:text-[#10243E] dark:hover:text-[#FAF5F0] hover:bg-white dark:hover:bg-[#31212B] hover:shadow-2xs transition-all whitespace-nowrap"
              >
                {link.label}
              </a>
            ))}
          </nav>

          {/* Right Theme, Auth & Demo Actions */}
          <div className="hidden lg:flex items-center gap-2.5 shrink-0">
            <ThemeSwitcher variant="segmented" size="xs" testId="landing-theme-switcher" />
            {authSession?.access_token ? (
              <button
                type="button"
                onClick={() => handleExploreWorkspace('/dashboard')}
                className="px-4 py-2 text-xs font-semibold rounded-full border border-slate-200 dark:border-[#4D3744] bg-white/90 dark:bg-[#22171E] hover:bg-slate-50 dark:hover:bg-[#302029] text-[#10243E] dark:text-[#FAF5F0] transition-colors cursor-pointer"
              >
                Open Workspace
              </button>
            ) : (
              <button
                type="button"
                data-testid="landing-signin-btn"
                onClick={() => {
                  setPanelError(null)
                  setPanelTab('SIGN_IN')
                  setShowSignInModal(true)
                }}
                className="px-4 py-2 text-xs font-semibold rounded-full border border-slate-200/90 dark:border-[#4D3744] bg-white/90 dark:bg-[#22171E] hover:bg-white dark:hover:bg-[#302029] text-[#10243E] dark:text-[#FAF5F0] transition-colors cursor-pointer shadow-2xs"
              >
                Sign In
              </button>
            )}
            <button
              type="button"
              data-testid="landing-explore-demo-btn"
              onClick={async () => {
                setMobileMenuOpen(false)
                await appContext?.bootstrapInvestorDemo?.(null).catch(() => null)
                navigate('/firm-clients?tab=CLIENTS')
              }}
              className="px-4 py-2 text-xs font-bold rounded-full bg-gradient-to-r from-[#2563EB] to-[#6155F5] dark:from-[#7C3AED] dark:via-[#8B5CF6] dark:to-[#B87D56] hover:opacity-95 text-white transition-all inline-flex items-center gap-1.5 shadow-md shadow-blue-600/20 dark:shadow-violet-950/50 hover:-translate-y-0.5 cursor-pointer"
            >
              <PlayCircle className="w-3.5 h-3.5 text-[#5EEAD4] dark:text-[#F0C9A4]" />
              <span>Explore Demo</span>
            </button>
          </div>

          {/* Mobile/Tablet Controls & Hamburger Toggle */}
          <div className="flex lg:hidden items-center gap-2 shrink-0">
            <ThemeSwitcher variant="dropdown" size="xs" testId="landing-theme-switcher-mobile" />
            <button
              type="button"
              onClick={() => setMobileMenuOpen((prev) => !prev)}
              className="p-2 rounded-lg text-[#10243E] dark:text-[#FAF5F0] hover:bg-[#EDF4FF] dark:hover:bg-[#261A21] border border-[#E2E8F0] dark:border-[#44313C] cursor-pointer"
              aria-label={mobileMenuOpen ? 'Close navigation menu' : 'Open navigation menu'}
              aria-expanded={mobileMenuOpen}
            >
              {mobileMenuOpen ? <X className="w-5 h-5" /> : <Menu className="w-5 h-5" />}
            </button>
          </div>
        </div>

        {/* Mobile/Tablet Drawer */}
        {mobileMenuOpen && (
          <div className="lg:hidden border-t border-[#E2E8F0] dark:border-[#382831] bg-white/95 dark:bg-[#140E12]/95 backdrop-blur-xl px-4 py-4 space-y-3 shadow-xl">
            <nav aria-label="Mobile navigation" className="flex flex-col gap-1">
              {NAV_LINKS.map((link) => (
                <a
                  key={link.id}
                  href={`#${link.id}`}
                  onClick={(e) => {
                    e.preventDefault()
                    scrollToSection(link.id)
                  }}
                  className="px-3.5 py-2.5 rounded-xl text-sm font-semibold text-[#10243E] dark:text-[#E6DBD5] hover:bg-[#EDF4FF] dark:hover:bg-[#261A21] hover:text-[#2563EB] dark:hover:text-[#C4B5FD]"
                >
                  {link.label}
                </a>
              ))}
            </nav>
            <div className="pt-2.5 border-t border-[#E2E8F0] dark:border-[#382831] space-y-2.5">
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
                    className="flex-1 py-3 rounded-xl border border-[#CBD5E1] dark:border-[#4D3744] bg-white dark:bg-[#22171E] text-[#10243E] dark:text-[#FAF5F0] text-xs font-bold cursor-pointer"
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
                    className="flex-1 py-3 rounded-xl border border-[#CBD5E1] dark:border-[#4D3744] bg-white dark:bg-[#22171E] text-[#10243E] dark:text-[#FAF5F0] text-xs font-bold cursor-pointer"
                  >
                    Sign In
                  </button>
                )}
                <button
                  type="button"
                  onClick={async () => {
                    setMobileMenuOpen(false)
                    await appContext?.bootstrapInvestorDemo?.(null).catch(() => null)
                    navigate('/firm-clients?tab=CLIENTS')
                  }}
                  className="flex-1 py-3 rounded-xl bg-gradient-to-r from-[#2563EB] to-[#6155F5] dark:from-[#7C3AED] dark:to-[#B87D56] text-white text-xs font-bold cursor-pointer"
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
          className="scroll-mt-16 bg-gradient-to-br from-[#F5F8FF] via-[#EDF4FF] to-[#E6FAF5] text-[#10243E] dark:from-[#0E0A0C] dark:via-[#1B1218] dark:to-[#241628] dark:text-[#FAF5F0] relative overflow-hidden"
        >
          {/* Radial fintech atmospheric illumination */}
          <div
            aria-hidden="true"
            className="pointer-events-none absolute inset-0"
            style={{
              backgroundImage: isDark
                ? 'radial-gradient(circle at 18% 20%, rgba(216, 164, 127, 0.14), transparent 46%), radial-gradient(circle at 82% 24%, rgba(139, 92, 246, 0.22), transparent 50%), radial-gradient(circle at 58% 85%, rgba(167, 139, 250, 0.14), transparent 46%)'
                : 'radial-gradient(circle at 18% 20%, rgba(37, 99, 235, 0.14), transparent 48%), radial-gradient(circle at 82% 28%, rgba(97, 85, 245, 0.12), transparent 46%), radial-gradient(circle at 65% 82%, rgba(13, 148, 136, 0.14), transparent 48%)',
            }}
          />
          <AmbientDepthField isDark={isDark} variant="hero" />

          <div className="relative max-w-[1620px] mx-auto px-4 sm:px-8 lg:px-10 xl:px-14 pt-8 pb-12 sm:py-16 lg:py-20">
            <div className="grid grid-cols-1 lg:grid-cols-12 gap-8 lg:gap-10 items-center">
              {/* Left Copy Column — Dominant Hero Typography */}
              <div className="lg:col-span-7 space-y-5 sm:space-y-6 text-center lg:text-left">
                <div className="inline-flex items-center gap-2 px-3.5 py-1.5 rounded-full bg-white/90 border border-blue-200 text-[#2563EB] shadow-2xs dark:bg-[#22171E] dark:border-[#4A3542] dark:text-[#E6DBD5] dark:shadow-[inset_0_1px_0_rgba(248,232,214,0.12)] text-xs font-semibold">
                  <Sparkles className="w-3.5 h-3.5 text-[#0D9488] dark:text-[#D8A47F]" />
                  <span>Built for India&apos;s Chartered Accountants</span>
                </div>

                <h1 className="text-[2.2rem] sm:text-[3.5rem] lg:text-[3.85rem] xl:text-[4.55rem] 2xl:text-[5rem] font-extrabold font-hero-display leading-[1.01] tracking-[-0.04em] text-[#10243E] dark:text-[#FAF5F0]">
                  <span className="block font-extrabold text-[#10243E] dark:text-[#FAF5F0]">Your expertise.</span>
                  <span className="block font-extrabold text-[#10243E] dark:text-[#FAF5F0]">Our intelligence.</span>
                  <span className="block mt-1.5 font-extrabold bg-gradient-to-r from-[#2563EB] via-[#6155F5] to-[#059669] dark:from-[#F7E7D4] dark:via-[#C4B5FD] dark:to-[#D8A47F] bg-clip-text text-transparent">
                    Unlimited possibilities.
                  </span>
                </h1>

                <p className="text-[15px] sm:text-xl text-[#475569] dark:text-[#E6DBD5] leading-relaxed max-w-xl mx-auto lg:mx-0 font-medium">
                  Tax preparation, review, and client insights in one intelligent workspace.
                </p>

                <div className="flex flex-col sm:flex-row flex-wrap items-stretch sm:items-center justify-center lg:justify-start gap-3 pt-1">
                  <button
                    type="button"
                    data-testid="hero-explore-workspace-btn"
                    onClick={() => handleExploreWorkspace('/dashboard')}
                    className="w-full sm:w-auto justify-center px-7 py-3.5 sm:py-4 rounded-xl bg-gradient-to-r from-[#2563EB] to-[#6155F5] dark:from-[#7C3AED] dark:via-[#8B5CF6] dark:to-[#B87D56] hover:opacity-95 text-white text-[15px] font-bold inline-flex items-center gap-2.5 shadow-lg shadow-blue-600/20 dark:shadow-violet-950/60 cursor-pointer hover:-translate-y-0.5 transition-all"
                  >
                    <span>Explore CA Bharat AI</span>
                    <ArrowRight className="w-4 h-4 text-[#5EEAD4] dark:text-[#F5DEC6]" />
                  </button>

                  <button
                    type="button"
                    data-testid="hero-experience-demo-btn"
                    onClick={() => handleOpenDemo()}
                    className="w-full sm:w-auto justify-center px-7 py-3.5 sm:py-4 rounded-xl bg-white/95 hover:bg-white border border-[#CBD5E1] text-[#10243E] shadow-xs dark:bg-[#22171E] dark:hover:bg-[#2E1F29] dark:border-[#4D3744] dark:text-[#FAF5F0] dark:shadow-[inset_0_1px_0_rgba(248,232,214,0.12)] text-[15px] font-bold inline-flex items-center gap-2.5 cursor-pointer hover:-translate-y-0.5 transition-all"
                  >
                    <PlayCircle className="w-4 h-4 text-[#2563EB] dark:text-[#C4B5FD]" />
                    <span>Experience a Demo</span>
                  </button>
                </div>

                <p className="text-xs font-semibold tracking-wide text-[#64748B] dark:text-[#B5A39D] pt-0.5">
                  AI assists · Rules calculate · CA decides
                </p>
              </div>

              {/* Right Visual Composition Column — Compact Focused Preview */}
              <div className="lg:col-span-5 relative">
                <div className="relative mx-auto lg:ml-auto lg:mr-0 w-full max-w-[440px] xl:max-w-[475px] pt-2 sm:pt-4 pb-2 sm:pb-5 sm:px-3">
                  {/* Subtle connecting lines behind cards (desktop/tablet) */}
                  <svg
                    aria-hidden="true"
                    viewBox="0 0 640 420"
                    className="hidden sm:block pointer-events-none absolute inset-0 w-full h-full opacity-50 dark:opacity-45"
                  >
                    <path
                      d="M 80 55 C 150 55, 165 115, 220 125"
                      fill="none"
                      stroke={isDark ? '#D8A47F' : '#0D9488'}
                      strokeWidth="1.5"
                      strokeDasharray="4 4"
                    />
                    <path
                      d="M 150 355 C 235 355, 280 305, 350 295"
                      fill="none"
                      stroke={isDark ? '#C4B5FD' : '#2563EB'}
                      strokeWidth="1.5"
                      strokeDasharray="4 4"
                    />
                  </svg>

                  {/* Top-Left Floating Document Card */}
                  <div className="sm:absolute sm:-top-1 sm:left-0 z-20 mb-2.5 sm:mb-0 rounded-xl bg-white/95 border border-[#CBD5E1] text-[#10243E] dark:bg-[#22171E]/95 dark:border-[#4E3845] dark:text-[#FAF5F0] dark:shadow-[inset_0_1px_0_rgba(248,232,214,0.14)] backdrop-blur-md px-3 py-2 shadow-lg cb-float w-full sm:w-auto sm:max-w-[270px]">
                    <div className="flex items-center gap-2">
                      <div className="w-7 h-7 rounded-lg bg-[#EDF4FF] border border-blue-200 text-[#0D9488] dark:bg-[#2F202A] dark:border-[#573F4D] dark:text-[#D8A47F] flex items-center justify-center shrink-0">
                        <FileText className="w-3.5 h-3.5" />
                      </div>
                      <div className="min-w-0">
                        <p className="text-[10px] font-bold uppercase tracking-wider text-[#0D9488] dark:text-[#D8A47F]">
                          Documents Organized
                        </p>
                        <p className="text-[11px] font-semibold text-[#10243E] dark:text-[#FAF5F0] truncate">
                          Form 16 · 26AS · AIS/TIS · ₹9,60,000
                        </p>
                      </div>
                    </div>
                  </div>

                  {/* Center Main Frosted Composition Card (Compact ITR-1 + Regime Chart) */}
                  <div className="relative z-10 rounded-2xl bg-white dark:bg-[#1E151B] text-[#081B33] dark:text-[#FAF5F0] border border-blue-200/85 dark:border-[#4A3542] shadow-xl dark:shadow-[inset_0_1px_0_rgba(248,232,214,0.14),0_18px_42px_rgba(8,4,6,0.75)] overflow-hidden sm:mt-6">
                    <div className="px-3.5 py-2 bg-[#10243E] dark:bg-[#140E12] text-white flex items-center justify-between gap-2 text-[11px] border-b border-transparent dark:border-[#382831]">
                      <div className="flex items-center gap-2 min-w-0">
                        <span className="px-1.5 py-0.5 rounded bg-[#2563EB] dark:bg-[#8B5CF6] text-white font-bold text-[9.5px] shrink-0">
                          ITR-1
                        </span>
                        <span className="font-semibold truncate">
                          Rahul Sharma · AY 2026-27
                        </span>
                      </div>
                      <span className="px-1.5 py-0.5 rounded bg-amber-500/20 text-amber-200 dark:bg-[#D8A47F]/20 dark:text-[#F0C9A4] border border-amber-400/35 dark:border-[#D8A47F]/40 text-[9.5px] font-semibold whitespace-nowrap shrink-0">
                        Draft Preview
                      </span>
                    </div>

                    <div className="p-2 sm:p-3 space-y-2 bg-[#EDF4FF]/65 dark:bg-[#171115]">
                      <img
                        src="/previews/v2-studio-kpi-crop.png"
                        alt="Actual preparation studio readiness cards for synthetic ITR-1 case Rahul Sharma AY 2026-27"
                        width={746}
                        height={106}
                        className="cb-preserve-light w-full h-auto rounded-lg border border-[#E2E8F0] dark:border-[#4A3542] bg-white shadow-2xs"
                      />
                      <img
                        src="/previews/v2-recon-chart-crop.png"
                        alt="Side-by-side Old vs New Tax Regime comparison chart for synthetic ITR-1 case"
                        width={746}
                        height={259}
                        className="cb-preserve-light w-full h-auto rounded-lg border border-[#E2E8F0] dark:border-[#4A3542] bg-white shadow-2xs"
                      />
                    </div>
                  </div>

                  {/* Bottom Floating Financial Review Indicator */}
                  <div className="sm:absolute sm:-bottom-2 sm:left-2 z-20 mt-2.5 sm:mt-0 rounded-xl bg-white/95 border border-emerald-200 text-[#10243E] dark:bg-[#22171E]/95 dark:border-[#4E3845] dark:text-[#FAF5F0] dark:shadow-[inset_0_1px_0_rgba(248,232,214,0.14)] backdrop-blur-md px-3 py-2 shadow-lg cb-float-delayed flex sm:inline-flex items-center gap-2 w-full sm:w-auto">
                    <div className="w-6 h-6 rounded-lg bg-emerald-50 border border-emerald-200 text-[#059669] dark:bg-[#2F202A] dark:border-[#573F4D] dark:text-[#C4B5FD] flex items-center justify-center shrink-0">
                      <CheckCircle2 className="w-3.5 h-3.5" />
                    </div>
                    <div className="min-w-0">
                      <p className="text-[9.5px] font-bold uppercase tracking-wider text-[#059669] dark:text-[#C4B5FD]">
                        Financial Review Match
                      </p>
                      <p className="text-[11px] font-semibold text-[#10243E] dark:text-[#FAF5F0] truncate">
                        TDS Reconciled · ₹48,000 Credit
                      </p>
                    </div>
                  </div>

                  {/* Bottom-Right Floating Annual Insights Mini Card */}
                  <div className="cb-preserve-light hidden sm:block sm:absolute sm:-bottom-3 sm:right-0 z-20 w-32 xl:w-36 rounded-xl bg-white border border-indigo-200 dark:border-[#4E3845] p-1.5 shadow-xl cb-float">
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
        <section id="what-we-do" className="scroll-mt-16 py-12 sm:py-18 bg-[#EDF4FF] dark:bg-[#140E12] dark:border-y dark:border-[#382831]">
          <div className="max-w-[1620px] mx-auto px-4 sm:px-8 lg:px-10 xl:px-14 space-y-6 sm:space-y-8">
            <div className="space-y-2 max-w-2xl">
              <span className="text-xs font-bold uppercase tracking-wider text-[#2563EB] dark:text-[#D8A47F]">
                What We Do
              </span>
              <h2 className="text-2xl sm:text-4xl font-extrabold text-[#10243E] dark:text-[#FAF5F0] font-display tracking-tight">
                Less paperwork. More possibilities.
              </h2>
            </div>

            {/* 4 Colorful Asymmetric Bento Feature Blocks with Interactive 3D Hover */}
            <div className="grid grid-cols-1 md:grid-cols-12 gap-4 sm:gap-5 [perspective:1200px]">
              {/* 1. Document Intelligence (Midnight Navy -> Electric Blue Light | Espresso Plum & Violet Dark) */}
              <Card3D className="md:col-span-7 rounded-2xl bg-gradient-to-br from-[#081B33] via-[#102E5C] to-[#2563EB] dark:from-[#261821] dark:via-[#1E141B] dark:to-[#170F16] dark:border dark:border-[#4D3744] dark:shadow-[inset_0_1px_0_rgba(248,232,214,0.14)] text-white p-5 sm:p-7 flex flex-col justify-between gap-5 shadow-md hover:shadow-2xl hover:shadow-blue-900/25 dark:hover:shadow-violet-950/60">
                <div className="flex items-start justify-between gap-4">
                  <div className="space-y-2 max-w-lg">
                    <div className="w-10 h-10 rounded-xl bg-white/15 dark:bg-[#8B5CF6]/20 dark:text-[#DDD6FE] border border-white/20 dark:border-[#A78BFA]/45 flex items-center justify-center text-[#5EEAD4]">
                      <FolderOpen className="w-5 h-5" />
                    </div>
                    <h3 className="text-xl font-bold font-display text-white">Document Intelligence</h3>
                    <p className="text-sm text-blue-100 dark:text-[#E6DBD5]">
                      Turn salary slips, bank statements, and invoices into structured figures.
                    </p>
                  </div>
                </div>
                <div className="cb-preserve-light rounded-xl bg-white/95 p-2 border border-white/25 dark:border-[#4A3542] shadow-sm">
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

              {/* 2. Financial Review (Royal Indigo Light | Warm Roasted Cocoa & Amethyst Violet Dark) */}
              <Card3D className="md:col-span-5 rounded-2xl bg-gradient-to-br from-[#4338CA] to-[#6155F5] dark:from-[#2B1B32] dark:via-[#221627] dark:to-[#191118] dark:border dark:border-[#573B59] dark:shadow-[inset_0_1px_0_rgba(221,214,254,0.15)] text-white p-5 sm:p-7 flex flex-col justify-between gap-5 shadow-md hover:shadow-2xl hover:shadow-indigo-900/30 dark:hover:shadow-violet-950/65">
                <div className="space-y-2">
                  <div className="w-10 h-10 rounded-xl bg-white/15 dark:bg-[#A78BFA]/20 border border-white/20 dark:border-[#C4B5FD]/40 flex items-center justify-center text-[#5EEAD4] dark:text-[#C4B5FD]">
                    <Scale className="w-5 h-5" />
                  </div>
                  <h3 className="text-xl font-bold font-display text-white">Financial Review</h3>
                  <p className="text-sm text-indigo-100 dark:text-[#E6DBD5]">
                    Spot missing documents, duplicates, and TDS mismatches early.
                  </p>
                </div>

                {/* Clean visual discrepancy comparison widget */}
                <div className="rounded-xl bg-[#081B33]/55 dark:bg-[#120C10] border border-white/15 dark:border-[#44313C] p-3.5 sm:p-4 space-y-2.5 text-xs">
                  <div className="flex items-center justify-between text-indigo-100 dark:text-[#FAF5F0]">
                    <span>Salary Credit Check</span>
                    <span className="px-2 py-0.5 rounded-full bg-[#10B981]/25 dark:bg-[#D8A47F]/20 text-[#5EEAD4] dark:text-[#F0C9A4] font-bold text-[10px]">
                      Resolved
                    </span>
                  </div>
                  <div className="grid grid-cols-3 gap-2 pt-1 font-mono text-[11px]">
                    <div className="rounded-lg bg-white/10 dark:bg-[#1E151B] p-2">
                      <span className="text-indigo-200 dark:text-[#B5A39D] block text-[10px]">Form 16</span>
                      <strong className="text-white">₹48,000</strong>
                    </div>
                    <div className="rounded-lg bg-white/10 dark:bg-[#1E151B] p-2">
                      <span className="text-indigo-200 dark:text-[#B5A39D] block text-[10px]">Initial 26AS</span>
                      <strong className="text-amber-200 dark:text-[#FCD34D]">₹46,000</strong>
                    </div>
                    <div className="rounded-lg bg-[#10B981]/25 dark:bg-[#8B5CF6]/20 border border-[#5EEAD4]/35 dark:border-[#A78BFA]/45 p-2">
                      <span className="text-[#5EEAD4] dark:text-[#DDD6FE] block text-[10px]">Verified</span>
                      <strong className="text-white">₹48,000</strong>
                    </div>
                  </div>
                </div>
              </Card3D>

              {/* 3. Tax Preparation (Crisp Ice/White Light, Velvet Cocoa Plum Dark) */}
              <Card3D className="md:col-span-5 rounded-2xl bg-white border border-blue-200/80 text-[#10243E] dark:bg-[#1E151B] dark:border-[#4A3542] dark:text-[#FAF5F0] dark:shadow-[inset_0_1px_0_rgba(248,232,214,0.12)] p-5 sm:p-7 flex flex-col justify-between gap-4 shadow-sm hover:shadow-2xl hover:shadow-blue-900/15 dark:hover:shadow-violet-950/60">
                <div className="space-y-2">
                  <div className="w-10 h-10 rounded-xl bg-[#EDF4FF] border border-blue-200 text-[#2563EB] dark:bg-[#2F202A] dark:border-[#573F4D] dark:text-[#C4B5FD] flex items-center justify-center">
                    <FileCheck2 className="w-5 h-5" />
                  </div>
                  <h3 className="text-xl font-bold text-[#10243E] dark:text-[#FAF5F0] font-display">Tax Preparation</h3>
                  <p className="text-sm text-[#64748B] dark:text-[#E6DBD5]">
                    Compare tax regimes and finish CA-reviewed schedules faster.
                  </p>
                </div>
                <div className="rounded-xl bg-[#EDF4FF]/80 dark:bg-[#140E12] p-2 border border-blue-100 dark:border-[#382831]">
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

              {/* 4. Financial Insights (Emerald -> Mint Teal Light | Warm Caramel-Chocolate Espresso Dark) */}
              <Card3D className="md:col-span-7 rounded-2xl bg-gradient-to-br from-[#065F46] via-[#0D9488] to-[#10B981] dark:from-[#291C16] dark:via-[#211515] dark:to-[#181016] dark:border dark:border-[#5C4134] dark:shadow-[inset_0_1px_0_rgba(248,232,214,0.14)] text-white p-5 sm:p-7 flex flex-col justify-between gap-5 shadow-md hover:shadow-2xl hover:shadow-emerald-950/25 dark:hover:shadow-black/80">
                <div className="space-y-2 max-w-lg">
                  <div className="w-10 h-10 rounded-xl bg-white/15 dark:bg-[#D8A47F]/20 border border-white/25 dark:border-[#D8A47F]/45 flex items-center justify-center text-[#5EEAD4] dark:text-[#E6C29F]">
                    <TrendingUp className="w-5 h-5" />
                  </div>
                  <h3 className="text-xl font-bold font-display text-white">Financial Insights</h3>
                  <p className="text-sm text-emerald-50 dark:text-[#E6DBD5]">
                    Turn annual tax records into clear client financial snapshots.
                  </p>
                </div>
                <div className="cb-preserve-light rounded-xl bg-white/95 p-2 border border-white/25 dark:border-[#4A3542] shadow-sm">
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
        <section id="solutions" className="scroll-mt-16 py-12 sm:py-18 bg-[#F5F8FF] dark:bg-[#0E0A0C]">
          <div className="max-w-[1620px] mx-auto px-4 sm:px-8 lg:px-10 xl:px-14 space-y-6 sm:space-y-8">
            <div className="space-y-2 max-w-2xl">
              <span className="text-xs font-bold uppercase tracking-wider text-[#6155F5] dark:text-[#C4B5FD]">
                Core Solutions
              </span>
              <h2 className="text-2xl sm:text-4xl font-extrabold text-[#10243E] dark:text-[#FAF5F0] font-display tracking-tight">
                One platform. Two powerful solutions.
              </h2>
            </div>

            <div className="grid grid-cols-1 lg:grid-cols-2 gap-5 sm:gap-6 [perspective:1200px]">
              {/* Solution 1 — Intelligent Tax Preparation */}
              <Card3D className="rounded-3xl bg-gradient-to-br from-[#081B33] via-[#173978] to-[#2563EB] dark:from-[#291B33] dark:via-[#1E1424] dark:to-[#160F15] dark:border dark:border-[#533A59] dark:shadow-[inset_0_1px_0_rgba(221,214,254,0.16),0_18px_40px_rgba(8,4,6,0.65)] text-white p-5 sm:p-8 flex flex-col justify-between gap-5 sm:gap-6 shadow-lg hover:shadow-2xl dark:hover:shadow-violet-950/70">
                <div className="space-y-4">
                  <span className="inline-flex px-3 py-1 rounded-full bg-white/15 dark:bg-[#8B5CF6]/25 dark:text-[#EDE9FE] border border-white/20 dark:border-[#A78BFA]/45 text-[11px] font-bold tracking-wider uppercase text-[#5EEAD4]">
                    Intelligent Tax Preparation
                  </span>
                  <h3 className="text-xl sm:text-3xl font-extrabold font-display leading-snug text-white">
                    From client documents to reviewed income tax returns.
                  </h3>

                  {/* Visual Document -> Review -> Prepared ITR Journey */}
                  <div className="flex flex-wrap items-center gap-2 pt-1 text-xs font-semibold">
                    <span className="px-3 py-1.5 rounded-lg bg-white/15 dark:bg-[#2B1D26] border border-white/20 dark:border-[#4D3744]">
                      1. Client Docs
                    </span>
                    <ArrowRight className="w-4 h-4 text-[#5EEAD4] dark:text-[#C4B5FD]" />
                    <span className="px-3 py-1.5 rounded-lg bg-white/15 dark:bg-[#2B1D26] border border-white/20 dark:border-[#4D3744]">
                      2. Financial Review
                    </span>
                    <ArrowRight className="w-4 h-4 text-[#5EEAD4] dark:text-[#C4B5FD]" />
                    <span className="px-3 py-1.5 rounded-lg bg-[#5EEAD4] dark:bg-[#C4B5FD] text-[#081B33] dark:text-[#140D1A] font-bold">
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
                    className="px-5 py-2.5 rounded-xl bg-white text-[#081B33] hover:bg-[#EDF4FF] dark:bg-gradient-to-r dark:from-[#8B5CF6] dark:to-[#B87D56] dark:text-white dark:hover:opacity-95 text-xs font-bold inline-flex items-center gap-2 cursor-pointer shadow-xs"
                  >
                    <span>Open Tax Preparation</span>
                    <ArrowRight className="w-4 h-4 text-[#2563EB] dark:text-[#F5DEC6]" />
                  </button>
                </div>
              </Card3D>

              {/* Solution 2 — Financial Intelligence */}
              <Card3D className="rounded-3xl bg-gradient-to-br from-[#064E3B] via-[#0D9488] to-[#10B981] dark:from-[#2C1D18] dark:via-[#211517] dark:to-[#170F14] dark:border dark:border-[#5D4135] dark:shadow-[inset_0_1px_0_rgba(248,232,214,0.16),0_18px_40px_rgba(8,4,6,0.65)] text-white p-5 sm:p-8 flex flex-col justify-between gap-5 sm:gap-6 shadow-lg hover:shadow-2xl dark:hover:shadow-black/85">
                <div className="space-y-4">
                  <span className="inline-flex px-3 py-1 rounded-full bg-white/15 dark:bg-[#D8A47F] dark:text-[#170F0C] border border-white/20 dark:border-[#D8A47F] text-[11px] font-bold tracking-wider uppercase text-[#5EEAD4]">
                    Financial Intelligence
                  </span>
                  <h3 className="text-xl sm:text-3xl font-extrabold font-display leading-snug text-white">
                    Turn tax season into year-round client value.
                  </h3>
                  <p className="text-sm text-emerald-50 dark:text-[#E6DBD5]">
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
                    className="px-5 py-2.5 rounded-xl bg-[#081B33] text-white hover:bg-[#102E5C] dark:bg-[#FAF5F0] dark:text-[#140E12] dark:hover:bg-[#EDE3DC] text-xs font-bold inline-flex items-center gap-2 cursor-pointer shadow-xs"
                  >
                    <span>Explore Financial Insights</span>
                    <ArrowRight className="w-4 h-4 text-[#5EEAD4] dark:text-[#7C3AED]" />
                  </button>
                </div>
              </Card3D>
            </div>
          </div>
        </section>

        {/* SECTION FOUR — HOW IT WORKS + COMPACT CUSTOMER SEGMENT STRIP */}
        <section
          id="how-it-works"
          className="scroll-mt-16 py-12 sm:py-20 bg-gradient-to-b from-[#081B33] via-[#0B2240] to-[#081B33] dark:from-[#160F15] dark:via-[#1F151E] dark:to-[#130D12] dark:border-y dark:border-[#382831] text-white relative overflow-hidden"
        >
          {/* Subtle atmospheric illumination & grid depth */}
          <div
            aria-hidden="true"
            className="pointer-events-none absolute inset-0"
            style={{
              backgroundImage: isDark
                ? 'radial-gradient(circle at 20% 15%, rgba(216, 164, 127, 0.11), transparent 45%), radial-gradient(circle at 80% 80%, rgba(167, 139, 250, 0.14), transparent 44%)'
                : 'radial-gradient(circle at 22% 18%, rgba(37, 99, 235, 0.16), transparent 46%), radial-gradient(circle at 82% 82%, rgba(94, 234, 212, 0.10), transparent 44%)',
            }}
          />
          <AmbientDepthField isDark={isDark} variant="ambient" />

          <div className="relative max-w-[1620px] mx-auto px-4 sm:px-8 lg:px-10 xl:px-14 space-y-8 sm:space-y-10">
            <div className="text-center max-w-2xl mx-auto space-y-2.5">
              <span className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full bg-white/8 dark:bg-[#261A21] border border-white/15 dark:border-[#4D3744] text-[11px] font-bold uppercase tracking-widest text-[#5EEAD4] dark:text-[#C4B5FD]">
                Workflow
              </span>
              <h2 className="text-2xl sm:text-4xl font-extrabold font-display tracking-tight text-white">
                Simple from start to finish.
              </h2>
            </div>

            {/* 4 Connected Glassmorphic Step Cards with 3D Hover */}
            <div className="relative [perspective:1200px]">
              <div
                aria-hidden="true"
                className="hidden md:block absolute top-11 left-[12%] right-[12%] h-px bg-gradient-to-r from-[#2563EB]/60 via-[#6155F5]/70 to-[#5EEAD4]/75 dark:from-[#8B5CF6]/45 dark:via-[#C4B5FD]/60 dark:to-[#D8A47F]/60"
              />

              <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-4 gap-3.5 sm:gap-4 relative">
                {HOW_IT_WORKS_STEPS.map((item) => {
                  const Icon = item.icon
                  return (
                    <Card3D
                      key={item.title}
                      maxTilt={4}
                      className="rounded-2xl bg-white/[0.05] hover:bg-white/[0.09] dark:bg-[#22171E]/95 dark:hover:bg-[#2C1E28] border border-white/12 hover:border-white/25 dark:border-[#4A3542] dark:hover:border-[#A78BFA]/55 dark:shadow-[inset_0_1px_0_rgba(248,232,214,0.12)] backdrop-blur-sm p-4 sm:p-5 flex md:flex-col items-start md:items-center md:text-center gap-3.5 sm:gap-4 shadow-lg"
                    >
                      <div className="flex items-center md:justify-center relative shrink-0">
                        <div
                          className={`w-12 h-12 sm:w-13 sm:h-13 rounded-2xl bg-gradient-to-br ${item.gradient} p-0.5 shadow-lg relative z-10`}
                        >
                          <div className="w-full h-full rounded-[14px] bg-[#081B33]/55 dark:bg-[#140E12]/80 flex items-center justify-center text-white">
                            <Icon className="w-5 h-5" />
                          </div>
                        </div>
                        <span className="hidden md:inline-flex -mt-9 -ml-2 z-20 px-1.5 py-0.5 rounded-full bg-[#0F2A4D] dark:bg-[#8B5CF6] text-[#5EEAD4] dark:text-white border border-white/20 dark:border-[#C4B5FD]/40 text-[9.5px] font-mono font-bold shadow-xs">
                          {item.step}
                        </span>
                      </div>

                      <div className="space-y-1.5">
                        <div className="flex items-center md:justify-center gap-2">
                          <span className="md:hidden text-[10px] font-mono font-bold px-1.5 py-0.5 rounded bg-white/10 dark:bg-[#8B5CF6]/25 text-[#5EEAD4] dark:text-[#DDD6FE]">
                            {item.step}
                          </span>
                          <span className="text-[11px] font-extrabold tracking-widest text-[#5EEAD4] dark:text-[#D8A47F]">
                            {item.title}
                          </span>
                        </div>
                        <p className="text-xs sm:text-sm text-slate-200 dark:text-[#E6DBD5] leading-relaxed">
                          {item.summary}
                        </p>
                      </div>
                    </Card3D>
                  )
                })}
              </div>
            </div>

            {/* Compact Customer Segment Strip */}
            <div className="pt-6 border-t border-white/10 dark:border-[#382831] space-y-3 [perspective:1200px]">
              <div className="text-[11px] font-semibold uppercase tracking-widest text-slate-300/80 dark:text-[#B5A39D]">
                <span>Explore By Client Profile</span>
              </div>
              <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3 sm:gap-3.5">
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
                      className="rounded-xl bg-white/[0.06] hover:bg-white/[0.12] dark:bg-[#22171E] dark:hover:bg-[#2C1E28] border border-white/14 hover:border-[#5EEAD4]/50 dark:border-[#4A3542] dark:hover:border-[#A78BFA]/60 dark:shadow-[inset_0_1px_0_rgba(248,232,214,0.10)] px-4 py-3.5 flex items-center justify-between gap-3 text-left cursor-pointer group shadow-sm"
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
                          <span className="inline-block mt-0.5 text-[10px] font-semibold px-1.5 py-0.5 rounded bg-white/8 dark:bg-[#31212B] text-slate-200 dark:text-[#E6DBD5]">
                            {seg.tag}
                          </span>
                        </div>
                      </div>
                      <ArrowRight className="w-4 h-4 text-slate-300 group-hover:text-[#5EEAD4] dark:group-hover:text-[#C4B5FD] group-hover:translate-x-1 transition-all shrink-0" />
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
          className="scroll-mt-16 py-12 sm:py-18 bg-gradient-to-b from-[#EDF4FF] to-[#F5F8FF] dark:from-[#0E0A0C] dark:to-[#171115]"
        >
          <div className="max-w-[1620px] mx-auto px-4 sm:px-8 lg:px-10 xl:px-14 space-y-6 sm:space-y-8">
            <div className="text-center max-w-2xl mx-auto space-y-2">
              <span className="text-xs font-bold uppercase tracking-wider text-[#0D9488] dark:text-[#D8A47F]">
                Our Vision
              </span>
              <h2 className="text-2xl sm:text-4xl font-extrabold text-[#10243E] dark:text-[#FAF5F0] font-display tracking-tight">
                Be more than a tax preparer.
              </h2>
              <p className="text-sm sm:text-base text-[#64748B] dark:text-[#E6DBD5]">
                Build stronger financial relationships with your clients throughout the year.
              </p>
            </div>

            <div className="grid grid-cols-1 lg:grid-cols-3 gap-5 sm:gap-6 [perspective:1200px]">
              {VISION_TIERS.map((tier) => (
                <Card3D
                  key={tier.tier}
                  maxTilt={4.5}
                  className={`rounded-3xl border p-5 sm:p-7 flex flex-col justify-between gap-6 shadow-sm hover:shadow-2xl ${tier.surface}`}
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
        <section className="py-14 sm:py-20 bg-gradient-to-r from-[#0F2A5C] via-[#2563EB] to-[#6155F5] dark:from-[#261623] dark:via-[#1C1219] dark:to-[#120C10] dark:border-t dark:border-[#382831] text-white relative overflow-hidden">
          <div
            aria-hidden="true"
            className="pointer-events-none absolute inset-0"
            style={{
              backgroundImage: isDark
                ? 'radial-gradient(circle at 22% 20%, rgba(139, 92, 246, 0.22), transparent 52%), radial-gradient(circle at 82% 80%, rgba(216, 164, 127, 0.14), transparent 46%)'
                : 'radial-gradient(circle at 20% 25%, rgba(94, 234, 212, 0.20), transparent 52%), radial-gradient(circle at 85% 75%, rgba(255, 255, 255, 0.14), transparent 45%)',
            }}
          />
          <AmbientDepthField isDark={isDark} variant="cta" />
          <div className="relative max-w-[1620px] mx-auto px-4 sm:px-8 lg:px-10 xl:px-14">
            <div className="grid grid-cols-1 lg:grid-cols-12 gap-8 lg:gap-12 items-center">
              <div className="lg:col-span-6 space-y-5 sm:space-y-6 text-center lg:text-left">
                <h2 className="text-3xl sm:text-5xl font-extrabold font-hero-display leading-[1.08]">
                  File better.
                  <br />
                  Understand more.
                  <br />
                  <span className="text-[#5EEAD4] dark:text-[#C4B5FD]">Advise all year.</span>
                </h2>

                <div className="flex flex-col sm:flex-row flex-wrap items-stretch sm:items-center justify-center lg:justify-start gap-3 pt-1">
                  <button
                    type="button"
                    data-testid="final-cta-experience-btn"
                    onClick={() => handleExploreWorkspace('/dashboard')}
                    className="w-full sm:w-auto justify-center px-7 py-3.5 rounded-xl bg-white text-[#081B33] hover:bg-[#EDF4FF] dark:bg-gradient-to-r dark:from-[#8B5CF6] dark:to-[#B87D56] dark:text-white dark:hover:opacity-95 text-sm font-bold inline-flex items-center gap-2 shadow-xl hover:-translate-y-0.5 cursor-pointer"
                  >
                    <span>Experience CA Bharat AI</span>
                    <ArrowRight className="w-4 h-4 text-[#2563EB] dark:text-[#F5DEC6]" />
                  </button>
                  <button
                    type="button"
                    onClick={() => handleOpenDemo()}
                    className="w-full sm:w-auto justify-center px-5 py-3.5 rounded-xl bg-white/10 hover:bg-white/18 dark:bg-[#261A21] dark:hover:bg-[#33222C] border border-white/25 dark:border-[#533C4A] text-white text-sm font-semibold inline-flex items-center gap-2 cursor-pointer transition-colors"
                  >
                    <PlayCircle className="w-4 h-4 text-[#5EEAD4] dark:text-[#D8A47F]" />
                    <span>Explore Demo</span>
                  </button>
                </div>

                <div className="pt-4 border-t border-white/15 dark:border-[#382831] flex flex-wrap items-center justify-center lg:justify-start gap-x-4 gap-y-2 text-xs font-medium text-blue-100 dark:text-[#E6DBD5]">
                  <span className="inline-flex items-center gap-1.5">
                    <ShieldCheck className="w-3.5 h-3.5 text-[#5EEAD4] dark:text-[#C4B5FD]" />
                    CA-led review
                  </span>
                  <span className="opacity-45">|</span>
                  <span>Traceable information</span>
                  <span className="opacity-45">|</span>
                  <span>Client consent</span>
                  <span className="opacity-45">|</span>
                  <span className="inline-flex items-center gap-1.5">
                    <Compass className="w-3.5 h-3.5 text-[#5EEAD4] dark:text-[#D8A47F]" />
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
                      className="rounded-2xl bg-white/10 hover:bg-white/14 dark:bg-[#22171E]/95 dark:hover:bg-[#2C1E28] border border-white/20 dark:border-[#4A3542] backdrop-blur-md p-4 sm:p-5 flex items-center gap-4 shadow-lg"
                    >
                      <div className="w-11 h-11 rounded-xl bg-white/15 dark:bg-[#8B5CF6]/20 border border-white/20 dark:border-[#A78BFA]/40 flex items-center justify-center text-[#5EEAD4] dark:text-[#D8A47F] shrink-0">
                        <Icon className="w-5 h-5" />
                      </div>
                      <div className="min-w-0 flex-1">
                        <div className="flex items-center gap-2">
                          <span className="text-[10px] font-mono font-bold px-1.5 py-0.5 rounded bg-white/15 dark:bg-[#8B5CF6]/25 text-[#5EEAD4] dark:text-[#DDD6FE]">
                            {pillar.num}
                          </span>
                          <h3 className="text-sm sm:text-base font-bold text-white font-display">
                            {pillar.title}
                          </h3>
                        </div>
                        <p className="text-xs sm:text-[13px] text-blue-100 dark:text-[#E6DBD5] mt-0.5 leading-snug">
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
      <footer className="bg-white text-[#64748B] border-t border-[#E2E8F0] dark:bg-[#0B080A] dark:text-[#B5A39D] dark:border-[#382831] py-7 text-xs">
        <div className="max-w-[1620px] mx-auto px-4 sm:px-8 lg:px-10 xl:px-14 space-y-5">
          <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-5">
            <div className="space-y-1.5 max-w-md">
              <Logo size="sm" theme="auto" compactSubtitle />
              <p className="text-[11.5px] text-[#64748B] dark:text-[#B5A39D] leading-relaxed">
                Independent practice software for India&apos;s Chartered Accountants.
              </p>
            </div>

            <div className="flex flex-wrap items-center gap-x-6 gap-y-2 font-semibold text-[#10243E] dark:text-[#FAF5F0]">
              {NAV_LINKS.map((link) => (
                <a
                  key={link.id}
                  href={`#${link.id}`}
                  onClick={(e) => {
                    e.preventDefault()
                    scrollToSection(link.id)
                  }}
                  className="hover:text-[#2563EB] dark:hover:text-[#C4B5FD]"
                >
                  {link.label}
                </a>
              ))}
              <button
                type="button"
                onClick={() => navigate('/portal')}
                className="hover:text-[#2563EB] dark:hover:text-[#C4B5FD] cursor-pointer"
              >
                Client Portal
              </button>
              <button
                type="button"
                onClick={() => navigate('/help')}
                className="hover:text-[#2563EB] dark:hover:text-[#C4B5FD] cursor-pointer"
              >
                Privacy &amp; Compliance
              </button>
            </div>
          </div>

          <div className="pt-4 border-t border-[#E2E8F0] dark:border-[#382831] flex flex-col sm:flex-row sm:items-center justify-between gap-3 text-[11px] text-[#64748B] dark:text-[#B5A39D]">
            <div className="flex flex-wrap items-center gap-3">
              <div className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-lg bg-[#EDF4FF] border border-[#E2E8F0] text-[#10243E] dark:bg-[#1E151B] dark:border-[#44313C] dark:text-[#E6DBD5] w-fit">
                <Globe className="w-3.5 h-3.5 text-[#0D9488] dark:text-[#D8A47F]" />
                <select
                  aria-label={t('language_label')}
                  data-testid="landing-language-switcher"
                  value={language}
                  onChange={(e) => setLanguage(e.target.value)}
                  className="bg-transparent text-xs font-semibold text-[#10243E] dark:text-[#FAF5F0] focus:outline-hidden cursor-pointer"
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
                className="inline-flex items-center gap-1 hover:text-[#10243E] dark:hover:text-[#FAF5F0] cursor-pointer"
              >
                <UserPlus className="w-3 h-3 text-[#0D9488] dark:text-[#D8A47F]" />
                <span>{t('add_new_customer')}</span>
              </button>
              <button
                type="button"
                data-testid="btn-existing-customers"
                onClick={() => setShowCustomersModal(true)}
                className="inline-flex items-center gap-1 hover:text-[#10243E] dark:hover:text-[#FAF5F0] cursor-pointer"
              >
                <Users className="w-3 h-3 text-[#0D9488] dark:text-[#C4B5FD]" />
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
                className="w-full py-2.5 rounded-lg bg-[#2563EB] dark:bg-gradient-to-r dark:from-[#8B5CF6] dark:to-[#B87D56] hover:bg-blue-700 dark:hover:opacity-95 text-white font-bold transition-colors cursor-pointer disabled:opacity-60"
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
                className="w-full py-2.5 rounded-lg bg-[#081B33] dark:bg-gradient-to-r dark:from-[#8B5CF6] dark:to-[#B87D56] hover:bg-[#17375B] dark:hover:opacity-95 text-white font-bold inline-flex items-center justify-center gap-1.5 cursor-pointer disabled:opacity-60"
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
