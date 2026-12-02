import React, { useState } from 'react'
import { NavLink, useLocation } from 'react-router-dom'
import {
  LayoutDashboard,
  Users,
  FileCheck2,
  Scale,
  ClipboardList,
  TrendingUp,
  Settings,
  ShieldCheck,
  ChevronDown,
  Building2,
  X,
  Globe,
  Calculator,
  FileOutput,
  UserCog,
  History,
  PanelLeftClose,
  PanelLeftOpen,
} from 'lucide-react'
import { useApp } from '../../context/AppContext'
import Logo, { LogoMark } from '../common/Logo'

export default function Sidebar({ isMobileOpen = false, onCloseMobile = () => {} }) {
  const location = useLocation()
  const { clients, activeClient, setActiveClientId, firmDetails, activeWorkflowMeta, authSession } = useApp()

  const [isCollapsed, setIsCollapsed] = useState(() => {
    try {
      return window.localStorage.getItem('ca_bharat_sidebar_collapsed') === 'true'
    } catch {
      return false
    }
  })

  const toggleCollapse = () => {
    setIsCollapsed((prev) => {
      const next = !prev
      try {
        window.localStorage.setItem('ca_bharat_sidebar_collapsed', String(next))
      } catch {
        // ignore
      }
      return next
    })
  }

  const queryParams = new URLSearchParams(location.search)
  const currentTab = (queryParams.get('tab') || '').toUpperCase()

  const isNavItemActive = (item) => {
    if (item.match) return item.match(location.pathname, currentTab)
    const [basePath] = item.to.split('?')
    return location.pathname === basePath
  }

  const navSections = [
    {
      title: 'Practice',
      items: [
        {
          to: '/dashboard',
          label: 'Overview',
          icon: LayoutDashboard,
          match: (p) => p === '/dashboard' || p === '/ca/dashboard',
        },
        {
          to: '/firm-clients?tab=CLIENTS',
          label: 'Customers',
          icon: Users,
          badge: `${clients.length}`,
          badgeVariant: 'neutral',
          match: (p, tab) => p === '/firm-clients' && tab !== 'TEAM',
        },
      ],
    },
    {
      title: 'Tax Intelligence · Engine 1',
      items: [
        {
          to: '/document-intelligence',
          label: 'Document Intelligence',
          icon: FileCheck2,
          match: (p) => p === '/document-intelligence',
        },
        {
          to: '/tax-reconciliation?tab=RECONCILIATION',
          label: 'Financial Review',
          icon: Scale,
          badge: activeClient?.discrepancyCount > 0 ? `${activeClient.discrepancyCount}` : null,
          badgeVariant: 'warning',
          match: (p, tab) => p === '/tax-reconciliation' && (!tab || tab === 'RECONCILIATION' || tab === 'ITR_SELECTION'),
        },
        {
          to: '/tax-reconciliation?tab=OPTIMIZER',
          label: 'Tax Computation',
          icon: Calculator,
          match: (p, tab) => p === '/tax-reconciliation' && tab === 'OPTIMIZER',
        },
        {
          to: '/itr-workbench',
          label: 'ITR Preparation Studio',
          icon: ClipboardList,
          match: (p, tab) => p === '/itr-workbench' || (p === '/tax-reconciliation' && tab === 'ITR_WORKBENCH'),
        },
        {
          to: '/tax-reconciliation?tab=CA_SIGN_OFF',
          label: 'Filing & Reports',
          icon: FileOutput,
          match: (p, tab) => p === '/tax-reconciliation' && tab === 'CA_SIGN_OFF',
        },
      ],
    },
    {
      title: 'Financial Intelligence · Engine 2',
      items: [
        {
          to: '/insights-delivery',
          label: 'Financial Insights',
          icon: TrendingUp,
          match: (p) => p === '/insights-delivery',
        },
      ],
    },
    {
      title: 'Administration',
      items: [
        {
          to: '/settings',
          label: 'Firm Settings',
          icon: Settings,
          match: (p, tab) => p === '/settings' && tab !== 'AUDIT',
        },
        {
          to: '/firm-clients?tab=TEAM',
          label: 'Staff Management',
          icon: UserCog,
          match: (p, tab) => p === '/firm-clients' && tab === 'TEAM',
        },
        {
          to: '/settings?tab=audit',
          label: 'Audit History',
          icon: History,
          match: (p, tab) => p === '/settings' && tab === 'AUDIT',
        },
        {
          to: '/',
          label: 'Workflow Home',
          icon: Globe,
          match: (p) => p === '/' || p === '/workflow' || p === '/landing',
        },
      ],
    },
  ]

  const handleNavClick = () => {
    if (window.innerWidth < 1024) {
      onCloseMobile()
    }
  }

  const renderSidebarContent = (collapsedDesktop = false) => (
    <div
      className={`${
        collapsedDesktop ? 'w-[74px]' : 'w-64'
      } bg-[#10243E] text-slate-200 flex flex-col h-full border-r border-[#17375B] select-none transition-[width] duration-200`}
    >
      {/* Brand Header */}
      <div className={`p-3.5 border-b border-[#17375B] ${collapsedDesktop ? 'flex flex-col items-center gap-2' : ''}`}>
        <div className="flex items-center justify-between w-full gap-2">
          {collapsedDesktop ? (
            <LogoMark size={34} theme="dark" />
          ) : (
            <Logo size="md" theme="dark" compactSubtitle />
          )}

          <button
            type="button"
            onClick={toggleCollapse}
            className="hidden lg:inline-flex p-1.5 text-slate-400 hover:text-white rounded-lg hover:bg-[#17375B] transition-colors cursor-pointer shrink-0"
            aria-label={collapsedDesktop ? 'Expand sidebar' : 'Collapse sidebar'}
            title={collapsedDesktop ? 'Expand sidebar' : 'Collapse sidebar'}
          >
            {collapsedDesktop ? <PanelLeftOpen className="w-4 h-4" /> : <PanelLeftClose className="w-4 h-4" />}
          </button>

          <button
            type="button"
            onClick={onCloseMobile}
            className="lg:hidden p-1.5 text-slate-400 hover:text-white rounded-lg hover:bg-[#17375B] transition-colors cursor-pointer"
            aria-label="Close menu"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        {!collapsedDesktop && (
          <div className="mt-2.5 px-2.5 py-1.5 rounded-lg bg-[#17375B]/80 border border-[#244B78] text-[10.5px] text-slate-200 flex items-center justify-between gap-2">
            <div className="flex items-center gap-1.5 min-w-0">
              <ShieldCheck className="w-3.5 h-3.5 text-[#10B981] shrink-0" />
              <span className="font-medium truncate">AI assists. Rules calculate. CA decides.</span>
            </div>
          </div>
        )}
      </div>

      {/* Active Customer Context Switcher */}
      {!collapsedDesktop && (
        <div className="p-3 border-b border-[#17375B] bg-[#0B1A2E]/60">
          <label className="text-[10px] font-semibold tracking-wider text-slate-400 uppercase block mb-1">
            Active Customer
          </label>
          <div className="relative">
            <select
              aria-label="Sidebar Active Customer"
              value={activeClient?.id || ''}
              onChange={(e) => setActiveClientId(e.target.value)}
              className="w-full bg-[#17375B] text-white text-xs rounded-lg px-2.5 py-2 border border-[#2B4C7E] hover:border-blue-400/50 focus:outline-hidden focus:ring-2 focus:ring-[#2563EB] transition-colors appearance-none cursor-pointer pr-7 font-medium truncate"
            >
              {clients.length === 0 ? (
                <option value="">No Active Customer</option>
              ) : (
                clients.map((client) => (
                  <option key={client.id} value={client.id}>
                    {client.name} ({client.pan}) - {client.activeAY || 'AY 2026-27'}
                  </option>
                ))
              )}
            </select>
            <ChevronDown className="w-4 h-4 text-slate-300 absolute right-2 top-2.5 pointer-events-none" />
          </div>
          {activeClient ? (
            <div className="flex items-center justify-between mt-1.5 text-[11px] text-slate-300">
              <span className="truncate">{activeClient.category?.split(' - ')[0] || activeClient.category}</span>
              <span className="font-semibold text-teal-300 shrink-0">
                {activeWorkflowMeta?.sidebarBadge || 'Active'}
              </span>
            </div>
          ) : (
            <div className="mt-1.5 text-[10.5px] text-slate-400">Directory empty</div>
          )}
        </div>
      )}

      {/* Workflow Navigation */}
      <nav aria-label="Primary Sidebar Navigation" className="flex-1 overflow-y-auto px-2.5 py-3 space-y-4">
        {navSections.map((section) => (
          <div key={section.title} className="space-y-1">
            {!collapsedDesktop ? (
              <div className="px-2.5 pb-1 text-[10px] font-bold text-slate-400 tracking-wider uppercase">
                {section.title}
              </div>
            ) : (
              <div className="mx-auto w-6 border-t border-[#17375B] my-1.5" />
            )}

            {section.items.map((item) => {
              const Icon = item.icon
              const active = isNavItemActive(item)
              return (
                <NavLink
                  key={item.to}
                  to={item.to}
                  onClick={handleNavClick}
                  title={collapsedDesktop ? item.label : undefined}
                  className={`flex items-center ${
                    collapsedDesktop ? 'justify-center px-2 py-2.5' : 'justify-between px-3 py-2'
                  } rounded-lg text-xs font-medium transition-colors ${
                    active
                      ? 'bg-[#17375B] text-white font-semibold shadow-xs border-l-2 border-[#0D9488]'
                      : 'text-slate-300 hover:bg-[#17375B]/55 hover:text-white'
                  }`}
                >
                  <div className="flex items-center gap-2.5 min-w-0">
                    <Icon className={`w-4 h-4 shrink-0 ${active ? 'text-[#2DD4BF]' : 'text-slate-400'}`} />
                    {!collapsedDesktop && <span className="truncate">{item.label}</span>}
                  </div>
                  {!collapsedDesktop && item.badge && (
                    <span
                      className={`text-[10px] px-1.5 py-0.5 rounded-full font-semibold cb-num ${
                        item.badgeVariant === 'warning'
                          ? 'bg-amber-500/20 text-amber-200 border border-amber-400/35'
                          : 'bg-[#10243E] text-slate-200 border border-[#2B4C7E]'
                      }`}
                    >
                      {item.badge}
                    </span>
                  )}
                </NavLink>
              )
            })}
          </div>
        ))}
      </nav>

      {/* Firm Profile Footer */}
      <div className="p-3 border-t border-[#17375B] bg-[#0B1A2E]/80">
        <div className={`flex items-center ${collapsedDesktop ? 'justify-center' : 'gap-2.5'}`}>
          <div className="w-8 h-8 rounded-full bg-[#17375B] border border-[#2B4C7E] flex items-center justify-center text-[#2DD4BF] shrink-0">
            <Building2 className="w-4 h-4" />
          </div>
          {!collapsedDesktop && (
            <div className="min-w-0 flex-1">
              <p className="text-xs font-semibold text-white truncate">
                {authSession?.firm_name || firmDetails.firmName}
              </p>
              <p className="text-[11px] text-slate-400 truncate font-mono">FRN: {firmDetails.registrationNo}</p>
            </div>
          )}
        </div>
      </div>
    </div>
  )

  return (
    <>
      <aside className="hidden lg:flex shrink-0 h-screen sticky top-0 z-30">
        {renderSidebarContent(isCollapsed)}
      </aside>

      {isMobileOpen && (
        <div className="fixed inset-0 z-50 lg:hidden flex">
          <div className="fixed inset-0 bg-[#10243E]/60 backdrop-blur-[2px]" onClick={onCloseMobile} />
          <div className="relative z-10 animate-in slide-in-from-left duration-200">
            {renderSidebarContent(false)}
          </div>
        </div>
      )}
    </>
  )
}
