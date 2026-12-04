import React, { useState } from 'react'
import { Outlet, Navigate } from 'react-router-dom'
import { useApp } from '../../context/AppContext'
import Sidebar from './Sidebar'
import Topbar from './Topbar'
import CustomerWorkspaceBar from '../common/CustomerWorkspaceBar'
import GuidedDemoDrawer from '../common/GuidedDemoDrawer'

export default function AppLayout() {
  const [isMobileMenuOpen, setIsMobileMenuOpen] = useState(false)
  const { authSession, setIsGuidedDemoOpen } = useApp()

  // Strict UI Isolation: authenticated CLIENT taxpayers stay inside the dedicated Client Portal
  if (authSession?.role === 'CLIENT') {
    return <Navigate to="/portal" replace />
  }

  return (
    <div className="flex h-dvh w-full bg-[var(--cb-bg)] text-[var(--cb-text)] font-sans overflow-hidden">
      <Sidebar isMobileOpen={isMobileMenuOpen} onCloseMobile={() => setIsMobileMenuOpen(false)} />

      <div className="flex-1 flex flex-col min-w-0 h-dvh overflow-y-auto overscroll-contain relative">
        <Topbar onToggleMobileMenu={() => setIsMobileMenuOpen(!isMobileMenuOpen)} />
        <main className="flex-1 px-3 sm:px-6 lg:px-10 py-3.5 sm:py-6 cb-safe-bottom">
          <div className="max-w-[1720px] mx-auto space-y-4 sm:space-y-5">
            <CustomerWorkspaceBar onOpenGuidedDemo={() => setIsGuidedDemoOpen?.(true)} />
            <Outlet />
          </div>
        </main>
        <GuidedDemoDrawer />
      </div>
    </div>
  )
}
