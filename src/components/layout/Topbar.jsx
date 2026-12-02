import React, { useState, useRef, useEffect } from 'react'
import { Link } from 'react-router-dom'
import {
  Search,
  Bell,
  Calendar,
  RotateCcw,
  CheckCircle2,
  AlertTriangle,
  Info,
  ChevronDown,
  Menu,
  Globe,
  KeyRound,
  PlayCircle,
} from 'lucide-react'
import { useApp } from '../../context/AppContext'
import { SUPPORTED_LANGUAGES } from '../../i18n/translations'
import { LogoMark } from '../common/Logo'
import apiClient from '../../services/apiClient'
import BackendAuthModal from '../common/BackendAuthModal'
import ThemeSwitcher from '../common/ThemeSwitcher'

export default function Topbar({ onToggleMobileMenu = () => {} }) {
  const {
    activeAy,
    setActiveAy,
    globalSearch,
    setGlobalSearch,
    notifications,
    setNotifications,
    resetAllDataToDemo,
    authSession,
    language,
    setLanguage,
    setIsGuidedDemoOpen,
    t,
  } = useApp()

  const [showNotifications, setShowNotifications] = useState(false)
  const [showUserMenu, setShowUserMenu] = useState(false)
  const [resetFeedback, setResetFeedback] = useState(false)
  const [backendStatus, setBackendStatus] = useState({ online: false, checking: true, latency: null })
  const [showAuthModal, setShowAuthModal] = useState(false)

  const notifRef = useRef(null)
  const userMenuRef = useRef(null)

  const unreadCount = notifications.filter((n) => !n.read).length

  useEffect(() => {
    let mounted = true
    async function verifyBackend() {
      const res = await apiClient.checkHealth()
      if (mounted) {
        setBackendStatus({
          online: res.online,
          checking: false,
          latency: res.latency || null,
        })
      }
    }
    verifyBackend()
    const timer = setInterval(verifyBackend, 30000)
    return () => {
      mounted = false
      clearInterval(timer)
    }
  }, [])

  useEffect(() => {
    function handleClickOutside(event) {
      if (notifRef.current && !notifRef.current.contains(event.target)) {
        setShowNotifications(false)
      }
      if (userMenuRef.current && !userMenuRef.current.contains(event.target)) {
        setShowUserMenu(false)
      }
    }
    document.addEventListener('mousedown', handleClickOutside)
    return () => document.removeEventListener('mousedown', handleClickOutside)
  }, [])

  const markAllRead = () => {
    setNotifications((prev) => prev.map((n) => ({ ...n, read: true })))
  }

  const handleReset = () => {
    if (window.confirm('Reset all demo data (clients, cases, reconciliation items) to default initial state?')) {
      resetAllDataToDemo()
      setResetFeedback(true)
      setTimeout(() => setResetFeedback(false), 2000)
    }
  }

  return (
    <header className="h-16 bg-[var(--cb-card)] border-b border-[var(--cb-border)] px-4 sm:px-6 flex items-center justify-between gap-2 sm:gap-3 sticky top-0 z-20">
      {/* Left: Mobile Drawer Button, Brand on Mobile, Global Search & AY Selector */}
      <div className="flex items-center gap-2.5 flex-1 min-w-0">
        <button
          type="button"
          onClick={onToggleMobileMenu}
          className="lg:hidden p-2 text-[var(--cb-text-secondary)] hover:text-[var(--cb-text)] hover:bg-[var(--cb-bg-subtle)] rounded-lg transition-colors cursor-pointer shrink-0"
          aria-label="Toggle navigation menu"
        >
          <Menu className="w-5 h-5" />
        </button>

        <div className="flex lg:hidden items-center gap-2 mr-1 shrink-0">
          <LogoMark size={28} />
        </div>

        <div className="hidden sm:block relative flex-1 min-w-0 max-w-xs overflow-hidden">
          <Search className="w-4 h-4 text-[var(--cb-text-secondary)] absolute left-3 top-1/2 -translate-y-1/2 pointer-events-none" />
          <input
            type="text"
            aria-label="Search customers across workspace"
            placeholder={t('search_placeholder')}
            value={globalSearch}
            onChange={(e) => setGlobalSearch(e.target.value)}
            className="w-full min-w-0 bg-[var(--cb-bg-subtle)] text-[var(--cb-text)] text-xs rounded-lg pl-9 pr-12 py-2 border border-[var(--cb-border)] focus:bg-[var(--cb-card)] focus:outline-hidden focus:ring-2 focus:ring-[var(--cb-royal)]/25 focus:border-[var(--cb-royal)] transition-all placeholder:text-[var(--cb-text-secondary)]"
          />
          {globalSearch && (
            <button
              type="button"
              onClick={() => setGlobalSearch('')}
              className="absolute right-2.5 top-1/2 -translate-y-1/2 text-[11px] font-semibold text-[var(--cb-text-secondary)] hover:text-[var(--cb-text)] cursor-pointer"
            >
              Clear
            </button>
          )}
        </div>

        <div className="hidden sm:flex items-center gap-1.5 bg-[var(--cb-bg-subtle)] hover:bg-[var(--cb-surface-elevated)] rounded-lg px-2.5 py-1.5 border border-[var(--cb-border)] shrink-0 transition-colors">
          <Calendar className="w-3.5 h-3.5 text-[var(--cb-teal)]" />
          <select
            aria-label="Active Assessment Year"
            value={activeAy}
            onChange={(e) => setActiveAy(e.target.value)}
            className="bg-transparent text-xs font-semibold text-[var(--cb-text)] pr-1 focus:outline-hidden cursor-pointer"
          >
            <option value="AY 2026-27">AY 2026-27</option>
            <option value="AY 2025-26">AY 2025-26</option>
            <option value="AY 2024-25">AY 2024-25</option>
            <option value="AY 2023-24">AY 2023-24</option>
          </select>
        </div>
      </div>

      {/* Right: Theme Switcher, Language, Backend Status, Demo Drawer, Landing Link, Auth, Notifications, User */}
      <div className="flex items-center gap-1.5 sm:gap-2 shrink-0">
        <div className="hidden md:block shrink-0">
          <ThemeSwitcher variant="segmented" size="xs" testId="topbar-theme-switcher" />
        </div>
        <div className="md:hidden shrink-0">
          <ThemeSwitcher variant="dropdown" size="xs" testId="topbar-theme-switcher-mobile" />
        </div>

        <div className="flex items-center gap-1.5 px-2 py-1.5 rounded-lg bg-[var(--cb-bg-subtle)] border border-[var(--cb-border)] text-xs text-[var(--cb-text)]">
          <Globe className="w-3.5 h-3.5 text-[var(--cb-text-secondary)] shrink-0" />
          <select
            aria-label={t('language_label')}
            data-testid="language-switcher"
            value={language}
            onChange={(e) => setLanguage(e.target.value)}
            className="bg-transparent text-xs font-semibold text-[var(--cb-text)] focus:outline-hidden cursor-pointer pr-1 max-w-[78px] sm:max-w-none truncate"
          >
            {SUPPORTED_LANGUAGES.map((lang) => (
              <option key={lang.code} value={lang.code}>
                {lang.nativeLabel}
              </option>
            ))}
          </select>
        </div>

        <div
          title={
            backendStatus.online
              ? `FastAPI Backend connected (${backendStatus.latency}ms)`
              : 'Connecting to FastAPI Python Backend...'
          }
          className={`hidden xl:flex items-center gap-1.5 px-2.5 py-1.5 rounded-lg text-[11px] font-semibold border transition-colors ${
            backendStatus.online
              ? 'bg-[var(--cb-success-bg)] text-[var(--cb-success-text)] border-[var(--cb-success-border)]'
              : backendStatus.checking
              ? 'bg-[var(--cb-bg-subtle)] text-[var(--cb-text-secondary)] border-[var(--cb-border)]'
              : 'bg-[var(--cb-warning-bg)] text-[var(--cb-warning-text)] border-[var(--cb-warning-border)]'
          }`}
        >
          <span
            className={`w-1.5 h-1.5 rounded-full ${
              backendStatus.online ? 'bg-[#10B981]' : 'bg-[#F59E0B]'
            }`}
          />
          <span>
            {backendStatus.online
              ? 'Backend Live'
              : backendStatus.checking
              ? 'Connecting...'
              : 'API Offline'}
          </span>
        </div>

        {setIsGuidedDemoOpen && (
          <button
            type="button"
            onClick={() => setIsGuidedDemoOpen(true)}
            className="hidden lg:inline-flex items-center gap-1.5 px-2.5 py-1.5 text-xs font-semibold text-[#6366F1] dark:text-[#C7D2FE] bg-indigo-50 dark:bg-[#6155F5]/20 hover:bg-indigo-100 dark:hover:bg-[#6155F5]/30 rounded-lg border border-indigo-200 dark:border-[#A5A0FF]/40 transition-colors cursor-pointer"
          >
            <PlayCircle className="w-3.5 h-3.5" />
            <span>Demo Tour</span>
          </button>
        )}

        <Link
          to="/"
          title={t('landing_page')}
          className="hidden lg:flex items-center gap-1.5 px-2.5 py-1.5 text-xs font-semibold text-[var(--cb-text)] bg-[var(--cb-bg-subtle)] hover:bg-[var(--cb-surface-elevated)] rounded-lg transition-colors border border-[var(--cb-border)] cursor-pointer"
        >
          <span>{t('landing_page')}</span>
        </Link>

        <button
          type="button"
          onClick={() => setShowAuthModal(true)}
          data-testid="topbar-auth-button"
          className={`inline-flex items-center gap-1.5 px-2.5 py-1.5 rounded-lg text-xs font-semibold border transition-colors cursor-pointer ${
            authSession?.access_token
              ? 'bg-[var(--cb-success-bg)] border-[var(--cb-success-border)] text-[var(--cb-success-text)] hover:opacity-90'
              : 'bg-[#10243E] dark:bg-white border-[#10243E] dark:border-white text-white dark:text-[#09090B] hover:bg-[#17375B] dark:hover:bg-[#F2EFE9]'
          }`}
        >
          <KeyRound className="w-3.5 h-3.5" />
          <span className="hidden sm:inline">
            {authSession?.access_token ? `${authSession.role}` : t('sign_in_api')}
          </span>
        </button>

        <button
          type="button"
          onClick={handleReset}
          title="Reset workspace data back to clean initial state"
          className="hidden 2xl:flex items-center gap-1.5 px-2.5 py-1.5 text-xs font-medium text-[var(--cb-text-secondary)] hover:text-[var(--cb-text)] bg-[var(--cb-bg-subtle)] hover:bg-[var(--cb-surface-elevated)] rounded-lg transition-colors border border-[var(--cb-border)] cursor-pointer"
        >
          <RotateCcw className={`w-3.5 h-3.5 ${resetFeedback ? 'animate-spin text-[var(--cb-royal)]' : ''}`} />
          <span>{resetFeedback ? t('resetting') : t('reset_demo')}</span>
        </button>

        {/* Notifications */}
        <div className="relative" ref={notifRef}>
          <button
            type="button"
            onClick={() => setShowNotifications(!showNotifications)}
            className="p-2 text-[var(--cb-text-secondary)] hover:text-[var(--cb-text)] hover:bg-[var(--cb-bg-subtle)] rounded-lg transition-colors relative cursor-pointer"
            aria-label="View notifications"
          >
            <Bell className="w-4 h-4" />
            {unreadCount > 0 && (
              <span className="absolute top-1 right-1 w-4 h-4 rounded-full bg-[#F59E0B] text-[#10243E] text-[9px] font-bold flex items-center justify-center">
                {unreadCount}
              </span>
            )}
          </button>

          {showNotifications && (
            <div className="absolute right-0 mt-2 w-80 bg-[var(--cb-card)] text-[var(--cb-text)] rounded-xl shadow-xl border border-[var(--cb-border)] py-2 z-50 animate-in fade-in zoom-in-95 duration-100">
              <div className="px-4 py-2 border-b border-[var(--cb-border)] flex items-center justify-between">
                <span className="text-xs font-bold text-[var(--cb-text)]">Practice Notifications</span>
                {unreadCount > 0 && (
                  <button
                    type="button"
                    onClick={markAllRead}
                    className="text-[11px] text-[var(--cb-royal)] hover:underline font-semibold cursor-pointer"
                  >
                    Mark all read
                  </button>
                )}
              </div>
              <div className="max-h-72 overflow-y-auto divide-y divide-[var(--cb-border)]">
                {notifications.length === 0 ? (
                  <div className="p-4 text-center text-xs text-[var(--cb-text-secondary)]">No new notifications</div>
                ) : (
                  notifications.map((notif) => (
                    <div
                      key={notif.id}
                      className={`p-3 text-xs hover:bg-[var(--cb-bg-subtle)] transition-colors ${!notif.read ? 'bg-[var(--cb-warning-bg)]' : ''}`}
                    >
                      <div className="flex items-start gap-2">
                        {notif.type === 'warning' ? (
                          <AlertTriangle className="w-4 h-4 text-[#F59E0B] shrink-0 mt-0.5" />
                        ) : notif.type === 'success' ? (
                          <CheckCircle2 className="w-4 h-4 text-[#10B981] shrink-0 mt-0.5" />
                        ) : (
                          <Info className="w-4 h-4 text-[var(--cb-royal)] shrink-0 mt-0.5" />
                        )}
                        <div className="flex-1 min-w-0">
                          <p className="font-semibold text-[var(--cb-text)] truncate">{notif.title}</p>
                          <p className="text-[11px] text-[var(--cb-text-secondary)] mt-0.5 leading-snug">{notif.message}</p>
                          <span className="text-[10px] text-[var(--cb-text-muted)] mt-1 block">{notif.timestamp}</span>
                        </div>
                      </div>
                    </div>
                  ))
                )}
              </div>
            </div>
          )}
        </div>

        {/* User Profile Menu */}
        <div className="relative" ref={userMenuRef}>
          <button
            type="button"
            onClick={() => setShowUserMenu(!showUserMenu)}
            className="flex items-center gap-2 pl-1.5 pr-1.5 py-1 rounded-lg hover:bg-[var(--cb-bg-subtle)] transition-colors cursor-pointer border border-transparent hover:border-[var(--cb-border)]"
            aria-label="Open partner account menu"
          >
            <div className="w-7 h-7 rounded-full bg-[#10243E] dark:bg-white text-white dark:text-[#09090B] border border-[#17375B] dark:border-white flex items-center justify-center text-xs font-bold shrink-0">
              {(authSession?.actor_name || 'RS')
                .split(/\s+/)
                .slice(0, 2)
                .map((s) => s[0])
                .join('')
                .toUpperCase()}
            </div>
            <div className="text-left hidden 2xl:block">
              <p className="text-xs font-semibold text-[var(--cb-text)] leading-tight whitespace-nowrap">
                {authSession?.actor_name || 'CA Partner Preview'}
              </p>
              <p className="text-[10px] text-[var(--cb-text-secondary)] leading-tight whitespace-nowrap">
                {authSession?.role ? `Role: ${authSession.role}` : 'Sign in required'}
              </p>
            </div>
            <ChevronDown className="w-3.5 h-3.5 text-[var(--cb-text-secondary)]" />
          </button>

          {showUserMenu && (
            <div className="absolute right-0 mt-2 w-60 bg-[var(--cb-card)] text-[var(--cb-text)] rounded-xl shadow-xl border border-[var(--cb-border)] py-1.5 z-50 text-xs animate-in fade-in zoom-in-95 duration-100">
              <div className="px-3.5 py-2.5 border-b border-[var(--cb-border)]">
                <p className="font-bold text-[var(--cb-text)]">{authSession?.actor_name || 'Preview Mode (Signed Out)'}</p>
                <p className="text-[11px] text-[var(--cb-text-secondary)] mt-0.5">
                  {authSession?.role ? `Verified Role: ${authSession.role}` : 'Sign in for live backend operations'}
                </p>
                <span className="inline-block mt-1.5 px-2 py-0.5 text-[10px] bg-[var(--cb-bg-subtle)] text-[var(--cb-text)] border border-[var(--cb-border)] font-medium rounded">
                  {authSession?.firm_id ? `Tenant: ${authSession.firm_id}` : 'Demo Workspace Mode'}
                </span>
              </div>
              <div className="py-1">
                <div className="px-3.5 py-1.5 text-[var(--cb-text-secondary)] flex items-center justify-between">
                  <span>Current Firm:</span>
                  <span className="font-semibold text-[var(--cb-text)] truncate max-w-[125px]">
                    {authSession?.firm_name || authSession?.firm_id || 'Local Practice'}
                  </span>
                </div>
                <div className="px-3.5 py-1.5 text-[var(--cb-text-secondary)] flex items-center justify-between">
                  <span>Active Role:</span>
                  <span className={`font-semibold ${authSession?.role === 'CA_PARTNER' ? 'text-[var(--cb-teal)]' : 'text-[var(--cb-royal)]'}`}>
                    {authSession?.role === 'CA_PARTNER'
                      ? 'CA Partner'
                      : authSession?.role === 'CA_STAFF'
                        ? 'CA Staff'
                        : authSession?.role === 'CLIENT'
                          ? 'Taxpayer Portal'
                          : 'Preview'}
                  </span>
                </div>
                <Link
                  to="/portal"
                  onClick={() => setShowUserMenu(false)}
                  className="mt-1 mx-2.5 mb-1 px-2.5 py-1.5 rounded-lg bg-[var(--cb-bg-subtle)] hover:bg-[var(--cb-surface-elevated)] border border-[var(--cb-border)] text-[var(--cb-text)] font-semibold flex items-center justify-between transition-colors"
                >
                  <span>Client Portal</span>
                  <span className="text-[10px] text-[var(--cb-royal)] font-semibold">/portal</span>
                </Link>
              </div>
              <div className="border-t border-[var(--cb-border)] pt-1">
                <Link
                  to="/"
                  onClick={() => setShowUserMenu(false)}
                  className="w-full text-left px-3.5 py-1.5 text-[var(--cb-royal)] hover:bg-[var(--cb-info-bg)] font-semibold flex items-center gap-1.5 cursor-pointer"
                >
                  <Globe className="w-3.5 h-3.5" />
                  <span>Landing & Sign In</span>
                </Link>
                <button
                  type="button"
                  onClick={() => {
                    handleReset()
                    setShowUserMenu(false)
                  }}
                  className="w-full text-left px-3.5 py-1.5 text-[var(--cb-error-text)] hover:bg-[var(--cb-error-bg)] font-semibold cursor-pointer"
                >
                  Reset Demo Workspace
                </button>
              </div>
            </div>
          )}
        </div>
      </div>

      <BackendAuthModal isOpen={showAuthModal} onClose={() => setShowAuthModal(false)} />
    </header>
  )
}
