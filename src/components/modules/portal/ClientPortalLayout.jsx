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
    <div className="min-h-screen bg-[#F5F7FB] text-[#172B45] flex flex-col font-sans">
      <header className="h-16 bg-white border-b border-[#E2E8F0] px-4 sm:px-8 flex items-center justify-between gap-4 sticky top-0 z-20">
        <div className="flex items-center gap-3 min-w-0">
          <Link to="/" className="shrink-0">
            <Logo size="md" theme="light" compactSubtitle />
          </Link>
          <span className="hidden sm:inline-flex items-center gap-1.5 text-[11px] font-semibold px-2.5 py-1 rounded-full bg-teal-50 text-[#0D9488] border border-teal-200 whitespace-nowrap">
            <UserCheck className="w-3.5 h-3.5" />
            <span>Client Self-Service Portal</span>
          </span>
        </div>

        <div className="flex items-center gap-2.5 shrink-0">
          {authSession?.role === 'CLIENT' && (
            <div className="hidden md:flex items-center gap-2 px-3 py-1.5 rounded-lg bg-[#F5F7FB] border border-[#E2E8F0] text-xs">
              <ShieldCheck className="w-3.5 h-3.5 text-[#10B981] shrink-0" />
              <span className="font-semibold text-[#10243E]">{authSession.actor_name}</span>
              {authSession.firm_name && <span className="text-[#64748B]">• {authSession.firm_name}</span>}
            </div>
          )}

          <Link
            to="/"
            className="px-3 py-1.5 rounded-lg border border-[#E2E8F0] bg-white hover:bg-[#F5F7FB] text-[#172B45] text-xs font-semibold inline-flex items-center gap-1.5 transition-colors whitespace-nowrap"
          >
            <Globe className="w-3.5 h-3.5 text-[#64748B]" />
            <span>Landing Page</span>
          </Link>

          {authSession?.access_token && (
            <button
              type="button"
              onClick={handleSignOut}
              className="px-3 py-1.5 rounded-lg border border-[#E2E8F0] bg-white hover:bg-red-50 hover:border-red-200 hover:text-[#DC2626] text-[#172B45] text-xs font-semibold inline-flex items-center gap-1.5 transition-colors cursor-pointer whitespace-nowrap"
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
