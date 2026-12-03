import React, { useState } from 'react'
import { NavLink, Link, useLocation } from 'react-router-dom'
import {
  LayoutDashboard,
  Users,
  FileCheck2,
  Scale,
  ClipboardList,
  TrendingUp,
  Settings,
  ChevronDown,
  Building2,
  X,
  Calculator,
  FileOutput,
  UserCog,
  History,
  PanelLeftClose,
  PanelLeftOpen,
} from 'lucide-react'
import { useApp } from '../../context/AppContext'
import { useTheme } from '../../context/ThemeContext'
import Logo, { LogoMark } from '../common/Logo'
import ThemeSwitcher from '../common/ThemeSwitcher'

export default function Sidebar({ isMobileOpen = false, onCloseMobile = () => {} }) {
  const location = useLocation()
  const { isDark } = useTheme()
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
      title: 'Tax Workflow',
      items: [
        {
          to: '/document-intelligence',
          label: 'Documents',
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
          label: 'ITR Studio',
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
      title: 'Advisory',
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
          label: 'Team',
          icon: UserCog,
          match: (p, tab) => p === '/firm-clients' && tab === 'TEAM',
        },
        {
          to: '/settings?tab=audit',
          label: 'Audit History',
          icon: History,
          match: (p, tab) => p === '/settings' && tab === 'AUDIT',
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
        collapsedDesktop ? 'w-[76px]' : 'w-[272px]'
      } relative bg-white dark:bg-[#060607] text-[#10243E] dark:text-[#F5F2EB] flex flex-col h-full border-r border-slate-200/90 dark:border-[#292622] select-none transition-[width] duration-200 overflow-hidden`}
    >
      {/* Brand Header — Click Logo to go Home */}
      <div className={`px-4 py-4 border-b border-slate-200/80 dark:border-[#292622] ${collapsedDesktop ? 'flex flex-col items-center gap-2' : ''}`}>
        <div className="flex items-center justify-between w-full gap-2">
          <Link
            to="/"
            onClick={handleNavClick}
            aria-label="CA Bharat AI Home"
            className="min-w-0 focus:outline-hidden"
          >
            {collapsedDesktop ? (
              <LogoMark size={36} theme="auto" className="hover:scale-105 transition-transform" />
            ) : (
              <Logo size="md" theme="auto" compactSubtitle />
            )}
          </Link>

          <button
            type="button"
            onClick={toggleCollapse}
            className="hidden lg:inline-flex p-1.5 text-[#64748B] hover:text-[#10243E] dark:text-slate-400 dark:hover:text-white rounded-lg hover:bg-slate-100 dark:hover:bg-[#1C1A17] transition-colors cursor-pointer shrink-0"
            aria-label={collapsedDesktop ? 'Expand sidebar' : 'Collapse sidebar'}
            title={collapsedDesktop ? 'Expand sidebar' : 'Collapse sidebar'}
          >
            {collapsedDesktop ? <PanelLeftOpen className="w-4 h-4" /> : <PanelLeftClose className="w-4 h-4" />}
          </button>

          <button
            type="button"
            onClick={onCloseMobile}
            className="lg:hidden p-1.5 text-[#64748B] hover:text-[#10243E] dark:text-slate-400 dark:hover:text-white rounded-lg hover:bg-slate-100 dark:hover:bg-[#1C1A17] transition-colors cursor-pointer"
            aria-label="Close menu"
          >
            <X className="w-5 h-5" />
          </button>
        </div>
      </div>

      {/* Active Customer Context Switcher */}
      {!collapsedDesktop && (
        <div className="px-4 py-3.5 border-b border-slate-200/80 dark:border-[#292622] bg-slate-50/70 dark:bg-[#0D0C0B]">
          <label className="text-[11px] font-bold tracking-wider text-[#64748B] dark:text-[#B6B0A4] uppercase block mb-1.5">
            Active Customer
          </label>
          <div className="relative">
            <select
              aria-label="Sidebar Active Customer"
              value={activeClient?.id || ''}
              onChange={(e) => setActiveClientId(e.target.value)}
              className="w-full bg-white dark:bg-[#191815] text-[#10243E] dark:text-white text-[13px] rounded-xl px-3 py-2.5 border border-slate-200 dark:border-[#3A3730] hover:border-slate-300 dark:hover:border-white/40 focus:outline-hidden focus:ring-2 focus:ring-blue-500/25 dark:focus:ring-white/40 transition-colors appearance-none cursor-pointer pr-8 font-semibold truncate shadow-2xs"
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
            <ChevronDown className="w-4 h-4 text-[#64748B] dark:text-[#EAE6DC] absolute right-2.5 top-3 pointer-events-none" />
          </div>
          {activeClient && (
            <div className="flex items-center justify-between mt-2 text-xs text-[#475569] dark:text-[#EAE6DC]">
              <span className="truncate">{activeClient.category?.split(' - ')[0] || activeClient.category}</span>
              <span className="font-semibold text-[#2563EB] dark:text-[#5EEAD4] shrink-0">
                {activeWorkflowMeta?.sidebarBadge || 'Active'}
              </span>
            </div>
          )}
        </div>
      )}

      {/* Workflow Navigation */}
      <nav aria-label="Primary Sidebar Navigation" className="flex-1 overflow-y-auto px-3 py-4 space-y-5">
        {navSections.map((section) => (
          <div key={section.title} className="space-y-1">
            {!collapsedDesktop ? (
              <div className="px-3 pb-1 text-[11px] font-bold text-[#64748B] dark:text-[#9E978B] tracking-wider uppercase">
                {section.title}
              </div>
            ) : (
              <div className="mx-auto w-6 border-t border-slate-200 dark:border-[#292622] my-2" />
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
                  className={`cb-sidebar-link flex items-center ${
                    collapsedDesktop ? 'justify-center px-2 py-3' : 'justify-between px-3.5 py-2.5'
                  } rounded-xl text-[14px] font-medium transition-colors ${
                    active
                      ? 'cb-sidebar-link-active bg-[#EFF6FF] dark:bg-[#1E1C18] text-[#1D4ED8] dark:text-white font-semibold shadow-2xs dark:shadow-[inset_0_1px_0_rgba(255,250,240,0.14)]'
                      : 'text-[#334155] dark:text-[#D9D3C7]'
                  }`}
                >
                  <div className="flex items-center gap-3 min-w-0">
                    <Icon
                      className={`cb-sidebar-icon w-[18px] h-[18px] shrink-0 ${
                        active
                          ? 'text-[#2563EB] dark:text-white'
                          : 'text-[#64748B] dark:text-[#A6A095]'
                      }`}
                    />
                    {!collapsedDesktop && (
                      <span
                        className={`cb-sidebar-label whitespace-nowrap ${
                          active ? 'text-[#1D4ED8] dark:text-white' : ''
                        }`}
                      >
                        {item.label}
                      </span>
                    )}
                  </div>
                  {!collapsedDesktop && item.badge && (
                    <span
                      className={`text-[11px] px-2 py-0.5 rounded-full font-semibold cb-num ${
                        item.badgeVariant === 'warning'
                          ? 'bg-rose-50 text-rose-700 border border-rose-200 dark:bg-amber-500/20 dark:text-amber-200 dark:border-amber-400/35'
                          : 'bg-slate-100 text-[#10243E] border border-slate-200 dark:bg-[#191815] dark:text-white dark:border-[#3A3730]'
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
      <div className="px-4 py-3.5 border-t border-slate-200/80 dark:border-[#292622] bg-slate-50/70 dark:bg-[#08080A] space-y-2.5">
        {!collapsedDesktop && (
          <div className="lg:hidden">
            <ThemeSwitcher
              variant="segmented"
              showLabels
              surface={isDark ? 'dark-header' : 'light'}
              size="xs"
              className="w-full"
              testId="mobile-sidebar-theme-switcher"
            />
          </div>
        )}
        <div className={`flex items-center ${collapsedDesktop ? 'justify-center' : 'gap-3'}`}>
          <div className="w-9 h-9 rounded-full bg-blue-50 dark:bg-[#1A1916] border border-blue-200/80 dark:border-[#3A3730] flex items-center justify-center text-[#2563EB] dark:text-white shrink-0">
            <Building2 className="w-4 h-4" />
          </div>
          {!collapsedDesktop && (
            <div className="min-w-0 flex-1">
              <p className="text-[13px] font-semibold text-[#10243E] dark:text-white truncate">
                {authSession?.firm_name || firmDetails.firmName}
              </p>
              <p className="text-[11.5px] text-[#64748B] dark:text-slate-400 truncate font-mono">FRN: {firmDetails.registrationNo}</p>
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
