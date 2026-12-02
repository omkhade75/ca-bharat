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
    <div className="flex h-screen w-full bg-[#F5F7FB] text-slate-900 font-sans overflow-hidden">
      {/* Persistent Left Sidebar (Desktop) + Mobile Drawer */}
      <Sidebar
        isMobileOpen={isMobileMenuOpen}
        onCloseMobile={() => setIsMobileMenuOpen(false)}
      />

      {/* Main Full-Page Content Pane */}
      <div className="flex-1 flex flex-col min-w-0 h-screen overflow-hidden">
        <Topbar onToggleMobileMenu={() => setIsMobileMenuOpen(!isMobileMenuOpen)} />
        <main className="flex-1 overflow-y-auto px-4 sm:px-6 lg:px-8 py-5">
          <div className="max-w-[1440px] mx-auto space-y-5">
            <CustomerWorkspaceBar onOpenGuidedDemo={() => setIsGuidedDemoOpen?.(true)} />
            <Outlet />
          </div>
        </main>
        <GuidedDemoDrawer />
      </div>
    </div>
  )
}
