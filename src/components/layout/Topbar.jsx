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
  Globe
} from 'lucide-react'
import { useApp } from '../../context/AppContext'
import { SUPPORTED_LANGUAGES } from '../../i18n/translations'
import { LogoMark } from '../common/Logo'
import apiClient from '../../services/apiClient'
import BackendAuthModal from '../common/BackendAuthModal'
import { KeyRound } from 'lucide-react'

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

  // Check live backend connectivity on mount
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

  // Close dropdowns on outside click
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
    <header className="h-16 bg-white border-b border-slate-200 px-4 sm:px-6 flex items-center justify-between gap-4 sticky top-0 z-20">
      {/* Left: Mobile Toggle, Brand on Mobile, Global Search & FY Selector */}
      <div className="flex items-center gap-2.5 flex-1 min-w-0">
        {/* Mobile menu button */}
        <button
          onClick={onToggleMobileMenu}
          className="md:hidden p-2 text-slate-600 hover:text-slate-900 hover:bg-slate-100 rounded-lg transition-colors cursor-pointer shrink-0"
          aria-label="Toggle navigation menu"
        >
          <Menu className="w-5 h-5" />
        </button>

        {/* Brand Icon on Mobile (when sidebar is hidden) */}
        <div className="flex md:hidden items-center gap-2 mr-1 shrink-0">
          <LogoMark size={28} />
          <span className="font-bold text-sm text-slate-900 tracking-tight">CA Bharat</span>
        </div>

        {/* Global Search */}
        <div className="relative flex-1 min-w-0 max-w-xs">
          <Search className="w-4 h-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
          <input
            type="text"
            placeholder={t('search_placeholder')}
            value={globalSearch}
            onChange={(e) => setGlobalSearch(e.target.value)}
            className="w-full bg-slate-50 text-slate-800 text-xs rounded-lg pl-9 pr-4 py-2 border border-slate-200 focus:bg-white focus:outline-hidden focus:ring-2 focus:ring-slate-300 transition-all placeholder:text-slate-400"
          />
          {globalSearch && (
            <button
              onClick={() => setGlobalSearch('')}
              className="absolute right-2.5 top-1/2 -translate-y-1/2 text-xs text-slate-400 hover:text-slate-600"
            >
              Clear
            </button>
          )}
        </div>

        {/* Assessment Year Selector */}
        <div className="hidden sm:flex items-center gap-1.5 bg-slate-50 hover:bg-slate-100 rounded-lg px-2 py-1 border border-slate-200 shrink-0 transition-colors">
          <Calendar className="w-3.5 h-3.5 text-slate-500" />
          <select
            value={activeAy}
            onChange={(e) => setActiveAy(e.target.value)}
            className="bg-transparent text-xs font-semibold text-slate-700 pr-1 py-0.5 focus:outline-hidden cursor-pointer"
          >
            <option value="AY 2025-26">AY 2025-26</option>
            <option value="AY 2024-25">AY 2024-25</option>
            <option value="AY 2023-24">AY 2023-24</option>
          </select>
        </div>
      </div>

      {/* Right: Language, Backend Status, Home Link, Auth, Reset, Notifications, Profile */}
      <div className="flex items-center gap-2 shrink-0">
        {/* Regional Language Selector */}
        <div className="flex items-center gap-1.5 px-2 py-1 rounded-lg bg-slate-50 border border-slate-200 text-xs text-slate-700">
          <Globe className="w-3.5 h-3.5 text-slate-500 shrink-0" />
          <select
            aria-label={t('language_label')}
            data-testid="language-switcher"
            value={language}
            onChange={(e) => setLanguage(e.target.value)}
            className="bg-transparent text-xs font-semibold text-slate-800 focus:outline-hidden cursor-pointer pr-1"
          >
            {SUPPORTED_LANGUAGES.map((lang) => (
              <option key={lang.code} value={lang.code}>
                {lang.nativeLabel}
              </option>
            ))}
          </select>
        </div>

        {/* Live Backend Connection Indicator */}
        <div
          title={
            backendStatus.online
              ? `FastAPI Backend connected (${backendStatus.latency}ms)`
              : 'Connecting to FastAPI Python Backend...'
          }
          className={`hidden xl:flex items-center gap-1.5 px-2.5 py-1 rounded-lg text-[11px] font-semibold border transition-colors ${
            backendStatus.online
              ? 'bg-emerald-50 text-emerald-800 border-emerald-200'
              : backendStatus.checking
              ? 'bg-slate-50 text-slate-700 border-slate-200'
              : 'bg-amber-50 text-amber-800 border-amber-200'
          }`}
        >
          <span
            className={`w-1.5 h-1.5 rounded-full ${
              backendStatus.online ? 'bg-emerald-500' : 'bg-amber-500'
            }`}
          ></span>
          <span>
            {backendStatus.online
              ? 'Backend Live'
              : backendStatus.checking
              ? 'Connecting...'
              : 'API Offline'}
          </span>
        </div>

        {/* Public Landing Page Link */}
        <Link
          to="/"
          title={t('landing_page')}
          className="hidden md:flex items-center gap-1.5 px-2.5 py-1.5 text-xs font-semibold text-slate-700 hover:text-slate-900 bg-slate-50 hover:bg-slate-100 rounded-lg transition-colors border border-slate-200 cursor-pointer"
        >
          <span>{t('landing_page')}</span>
        </Link>

        {/* Auth Session Button */}
        <button
          type="button"
          onClick={() => setShowAuthModal(true)}
          data-testid="topbar-auth-button"
          className={`inline-flex items-center gap-1.5 px-2.5 py-1.5 rounded-lg text-xs font-semibold border transition-colors cursor-pointer ${
            authSession?.access_token
              ? 'bg-emerald-50 border-emerald-200 text-emerald-800 hover:bg-emerald-100'
              : 'bg-slate-900 border-slate-900 text-white hover:bg-slate-800'
          }`}
        >
          <KeyRound className="w-3.5 h-3.5" />
          <span className="hidden sm:inline">
            {authSession?.access_token ? `${authSession.role}` : t('sign_in_api')}
          </span>
        </button>

        {/* Reset Demo Data Button */}
        <button
          onClick={handleReset}
          title="Reset workspace data back to clean initial state"
          className="hidden lg:flex items-center gap-1.5 px-2.5 py-1.5 text-xs font-medium text-slate-700 hover:text-slate-900 bg-slate-50 hover:bg-slate-100 rounded-lg transition-colors border border-slate-200 cursor-pointer"
        >
          <RotateCcw className={`w-3.5 h-3.5 text-slate-500 ${resetFeedback ? 'animate-spin text-blue-600' : ''}`} />
          <span>{resetFeedback ? t('resetting') : t('reset_demo')}</span>
        </button>

        {/* Notifications Popover */}
        <div className="relative" ref={notifRef}>
          <button
            onClick={() => setShowNotifications(!showNotifications)}
            className="p-2 text-slate-500 hover:text-slate-800 hover:bg-slate-100 rounded-lg transition-colors relative cursor-pointer"
            aria-label="View notifications"
          >
            <Bell className="w-4 h-4" />
            {unreadCount > 0 && (
              <span className="absolute top-1 right-1 w-4 h-4 rounded-full bg-amber-500 text-slate-950 text-[9px] font-bold flex items-center justify-center">
                {unreadCount}
              </span>
            )}
          </button>

          {showNotifications && (
            <div className="absolute right-0 mt-2 w-80 bg-white rounded-xl shadow-xl border border-slate-200 py-2 z-50 animate-in fade-in zoom-in-95 duration-100">
              <div className="px-4 py-2 border-b border-slate-100 flex items-center justify-between">
                <span className="text-xs font-bold text-slate-800">Alerts & Notifications</span>
                {unreadCount > 0 && (
                  <button
                    onClick={markAllRead}
                    className="text-[11px] text-blue-600 hover:text-blue-700 font-semibold cursor-pointer"
                  >
                    Mark all read
                  </button>
                )}
              </div>
              <div className="max-h-72 overflow-y-auto divide-y divide-slate-100">
                {notifications.length === 0 ? (
                  <div className="p-4 text-center text-xs text-slate-400">No new notifications</div>
                ) : (
                  notifications.map((notif) => (
                    <div
                      key={notif.id}
                      className={`p-3 text-xs hover:bg-slate-50 transition-colors ${
                        !notif.read ? 'bg-amber-50/30' : ''
                      }`}
                    >
                      <div className="flex items-start gap-2">
                        {notif.type === 'warning' ? (
                          <AlertTriangle className="w-4 h-4 text-amber-500 shrink-0 mt-0.5" />
                        ) : notif.type === 'success' ? (
                          <CheckCircle2 className="w-4 h-4 text-emerald-500 shrink-0 mt-0.5" />
                        ) : (
                          <Info className="w-4 h-4 text-blue-500 shrink-0 mt-0.5" />
                        )}
                        <div className="flex-1 min-w-0">
                          <p className="font-semibold text-slate-800 truncate">{notif.title}</p>
                          <p className="text-[11px] text-slate-600 mt-0.5 leading-snug">{notif.message}</p>
                          <span className="text-[10px] text-slate-400 mt-1 block">{notif.timestamp}</span>
                        </div>
                      </div>
                    </div>
                  ))
                )}
              </div>
            </div>
          )}
        </div>

        {/* User / CA Partner Menu */}
        <div className="relative" ref={userMenuRef}>
          <button
            onClick={() => setShowUserMenu(!showUserMenu)}
            className="flex items-center gap-2 pl-2 pr-1.5 py-1 rounded-lg hover:bg-slate-100 transition-colors cursor-pointer border border-transparent hover:border-slate-200"
          >
            <div className="w-7 h-7 rounded-full bg-[#0B132B] text-amber-400 border border-amber-400/40 flex items-center justify-center text-xs font-bold shadow-xs shrink-0">
              RS
            </div>
            <div className="text-left hidden 2xl:block">
              <p className="text-xs font-semibold text-slate-800 leading-tight whitespace-nowrap">
                {authSession?.actor_name || 'CA Rajesh Sharma'}
              </p>
              <p className="text-[10px] text-slate-500 leading-tight whitespace-nowrap">
                {authSession?.role ? `Backend Role: ${authSession.role}` : 'Unauthenticated Preview'}
              </p>
            </div>
            <ChevronDown className="w-3.5 h-3.5 text-slate-400" />
          </button>

          {showUserMenu && (
            <div className="absolute right-0 mt-2 w-56 bg-white rounded-xl shadow-xl border border-slate-200 py-1.5 z-50 text-xs animate-in fade-in zoom-in-95 duration-100">
              <div className="px-3 py-2 border-b border-slate-100">
                <p className="font-semibold text-slate-900">
                  {authSession?.actor_name || 'Preview Mode (Signed Out)'}
                </p>
                <p className="text-[11px] text-slate-500">
                  {authSession?.role ? `Verified Role: ${authSession.role}` : 'Sign in for live backend operations'}
                </p>
                <span className="inline-block mt-1 px-1.5 py-0.5 text-[10px] bg-amber-50 text-amber-800 border border-amber-200/80 font-medium rounded">
                  {authSession?.firm_id ? `Tenant: ${authSession.firm_id}` : 'FCA #DEMO049281 • Prototype Demo'}
                </span>
              </div>
              <div className="py-1">
                <div className="px-3 py-1.5 text-slate-600 hover:bg-slate-50 flex items-center justify-between">
                  <span>Current Firm:</span>
                  <span className="font-semibold text-slate-800 truncate max-w-[110px]">
                    {authSession?.firm_name || (authSession?.firm_id === 'firm-sharma-01' ? 'Sharma & Co.' : authSession?.firm_id) || 'Sharma & Co.'}
                  </span>
                </div>
                <div className="px-3 py-1.5 text-slate-600 hover:bg-slate-50 flex items-center justify-between">
                  <span>Active Role:</span>
                  <span className={`font-semibold ${authSession?.role === 'CA_PARTNER' ? 'text-emerald-700' : 'text-amber-700'}`}>
                    {authSession?.role === 'CA_PARTNER'
                      ? 'CA Partner (Sign-Off)'
                      : authSession?.role === 'CA_STAFF'
                        ? 'CA Staff (Preparer)'
                        : authSession?.role === 'CLIENT'
                          ? 'Client Portal User'
                          : 'Offline Preview'}
                  </span>
                </div>
                <a
                  href="/portal"
                  className="mt-1 mx-2 mb-1 px-2.5 py-1.5 rounded-lg bg-slate-50 hover:bg-slate-100 border border-slate-200 text-slate-700 font-medium flex items-center justify-between transition-colors"
                >
                  <span>Client Portal</span>
                  <span className="text-[10px] text-indigo-600 font-semibold">/portal →</span>
                </a>
              </div>
              <div className="border-t border-slate-100 pt-1">
                <Link
                  to="/"
                  onClick={() => setShowUserMenu(false)}
                  className="w-full text-left px-3 py-1.5 text-blue-600 hover:bg-blue-50 font-medium flex items-center gap-1.5 cursor-pointer"
                >
                  <Globe className="w-3.5 h-3.5" />
                  <span>Public Landing Page</span>
                </Link>
                <button
                  onClick={() => {
                    handleReset()
                    setShowUserMenu(false)
                  }}
                  className="w-full text-left px-3 py-1.5 text-rose-600 hover:bg-rose-50 font-medium cursor-pointer"
                >
                  Reset Demo Workspace
                </button>
              </div>
            </div>
          )}
        </div>
      </div>
      <BackendAuthModal
        isOpen={showAuthModal}
        onClose={() => setShowAuthModal(false)}
      />
    </header>
  )
}
