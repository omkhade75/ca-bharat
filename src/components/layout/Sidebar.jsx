import React, { useState } from 'react'
import { NavLink, Link, useLocation, useNavigate } from 'react-router-dom'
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
  PanelLeftClose,
  PanelLeftOpen,
  LogOut,
} from 'lucide-react'
import { useApp } from '../../context/AppContext'
import { useTheme } from '../../context/ThemeContext'
import Logo, { LogoMark } from '../common/Logo'
import ThemeSwitcher from '../common/ThemeSwitcher'

export default function Sidebar({ isMobileOpen = false, onCloseMobile = () => {} }) {
  const location = useLocation()
  const navigate = useNavigate()
  const { isDark } = useTheme()
  const {
    clients,
    activeClient,
    setActiveClientId,
    firmDetails,
    activeWorkflowMeta,
    authSession,
    signOutBackendSession,
  } = useApp()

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
          stepNum: '01',
          label: 'Documents',
          icon: FileCheck2,
          match: (p) => p === '/document-intelligence',
        },
        {
          to: '/tax-reconciliation?tab=RECONCILIATION',
          stepNum: '02',
          label: 'Financial Review',
          icon: Scale,
          badge: activeClient?.discrepancyCount > 0 ? `${activeClient.discrepancyCount}` : null,
          badgeVariant: 'warning',
          match: (p, tab) => p === '/tax-reconciliation' && (!tab || tab === 'RECONCILIATION' || tab === 'ITR_SELECTION'),
        },
        {
          to: '/tax-reconciliation?tab=OPTIMIZER',
          stepNum: '03',
          label: 'Tax Computation',
          icon: Calculator,
          match: (p, tab) => p === '/tax-reconciliation' && tab === 'OPTIMIZER',
        },
        {
          to: '/itr-workbench',
          stepNum: '04',
          label: 'ITR Studio',
          icon: ClipboardList,
          match: (p, tab) => p === '/itr-workbench' || (p === '/tax-reconciliation' && tab === 'ITR_WORKBENCH'),
        },
        {
          to: '/tax-reconciliation?tab=CA_SIGN_OFF',
          stepNum: '05',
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
          match: (p) => p === '/settings',
        },
        {
          to: '/firm-clients?tab=TEAM',
          label: 'Team',
          icon: UserCog,
          match: (p, tab) => p === '/firm-clients' && tab === 'TEAM',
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
      } relative bg-white dark:bg-[#0B080A] text-[#10243E] dark:text-[#FAF5F0] flex flex-col h-full border-r border-slate-200/90 dark:border-[#33242D] select-none transition-[width] duration-200 overflow-hidden`}
    >
      {/* Brand Header — Click Logo to go Home */}
      <div className={`px-4 py-4 border-b border-slate-200/80 dark:border-[#33242D] ${collapsedDesktop ? 'flex flex-col items-center gap-2' : ''}`}>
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
        <div className="px-4 py-3.5 border-b border-slate-200/80 dark:border-[#33242D] bg-slate-50/70 dark:bg-[#140E12]">
          <label className="text-[11px] font-bold tracking-wider text-[#64748B] dark:text-[#B5A39D] uppercase block mb-1.5">
            Active Customer
          </label>
          <div className="relative">
            <select
              aria-label="Sidebar Active Customer"
              value={activeClient?.id || ''}
              onChange={(e) => setActiveClientId(e.target.value)}
              className="w-full bg-white dark:bg-[#1E151B] text-[#10243E] dark:text-[#FAF5F0] text-[13px] rounded-xl px-3 py-2.5 border border-slate-200 dark:border-[#44313C] hover:border-slate-300 dark:hover:border-[#A78BFA]/55 focus:outline-hidden focus:ring-2 focus:ring-blue-500/25 dark:focus:ring-[#A78BFA]/35 transition-colors appearance-none cursor-pointer pr-8 font-semibold truncate shadow-2xs"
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
            <ChevronDown className="w-4 h-4 text-[#64748B] dark:text-[#E6DBD5] absolute right-2.5 top-3 pointer-events-none" />
          </div>
          {activeClient && (
            <div className="flex items-center justify-between mt-2 text-xs text-[#475569] dark:text-[#E6DBD5]">
              <span className="truncate">{activeClient.category?.split(' - ')[0] || activeClient.category}</span>
              <span className="font-semibold text-[#2563EB] dark:text-[#D8A47F] shrink-0">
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
              <div className="px-3 pb-1 text-[11px] font-bold text-[#64748B] dark:text-[#9D8A84] tracking-wider uppercase">
                {section.title}
              </div>
            ) : (
              <div className="mx-auto w-6 border-t border-slate-200 dark:border-[#33242D] my-2" />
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
                      ? 'cb-sidebar-link-active bg-[#EFF6FF] dark:bg-[#22171E] dark:border dark:border-[#4D3744] text-[#1D4ED8] dark:text-[#FAF5F0] font-semibold shadow-2xs dark:shadow-[inset_0_1px_0_rgba(248,232,214,0.14)]'
                      : 'text-[#334155] dark:text-[#DFD2CC]'
                  }`}
                >
                  <div className="flex items-center gap-3 min-w-0">
                    <Icon
                      className={`cb-sidebar-icon w-[18px] h-[18px] shrink-0 ${
                        active
                          ? 'text-[#2563EB] dark:text-[#C4B5FD]'
                          : 'text-[#64748B] dark:text-[#9D8A84]'
                      }`}
                    />
                    {!collapsedDesktop && (
                      <div className="flex items-center gap-2 min-w-0">
                        {item.stepNum && (
                          <span
                            className={`text-[10px] font-mono font-bold px-1.5 py-0.5 rounded ${
                              active
                                ? 'bg-blue-100 text-[#1D4ED8] dark:bg-[#8B5CF6]/25 dark:text-[#DDD6FE]'
                                : 'bg-slate-100 text-slate-500 dark:bg-[#1E151B] dark:text-[#9D8A84]'
                            }`}
                          >
                            {item.stepNum}
                          </span>
                        )}
                        <span
                          className={`cb-sidebar-label whitespace-nowrap ${
                            active
                              ? 'text-[#1D4ED8] dark:text-[#FAF5F0]'
                              : 'text-[#334155] dark:text-[#DFD2CC]'
                          }`}
                        >
                          {item.label}
                        </span>
                      </div>
                    )}
                  </div>
                  {!collapsedDesktop && item.badge && (
                    <span
                      className={`text-[11px] px-2 py-0.5 rounded-full font-semibold cb-num ${
                        item.badgeVariant === 'warning'
                          ? 'bg-rose-50 text-rose-700 border border-rose-200 dark:bg-amber-500/20 dark:text-amber-200 dark:border-amber-400/35'
                          : 'bg-slate-100 text-[#10243E] border border-slate-200 dark:bg-[#2A1D26] dark:text-[#E6DBD5] dark:border-[#4D3744]'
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
      <div className="px-4 py-3.5 border-t border-slate-200/80 dark:border-[#33242D] bg-slate-50/70 dark:bg-[#0E0A0C] space-y-2.5">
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
        <div className={`flex items-center ${collapsedDesktop ? 'flex-col gap-2' : 'gap-3'}`}>
          <div className="w-9 h-9 rounded-full bg-blue-50 dark:bg-[#22171E] border border-blue-200/80 dark:border-[#4D3744] flex items-center justify-center text-[#2563EB] dark:text-[#C4B5FD] shrink-0">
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
          {authSession?.access_token && signOutBackendSession && (
            <button
              type="button"
              data-testid="sidebar-signout-btn"
              onClick={() => {
                signOutBackendSession()
                handleNavClick()
                navigate('/')
              }}
              title="Sign Out"
              aria-label="Sign Out"
              className={`rounded-lg border border-slate-200 dark:border-[#44313C] bg-white dark:bg-[#1E151B] hover:bg-rose-50 hover:text-rose-700 hover:border-rose-200 dark:hover:bg-rose-500/15 dark:hover:text-rose-300 text-[#64748B] dark:text-[#B5A39D] transition-colors cursor-pointer shrink-0 ${
                collapsedDesktop ? 'p-2' : 'px-2.5 py-1.5 inline-flex items-center gap-1.5 text-xs font-semibold'
              }`}
            >
              <LogOut className="w-3.5 h-3.5 shrink-0" />
              {!collapsedDesktop && <span>Sign Out</span>}
            </button>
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
          <div className="fixed inset-0 bg-[#10243E]/60 dark:bg-[#0E0A0C]/75 backdrop-blur-[2px]" onClick={onCloseMobile} />
          <div className="relative z-10 animate-in slide-in-from-left duration-200">
            {renderSidebarContent(false)}
          </div>
        </div>
      )}
    </>
  )
}
