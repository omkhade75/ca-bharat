import React, { useEffect, useRef, useState } from 'react'
import { Sun, Moon, Check, ChevronDown } from 'lucide-react'
import { useTheme } from '../../context/ThemeContext'

const THEME_OPTIONS = [
  {
    id: 'light',
    label: 'Light',
    fullLabel: 'Light Mode',
    description: 'Bright fintech canvas',
    icon: Sun,
  },
  {
    id: 'dark',
    label: 'Dark',
    fullLabel: 'Dark Mode',
    description: 'Obsidian satin theme',
    icon: Moon,
  },
]

/**
 * Compact, accessible Light / Dark theme switcher.
 * Supports:
 * - variant="segmented": 1-click pill with Sun / Moon buttons (with optional text labels)
 * - variant="dropdown": ultra-compact menu button for tight mobile or modal headers
 */
export default function ThemeSwitcher({
  variant = 'segmented',
  showLabels = false,
  surface = 'auto', // 'auto' | 'dark-header'
  size = 'sm', // 'xs' | 'sm'
  className = '',
  testId = 'theme-switcher',
}) {
  const { setThemePreference, resolvedTheme } = useTheme()
  const [open, setOpen] = useState(false)
  const containerRef = useRef(null)

  useEffect(() => {
    if (!open || variant !== 'dropdown') return undefined
    const handleOutside = (event) => {
      if (containerRef.current && !containerRef.current.contains(event.target)) {
        setOpen(false)
      }
    }
    const handleKey = (event) => {
      if (event.key === 'Escape') {
        setOpen(false)
      }
    }
    document.addEventListener('mousedown', handleOutside)
    window.addEventListener('keydown', handleKey)
    return () => {
      document.removeEventListener('mousedown', handleOutside)
      window.removeEventListener('keydown', handleKey)
    }
  }, [open, variant])

  const activeThemeId = resolvedTheme === 'dark' ? 'dark' : 'light'
  const activeOption = THEME_OPTIONS.find((o) => o.id === activeThemeId) || THEME_OPTIONS[0]
  const ActiveIcon = activeOption.icon
  const isDarkSurface = surface === 'dark-header'

  if (variant === 'dropdown') {
    return (
      <div className={`relative inline-block ${className}`} ref={containerRef} data-testid={testId}>
        <button
          type="button"
          onClick={() => setOpen((prev) => !prev)}
          aria-haspopup="menu"
          aria-expanded={open}
          aria-label={`Appearance theme: ${activeOption.fullLabel}`}
          title={`Theme: ${activeOption.fullLabel}`}
          className={`inline-flex items-center gap-1.5 rounded-lg border font-semibold cursor-pointer transition-colors ${
            size === 'xs' ? 'px-2 py-1 text-[11px]' : 'px-2.5 py-1.5 text-xs'
          } ${
            isDarkSurface
              ? 'bg-[#17375B]/80 hover:bg-[#1E436E] border-[#2B4C7E] text-slate-100'
              : 'bg-[var(--cb-bg-subtle)] hover:bg-[var(--cb-surface-elevated)] border-[var(--cb-border)] text-[var(--cb-text)]'
          }`}
        >
          <ActiveIcon
            className={`w-3.5 h-3.5 shrink-0 ${
              resolvedTheme === 'dark' ? 'text-[#C4B5FD]' : 'text-[#2563EB]'
            }`}
          />
          {showLabels && <span className="hidden sm:inline">{activeOption.label}</span>}
          <ChevronDown className="w-3 h-3 opacity-70 shrink-0" />
        </button>

        {open && (
          <div
            role="menu"
            aria-label="Choose appearance theme"
            className="absolute right-0 mt-1.5 w-44 rounded-xl border border-[var(--cb-border)] bg-[var(--cb-card)] text-[var(--cb-text)] shadow-xl py-1.5 z-50"
          >
            <div className="px-3 py-1 text-[10px] font-bold uppercase tracking-wider text-[var(--cb-text-muted)]">
              Appearance
            </div>
            {THEME_OPTIONS.map((opt) => {
              const Icon = opt.icon
              const isSelected = activeThemeId === opt.id
              return (
                <button
                  key={opt.id}
                  type="button"
                  role="menuitemradio"
                  aria-checked={isSelected}
                  data-testid={`theme-option-${opt.id}`}
                  onClick={() => {
                    setThemePreference(opt.id)
                    setOpen(false)
                  }}
                  className={`w-full px-3 py-2 text-left text-xs flex items-center justify-between gap-2 transition-colors cursor-pointer ${
                    isSelected
                      ? 'bg-[var(--cb-info-bg)] text-[var(--cb-info-text)] font-semibold'
                      : 'text-[var(--cb-text)] hover:bg-[var(--cb-bg-subtle)]'
                  }`}
                >
                  <span className="flex items-center gap-2 min-w-0">
                    <Icon className="w-3.5 h-3.5 shrink-0" />
                    <span className="truncate">{opt.fullLabel}</span>
                  </span>
                  {isSelected && <Check className="w-3.5 h-3.5 shrink-0" />}
                </button>
              )
            })}
          </div>
        )}
      </div>
    )
  }

  return (
    <div
      role="group"
      aria-label="Appearance theme selector"
      data-testid={testId}
      className={`inline-flex items-center rounded-xl border p-0.5 ${
        isDarkSurface
          ? 'bg-[#171115]/90 border-[#4A3542]'
          : 'bg-[var(--cb-bg-subtle)] border-[var(--cb-border)]'
      } ${className}`}
    >
      {THEME_OPTIONS.map((opt) => {
        const Icon = opt.icon
        const isSelected = activeThemeId === opt.id
        const titleText = opt.fullLabel

        return (
          <button
            key={opt.id}
            type="button"
            data-testid={`theme-option-${opt.id}`}
            aria-label={titleText}
            aria-pressed={isSelected}
            title={titleText}
            onClick={() => setThemePreference(opt.id)}
            className={`inline-flex items-center justify-center gap-1.5 rounded-lg font-semibold transition-all cursor-pointer ${
              showLabels
                ? 'flex-1 px-2.5 py-1.5 text-xs'
                : size === 'xs'
                  ? 'px-1.5 py-1 text-[11px]'
                  : 'px-2 py-1.5 text-xs'
            } ${
              isSelected
                ? isDarkSurface
                  ? 'bg-[#8B5CF6] text-white shadow-xs'
                  : 'bg-[var(--cb-card)] dark:bg-[#8B5CF6] text-[var(--cb-text)] dark:text-white border border-[var(--cb-border)] dark:border-[#A78BFA]/50 shadow-2xs'
                : isDarkSurface
                  ? 'text-[#E6DBD5] hover:text-white hover:bg-white/10 border border-transparent'
                  : 'text-[var(--cb-text-secondary)] hover:text-[var(--cb-text)] border border-transparent'
            }`}
          >
            <Icon
              className={`w-3.5 h-3.5 shrink-0 ${
                isSelected
                  ? opt.id === 'light' && !isDarkSurface
                    ? 'text-amber-500'
                    : 'text-white'
                  : ''
              }`}
            />
            {showLabels && <span className="whitespace-nowrap">{opt.label}</span>}
          </button>
        )
      })}
    </div>
  )
}
