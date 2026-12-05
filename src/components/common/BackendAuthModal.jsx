import React, { useEffect, useState } from 'react'
import { createPortal } from 'react-dom'
import { useNavigate } from 'react-router-dom'
import { ShieldCheck, KeyRound, X, AlertTriangle, Lock, LogOut, Building2 } from 'lucide-react'
import { useApp } from '../../context/AppContext'
import ThemeSwitcher from './ThemeSwitcher'
import apiClient from '../../services/apiClient'

/**
 * Backend Session Authentication & Firm Registration Modal
 * - Supports Credentials Sign-In (/api/auth/login or demo /api/auth/session),
 *   New CA Firm Registration (/api/auth/register-firm), and Bearer Token verification.
 * - Routes CLIENT logins to /portal and CA_PARTNER/CA_STAFF to CA Workspace.
 */
export default function BackendAuthModal({ isOpen, onClose, onAuthenticated = null }) {
  const navigate = useNavigate()
  const {
    authSession,
    authError,
    clearAuthError,
    signInBackendSession,
    registerFirmAccount,
    connectWithBearerToken,
    signOutBackendSession,
  } = useApp()

  const [authTab, setAuthTab] = useState('CREDENTIALS') // CREDENTIALS | REGISTER_FIRM | TOKEN
  const [username, setUsername] = useState('')
  const [credential, setCredential] = useState('')
  const [rawToken, setRawToken] = useState('')
  const [firmForm, setFirmForm] = useState({
    firmName: '',
    icaiFrn: '',
    partnerName: '',
    email: '',
    password: '',
  })
  const [localError, setLocalError] = useState(null)
  const [isSubmitting, setIsSubmitting] = useState(false)
  const [isWakingServer, setIsWakingServer] = useState(false)

  useEffect(() => {
    if (isOpen) {
      apiClient.warmUp?.()
    }
  }, [isOpen])

  if (!isOpen) return null

  const activeError = localError || authError

  const handleCredentialsSubmit = async (e) => {
    e.preventDefault()
    setLocalError(null)
    clearAuthError?.()
    if (!username.trim() || !credential) {
      setLocalError('Please enter both your backend username/email and password.')
      return
    }
    setIsSubmitting(true)
    setIsWakingServer(false)
    const wakeTimer = setTimeout(() => setIsWakingServer(true), 2000)
    try {
      const session = await signInBackendSession({ username: username.trim(), credential })
      setCredential('')
      onClose?.()
      if (session?.role === 'CLIENT') {
        navigate('/portal')
      } else {
        onAuthenticated?.(session)
      }
    } catch (err) {
      setLocalError(err?.message || 'Backend authentication failed.')
    } finally {
      clearTimeout(wakeTimer)
      setIsWakingServer(false)
      setIsSubmitting(false)
    }
  }

  const handleRegisterFirmSubmit = async (e) => {
    e.preventDefault()
    setLocalError(null)
    clearAuthError?.()
    if (!firmForm.firmName.trim() || !firmForm.partnerName.trim() || !firmForm.email.trim() || firmForm.password.length < 8) {
      setLocalError('Firm name, partner name, email, and an 8+ character password are required.')
      return
    }
    setIsSubmitting(true)
    try {
      await registerFirmAccount(firmForm)
      setFirmForm({ firmName: '', icaiFrn: '', partnerName: '', email: '', password: '' })
      onClose?.()
      navigate('/firm-clients')
    } catch (err) {
      setLocalError(err?.message || 'Unable to register CA Firm.')
    } finally {
      setIsSubmitting(false)
    }
  }

  const handleTokenSubmit = async (e) => {
    e.preventDefault()
    setLocalError(null)
    clearAuthError?.()
    if (!rawToken.trim()) {
      setLocalError('Please paste a valid signed Bearer token.')
      return
    }
    setIsSubmitting(true)
    try {
      const session = await connectWithBearerToken(rawToken.trim())
      setRawToken('')
      onClose?.()
      if (session?.role === 'CLIENT') {
        navigate('/portal')
      } else {
        onAuthenticated?.(session)
      }
    } catch (err) {
      setLocalError(err?.message || 'Token rejected by backend server.')
    } finally {
      setIsSubmitting(false)
    }
  }

  const handleSignOut = () => {
    signOutBackendSession()
    setLocalError(null)
    clearAuthError?.()
    onClose?.()
    navigate('/')
  }

  return createPortal(
    <div
      className="fixed inset-0 z-50 bg-[var(--cb-overlay)] backdrop-blur-[2px] flex items-center justify-center p-4 animate-in fade-in duration-150"
      role="dialog"
      aria-modal="true"
      aria-labelledby="backend-auth-modal-title"
    >
      <div className="bg-[var(--cb-card)] text-[var(--cb-text)] rounded-2xl border border-[var(--cb-border)] max-w-md w-full shadow-2xl overflow-hidden">
        <div className="px-5 py-4 border-b border-[var(--cb-border)] flex items-center justify-between gap-2 bg-[var(--cb-surface-elevated)]">
          <div className="flex items-center gap-2.5 min-w-0">
            <div className="w-8 h-8 rounded-lg bg-[#10243E] dark:bg-white text-white dark:text-[#09090B] flex items-center justify-center shrink-0">
              <ShieldCheck className="w-4 h-4 text-[#2DD4BF] dark:text-[#09090B]" />
            </div>
            <div className="min-w-0">
              <h3 id="backend-auth-modal-title" className="text-sm font-bold text-[var(--cb-text)] font-display truncate">
                Backend API Session Authentication
              </h3>
              <p className="text-[11px] text-[var(--cb-text-secondary)] truncate">
                Multi-firm Bearer authentication &amp; role enforcement
              </p>
            </div>
          </div>
          <div className="flex items-center gap-1.5 shrink-0">
            <ThemeSwitcher variant="segmented" size="xs" testId="auth-modal-theme-switcher" />
            <button
              type="button"
              onClick={onClose}
              aria-label="Close authentication modal"
              className="p-1.5 text-[var(--cb-text-secondary)] hover:text-[var(--cb-text)] hover:bg-[var(--cb-bg-subtle)] rounded-lg cursor-pointer"
            >
              <X className="w-4 h-4" />
            </button>
          </div>
        </div>

        <div className="p-5 space-y-4 text-xs">
          {authSession?.access_token && (
            <div className="bg-emerald-50 border border-emerald-200 rounded-lg p-3 flex items-center justify-between gap-3">
              <div className="space-y-0.5">
                <p className="font-bold text-emerald-900">
                  Signed in: {authSession.actor_name}
                </p>
                <p className="text-[11px] text-emerald-800">
                  Role: <span className="font-mono font-semibold">{authSession.role}</span>
                  {authSession.firm_name ? ` • ${authSession.firm_name}` : ''}
                </p>
              </div>
              <button
                type="button"
                onClick={handleSignOut}
                className="px-2.5 py-1.5 rounded-lg border border-emerald-300 bg-white text-slate-700 hover:bg-slate-50 font-semibold inline-flex items-center gap-1 cursor-pointer shrink-0"
              >
                <LogOut className="w-3.5 h-3.5" /> Sign Out
              </button>
            </div>
          )}

          {activeError && (
            <div
              role="alert"
              className="bg-rose-50 border border-rose-200 text-rose-800 rounded-lg p-3 flex items-start gap-2"
            >
              <AlertTriangle className="w-4 h-4 text-rose-600 shrink-0 mt-0.5" />
              <span className="leading-relaxed">{activeError}</span>
            </div>
          )}

          <form onSubmit={handleCredentialsSubmit} className="space-y-3">
            <div>
              <label htmlFor="auth-username" className="block font-semibold text-slate-700 mb-1">
                Account Username / Email
              </label>
              <input
                id="auth-username"
                type="text"
                autoComplete="username"
                value={username}
                onChange={(e) => setUsername(e.target.value)}
                placeholder="user@firm.domain"
                className="w-full px-3 py-2 border border-slate-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-500/20 focus:border-blue-500 text-xs"
              />
            </div>
            <div>
              <label htmlFor="auth-credential" className="block font-semibold text-slate-700 mb-1">
                Password / Credential
              </label>
              <input
                id="auth-credential"
                type="password"
                autoComplete="current-password"
                value={credential}
                onChange={(e) => setCredential(e.target.value)}
                placeholder="Enter account password"
                className="w-full px-3 py-2 border border-slate-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-500/20 focus:border-blue-500 text-xs"
              />
            </div>

            <div className="bg-slate-50 border border-slate-200 rounded-lg p-2.5 text-[11px] text-slate-600 flex items-start gap-2">
              <Lock className="w-3.5 h-3.5 text-slate-500 shrink-0 mt-0.5" />
              <span>
                Firm, role (Partner, Staff, or Taxpayer Client), and case access are verified on the server.
              </span>
            </div>

            <button
              type="submit"
              disabled={isSubmitting}
              className="w-full py-2.5 rounded-lg bg-[#2563EB] hover:bg-blue-700 text-white font-bold transition-colors cursor-pointer disabled:opacity-60 shadow-xs"
            >
              {isSubmitting
                ? isWakingServer
                  ? 'Waking server & verifying...'
                  : 'Verifying Session...'
                : 'Authenticate Backend Session'}
            </button>
            {isSubmitting && isWakingServer && (
              <p className="text-[11px] text-slate-500 text-center">
                Connecting to backend server — first load after idle may take ~20–40 seconds.
              </p>
            )}
          </form>
        </div>
      </div>
    </div>,
    document.body
  )
}
