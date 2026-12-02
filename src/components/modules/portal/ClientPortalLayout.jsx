import React from 'react'
import { Link, Outlet, useNavigate } from 'react-router-dom'
import { ShieldCheck, LogOut, Globe, UserCheck } from 'lucide-react'
import { useApp } from '../../../context/AppContext'
import Logo from '../../common/Logo'
import ThemeSwitcher from '../../common/ThemeSwitcher'

export default function ClientPortalLayout() {
  const { authSession, signOutBackendSession } = useApp()
  const navigate = useNavigate()

  const handleSignOut = () => {
    signOutBackendSession()
    navigate('/portal')
  }

  return (
    <div className="min-h-screen bg-[var(--cb-bg)] text-[var(--cb-text)] flex flex-col font-sans">
      <header className="h-16 bg-[var(--cb-card)] border-b border-[var(--cb-border)] px-4 sm:px-8 flex items-center justify-between gap-3 sticky top-0 z-20">
        <div className="flex items-center gap-3 min-w-0">
          <Link to="/" className="shrink-0">
            <Logo size="md" theme="auto" compactSubtitle />
          </Link>
          <span className="hidden sm:inline-flex items-center gap-1.5 text-[11px] font-semibold px-2.5 py-1 rounded-full bg-teal-50 text-[#0D9488] border border-teal-200 dark:bg-[#5EEAD4]/15 dark:text-[#5EEAD4] dark:border-[#5EEAD4]/35 whitespace-nowrap">
            <UserCheck className="w-3.5 h-3.5" />
            <span>Client Self-Service Portal</span>
          </span>
        </div>

        <div className="flex items-center gap-2 shrink-0">
          {authSession?.role === 'CLIENT' && (
            <div className="hidden md:flex items-center gap-2 px-3 py-1.5 rounded-lg bg-[var(--cb-bg-subtle)] border border-[var(--cb-border)] text-xs">
              <ShieldCheck className="w-3.5 h-3.5 text-[#10B981] shrink-0" />
              <span className="font-semibold text-[var(--cb-text)]">{authSession.actor_name}</span>
              {authSession.firm_name && <span className="text-[var(--cb-text-secondary)]">• {authSession.firm_name}</span>}
            </div>
          )}

          <div className="hidden sm:block">
            <ThemeSwitcher variant="segmented" size="xs" testId="portal-theme-switcher" />
          </div>
          <div className="sm:hidden">
            <ThemeSwitcher variant="dropdown" size="xs" testId="portal-theme-switcher-mobile" />
          </div>

          <Link
            to="/"
            className="px-3 py-1.5 rounded-lg border border-[var(--cb-border)] bg-[var(--cb-card)] hover:bg-[var(--cb-bg-subtle)] text-[var(--cb-text)] text-xs font-semibold inline-flex items-center gap-1.5 transition-colors whitespace-nowrap"
          >
            <Globe className="w-3.5 h-3.5 text-[var(--cb-text-secondary)]" />
            <span className="hidden xs:inline sm:inline">Landing Page</span>
          </Link>

          {authSession?.access_token && (
            <button
              type="button"
              onClick={handleSignOut}
              className="px-3 py-1.5 rounded-lg border border-[var(--cb-border)] bg-[var(--cb-card)] hover:bg-[var(--cb-error-bg)] hover:border-[var(--cb-error-border)] hover:text-[var(--cb-error-text)] text-[var(--cb-text)] text-xs font-semibold inline-flex items-center gap-1.5 transition-colors cursor-pointer whitespace-nowrap"
            >
              <LogOut className="w-3.5 h-3.5" />
              <span>Sign Out</span>
            </button>
          )}
        </div>
      </header>

      <main className="flex-1 px-4 sm:px-8 py-6">
        <div className="max-w-5xl mx-auto space-y-6">
          <Outlet />
        </div>
      </main>
    </div>
  )
}
