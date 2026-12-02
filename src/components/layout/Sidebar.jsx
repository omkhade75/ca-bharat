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
import { useTheme } from '../../context/ThemeContext'
import Logo, { LogoMark } from '../common/Logo'
import ThemeSwitcher from '../common/ThemeSwitcher'

const LIGHT_SECTION_ACCENTS = [
  'bg-[#FDE047] ring-2 ring-[#FEF08A]/70', // very soft yellow
  'bg-[#FDA4AF] ring-2 ring-[#FFE4E6]/80', // very soft red/rose
  'bg-[#F9A8D4] ring-2 ring-[#FCE7F3]/80', // very soft pink
  'bg-[#FCD34D] ring-2 ring-[#FEF3C7]/80', // soft warm butter
]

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
      } relative bg-gradient-to-b from-[#FFFDF7] via-white to-[#FFF7FB] dark:from-[#060607] dark:via-[#060607] dark:to-[#060607] text-[#10243E] dark:text-[#F5F2EB] flex flex-col h-full border-r border-rose-100/90 dark:border-[#292622] select-none transition-[width] duration-200 overflow-hidden`}
    >
      {/* Light-mode delicate pastel ambient glints (very light yellow, rose-red & blush pink) */}
      <div
        aria-hidden="true"
        className="pointer-events-none absolute inset-0 dark:hidden"
        style={{
          backgroundImage:
            'radial-gradient(circle at 12% 8%, rgba(254, 240, 138, 0.28), transparent 36%), radial-gradient(circle at 92% 38%, rgba(254, 205, 211, 0.24), transparent 38%), radial-gradient(circle at 22% 92%, rgba(251, 207, 232, 0.26), transparent 38%)',
        }}
      />

      {/* Brand Header */}
      <div className={`relative z-10 p-3.5 border-b border-rose-100/80 dark:border-[#292622] bg-gradient-to-br from-[#FEFCE8]/55 via-white/80 to-[#FDF2F8]/45 dark:from-transparent dark:via-transparent dark:to-transparent ${collapsedDesktop ? 'flex flex-col items-center gap-2' : ''}`}>
        <div className="flex items-center justify-between w-full gap-2">
          {collapsedDesktop ? (
            <LogoMark size={34} theme="auto" />
          ) : (
            <Logo size="md" theme="auto" compactSubtitle />
          )}

          <button
            type="button"
            onClick={toggleCollapse}
            className="hidden lg:inline-flex p-1.5 text-[#64748B] hover:text-[#10243E] dark:text-slate-400 dark:hover:text-white rounded-lg hover:bg-rose-50 dark:hover:bg-[#1C1A17] transition-colors cursor-pointer shrink-0"
            aria-label={collapsedDesktop ? 'Expand sidebar' : 'Collapse sidebar'}
            title={collapsedDesktop ? 'Expand sidebar' : 'Collapse sidebar'}
          >
            {collapsedDesktop ? <PanelLeftOpen className="w-4 h-4" /> : <PanelLeftClose className="w-4 h-4" />}
          </button>

          <button
            type="button"
            onClick={onCloseMobile}
            className="lg:hidden p-1.5 text-[#64748B] hover:text-[#10243E] dark:text-slate-400 dark:hover:text-white rounded-lg hover:bg-rose-50 dark:hover:bg-[#1C1A17] transition-colors cursor-pointer"
            aria-label="Close menu"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        {!collapsedDesktop && (
          <div className="mt-2.5 px-2.5 py-1.5 rounded-lg bg-[#FEFCE8]/90 dark:bg-[#151412] border border-[#FEF08A] dark:border-[#2E2B26] text-[10.5px] text-[#713F12] dark:text-[#EAE6DC] flex items-center justify-between gap-2 shadow-2xs">
            <div className="flex items-center gap-1.5 min-w-0">
              <ShieldCheck className="w-3.5 h-3.5 text-[#E11D48] dark:text-[#10B981] shrink-0" />
              <span className="font-medium truncate">AI assists. Rules calculate. CA decides.</span>
            </div>
          </div>
        )}
      </div>

      {/* Active Customer Context Switcher */}
      {!collapsedDesktop && (
        <div className="relative z-10 p-3 border-b border-rose-100/80 dark:border-[#292622] bg-gradient-to-r from-[#FFFDF7]/90 via-[#FFF1F2]/40 to-[#FDF2F8]/55 dark:from-[#0D0C0B] dark:via-[#0D0C0B] dark:to-[#0D0C0B]">
          <label className="text-[10px] font-semibold tracking-wider text-[#64748B] dark:text-[#B6B0A4] uppercase block mb-1">
            Active Customer
          </label>
          <div className="relative">
            <select
              aria-label="Sidebar Active Customer"
              value={activeClient?.id || ''}
              onChange={(e) => setActiveClientId(e.target.value)}
              className="w-full bg-white dark:bg-[#191815] text-[#10243E] dark:text-white text-xs rounded-lg px-2.5 py-2 border border-rose-200/80 dark:border-[#3A3730] hover:border-rose-300 dark:hover:border-white/40 focus:outline-hidden focus:ring-2 focus:ring-rose-300 dark:focus:ring-white/40 transition-colors appearance-none cursor-pointer pr-7 font-medium truncate shadow-2xs"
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
            <ChevronDown className="w-4 h-4 text-[#64748B] dark:text-[#EAE6DC] absolute right-2 top-2.5 pointer-events-none" />
          </div>
          {activeClient ? (
            <div className="flex items-center justify-between mt-1.5 text-[11px] text-[#475569] dark:text-[#EAE6DC]">
              <span className="truncate">{activeClient.category?.split(' - ')[0] || activeClient.category}</span>
              <span className="font-semibold text-[#BE123C] dark:text-[#5EEAD4] shrink-0">
                {activeWorkflowMeta?.sidebarBadge || 'Active'}
              </span>
            </div>
          ) : (
            <div className="mt-1.5 text-[10.5px] text-[#64748B] dark:text-[#B6B0A4]">Directory empty</div>
          )}
        </div>
      )}

      {/* Workflow Navigation */}
      <nav aria-label="Primary Sidebar Navigation" className="relative z-10 flex-1 overflow-y-auto px-2.5 py-3 space-y-4">
        {navSections.map((section, sectionIdx) => (
          <div key={section.title} className="space-y-1">
            {!collapsedDesktop ? (
              <div className="px-2.5 pb-1 flex items-center gap-2 text-[10px] font-bold text-[#64748B] dark:text-[#9E978B] tracking-wider uppercase">
                <span
                  aria-hidden="true"
                  className={`w-1.5 h-1.5 rounded-full shrink-0 dark:bg-[#57534E] dark:ring-0 ${
                    LIGHT_SECTION_ACCENTS[sectionIdx % LIGHT_SECTION_ACCENTS.length]
                  }`}
                />
                <span className="truncate">{section.title}</span>
              </div>
            ) : (
              <div className="mx-auto w-6 border-t border-rose-200/70 dark:border-[#292622] my-1.5" />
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
                      ? 'bg-gradient-to-r from-[#FEF9C3]/65 via-[#FFE4E6]/75 to-[#FCE7F3]/75 dark:from-[#1E1C18] dark:via-[#1E1C18] dark:to-[#1E1C18] text-[#10243E] dark:text-white font-semibold shadow-2xs dark:shadow-[inset_0_1px_0_rgba(255,250,240,0.14)] border-l-2 border-[#FB7185] dark:border-l-2 dark:border-white'
                      : 'text-[#334155] dark:text-[#D9D3C7] hover:bg-[#FFFBEB]/85 dark:hover:bg-[#151412] hover:text-[#10243E] dark:hover:text-white'
                  }`}
                >
                  <div className="flex items-center gap-2.5 min-w-0">
                    <Icon
                      className={`w-4 h-4 shrink-0 ${
                        active
                          ? 'text-[#E11D48] dark:text-white'
                          : 'text-[#64748B] dark:text-[#A6A095]'
                      }`}
                    />
                    {!collapsedDesktop && <span className="truncate">{item.label}</span>}
                  </div>
                  {!collapsedDesktop && item.badge && (
                    <span
                      className={`text-[10px] px-1.5 py-0.5 rounded-full font-semibold cb-num ${
                        item.badgeVariant === 'warning'
                          ? 'bg-[#FFE4E6] text-[#BE123C] border border-[#FECDD3] dark:bg-amber-500/20 dark:text-amber-200 dark:border-amber-400/35'
                          : 'bg-[#FEF9C3]/85 text-[#854D0E] border border-[#FEF08A] dark:bg-[#191815] dark:text-white dark:border-[#3A3730]'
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

      {/* Firm Profile & Mobile Appearance Footer */}
      <div className="relative z-10 p-3 border-t border-rose-100/80 dark:border-[#292622] bg-gradient-to-r from-[#FEFCE8]/85 via-[#FFF1F2]/65 to-[#FDF2F8]/85 dark:from-[#08080A] dark:via-[#08080A] dark:to-[#08080A] space-y-2.5">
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
        <div className={`flex items-center ${collapsedDesktop ? 'justify-center' : 'gap-2.5'}`}>
          <div className="w-8 h-8 rounded-full bg-[#FFF1F2] dark:bg-[#1A1916] border border-[#FECDD3] dark:border-[#3A3730] flex items-center justify-center text-[#E11D48] dark:text-white shrink-0 shadow-2xs">
            <Building2 className="w-4 h-4" />
          </div>
          {!collapsedDesktop && (
            <div className="min-w-0 flex-1">
              <p className="text-xs font-semibold text-[#10243E] dark:text-white truncate">
                {authSession?.firm_name || firmDetails.firmName}
              </p>
              <p className="text-[11px] text-[#64748B] dark:text-slate-400 truncate font-mono">FRN: {firmDetails.registrationNo}</p>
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
