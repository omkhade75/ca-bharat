import React, { createContext, useContext, useEffect, useMemo, useState } from 'react'

export const THEME_STORAGE_KEY = 'ca_bharat_theme_v1'
export const VALID_THEME_PREFERENCES = ['light', 'dark', 'system']

const LIGHT_CHART_TOKENS = {
  grid: '#E2E8F0',
  axis: '#64748B',
  tooltipBg: '#FFFFFF',
  tooltipBorder: '#CBD5E1',
  tooltipText: '#10243E',
  legendText: '#475569',
  primary: '#2563EB',
  secondary: '#0D9488',
  indigo: '#6155F5',
  emerald: '#059669',
  navy: '#10243E',
  neutralBar: '#64748B',
  amber: '#D97706',
}

const DARK_CHART_TOKENS = {
  grid: '#302D27',
  axis: '#F5F2EB',
  tooltipBg: '#11100E',
  tooltipBorder: '#454139',
  tooltipText: '#FFFFFF',
  legendText: '#EAE6DC',
  primary: '#60A5FA',
  secondary: '#5EEAD4',
  indigo: '#C4B5FD',
  emerald: '#34D399',
  navy: '#F5F2EB',
  neutralBar: '#D6D0C4',
  amber: '#FCD34D',
}

export const ThemeContext = createContext({
  themePreference: 'system',
  setThemePreference: () => {},
  resolvedTheme: 'light',
  isDark: false,
  systemTheme: 'light',
  chartTokens: LIGHT_CHART_TOKENS,
})

export function getSystemTheme() {
  if (typeof window === 'undefined' || typeof window.matchMedia !== 'function') {
    return 'light'
  }
  try {
    return window.matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light'
  } catch {
    return 'light'
  }
}

export function readStoredThemePreference() {
  if (typeof window === 'undefined') return 'system'
  try {
    const raw = window.localStorage?.getItem(THEME_STORAGE_KEY)
    return VALID_THEME_PREFERENCES.includes(raw) ? raw : 'system'
  } catch {
    return 'system'
  }
}

export function applyThemeToDocument(resolvedTheme, preference = resolvedTheme) {
  if (typeof document === 'undefined') return
  const safeResolved = resolvedTheme === 'dark' ? 'dark' : 'light'
  const root = document.documentElement
  root.classList.remove('light', 'dark')
  root.classList.add(safeResolved)
  root.setAttribute('data-theme', safeResolved)
  root.setAttribute('data-theme-preference', preference)
  root.style.colorScheme = safeResolved
}

export function ThemeProvider({ children, defaultPreference = null }) {
  const [themePreference, setThemePreferenceState] = useState(() => {
    if (defaultPreference && VALID_THEME_PREFERENCES.includes(defaultPreference)) {
      return defaultPreference
    }
    return readStoredThemePreference()
  })

  const [systemTheme, setSystemTheme] = useState(() => getSystemTheme())

  const resolvedTheme = themePreference === 'system' ? systemTheme : themePreference
  const isDark = resolvedTheme === 'dark'

  // Listen to live OS color scheme changes for System Default
  useEffect(() => {
    if (typeof window === 'undefined' || typeof window.matchMedia !== 'function') {
      return undefined
    }
    const mediaQuery = window.matchMedia('(prefers-color-scheme: dark)')
    const syncSystem = () => {
      setSystemTheme(mediaQuery.matches ? 'dark' : 'light')
    }
    syncSystem()

    if (typeof mediaQuery.addEventListener === 'function') {
      mediaQuery.addEventListener('change', syncSystem)
      return () => mediaQuery.removeEventListener('change', syncSystem)
    }
    if (typeof mediaQuery.addListener === 'function') {
      mediaQuery.addListener(syncSystem)
      return () => mediaQuery.removeListener(syncSystem)
    }
    return undefined
  }, [])

  // Apply resolved theme cleanly to document root
  useEffect(() => {
    applyThemeToDocument(resolvedTheme, themePreference)
  }, [resolvedTheme, themePreference])

  // Enable smooth theme transitions only after initial mount so page load never flickers
  useEffect(() => {
    if (typeof document === 'undefined' || typeof window === 'undefined') return undefined
    const rafId = window.requestAnimationFrame(() => {
      document.documentElement.classList.add('cb-theme-ready')
    })
    return () => window.cancelAnimationFrame(rafId)
  }, [])

  // Sync theme across browser tabs if changed in another tab
  useEffect(() => {
    if (typeof window === 'undefined') return undefined
    const handleStorage = (event) => {
      if (event.key === THEME_STORAGE_KEY) {
        const nextPref = VALID_THEME_PREFERENCES.includes(event.newValue) ? event.newValue : 'system'
        setThemePreferenceState(nextPref)
      }
    }
    window.addEventListener('storage', handleStorage)
    return () => window.removeEventListener('storage', handleStorage)
  }, [])

  const setThemePreference = (nextPref) => {
    const valid = VALID_THEME_PREFERENCES.includes(nextPref) ? nextPref : 'system'
    setThemePreferenceState(valid)
    try {
      window.localStorage?.setItem(THEME_STORAGE_KEY, valid)
    } catch {
      // ignore storage errors in restricted contexts
    }
  }

  const value = useMemo(
    () => ({
      themePreference,
      setThemePreference,
      resolvedTheme,
      isDark,
      systemTheme,
      chartTokens: isDark ? DARK_CHART_TOKENS : LIGHT_CHART_TOKENS,
    }),
    [themePreference, resolvedTheme, isDark, systemTheme]
  )

  return <ThemeContext.Provider value={value}>{children}</ThemeContext.Provider>
}

export function useTheme() {
  return useContext(ThemeContext)
}
