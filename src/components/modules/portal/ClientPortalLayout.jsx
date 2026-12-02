import React from 'react'
import { Link, Outlet, useNavigate } from 'react-router-dom'
import { ShieldCheck, LogOut, Globe, UserCheck } from 'lucide-react'
import { useApp } from '../../../context/AppContext'
import Logo from '../../common/Logo'

export default function ClientPortalLayout() {
  const { authSession, signOutBackendSession } = useApp()
  const navigate = useNavigate()

  const handleSignOut = () => {
    signOutBackendSession()
    navigate('/portal')
  }

  return (
    <div className="min-h-screen bg-slate-50 text-slate-900 flex flex-col font-sans">
      <header className="h-16 bg-white border-b border-slate-200 px-4 sm:px-8 flex items-center justify-between gap-4 sticky top-0 z-20">
        <div className="flex items-center gap-3 min-w-0">
          <Link to="/" className="shrink-0">
            <Logo size="md" theme="light" />
          </Link>
          <span className="hidden sm:inline-flex items-center gap-1.5 text-[11px] font-semibold px-2.5 py-1 rounded-full bg-slate-100 text-slate-700 border border-slate-200 whitespace-nowrap">
            <UserCheck className="w-3.5 h-3.5 text-emerald-600" />
            <span>Client Self-Service Portal</span>
          </span>
        </div>

        <div className="flex items-center gap-2.5 shrink-0">
          {authSession?.role === 'CLIENT' && (
            <div className="hidden md:flex items-center gap-2 px-3 py-1.5 rounded-lg bg-slate-50 border border-slate-200 text-xs">
              <ShieldCheck className="w-3.5 h-3.5 text-emerald-600 shrink-0" />
              <span className="font-semibold text-slate-800">{authSession.actor_name}</span>
              {authSession.firm_name && (
                <span className="text-slate-400">• {authSession.firm_name}</span>
              )}
            </div>
          )}

          <Link
            to="/"
            className="px-3 py-1.5 rounded-lg border border-slate-200 bg-white hover:bg-slate-50 text-slate-700 text-xs font-semibold inline-flex items-center gap-1.5 transition-colors whitespace-nowrap"
          >
            <Globe className="w-3.5 h-3.5 text-slate-500" />
            <span>Landing Page</span>
          </Link>

          {authSession?.access_token && (
            <button
              type="button"
              onClick={handleSignOut}
              className="px-3 py-1.5 rounded-lg border border-slate-200 bg-white hover:bg-rose-50 hover:border-rose-200 hover:text-rose-700 text-slate-700 text-xs font-semibold inline-flex items-center gap-1.5 transition-colors cursor-pointer whitespace-nowrap"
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
