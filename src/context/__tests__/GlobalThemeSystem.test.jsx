import React from 'react'
import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest'
import { render, screen, act, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { ThemeProvider, THEME_STORAGE_KEY, useTheme } from '../ThemeContext'
import { AppProvider } from '../AppContext'
import { clearDemoStorage } from '../../utils/storage'
import WorkflowMainPage from '../../components/workflow/WorkflowMainPage'
import Topbar from '../../components/layout/Topbar'
import ClientPortalLayout from '../../components/modules/portal/ClientPortalLayout'
import AcceptInvitePage from '../../components/modules/portal/AcceptInvitePage'
import ThemeSwitcher from '../../components/common/ThemeSwitcher'

function createMockMatchMedia(initialMatches = false) {
  let matches = initialMatches
  const listeners = new Set()
  const mql = {
    media: '(prefers-color-scheme: dark)',
    get matches() {
      return matches
    },
    addEventListener: vi.fn((event, cb) => {
      if (event === 'change') listeners.add(cb)
    }),
    removeEventListener: vi.fn((event, cb) => {
      if (event === 'change') listeners.delete(cb)
    }),
    dispatchChange(nextMatches) {
      matches = nextMatches
      listeners.forEach((cb) => cb({ matches: nextMatches, media: mql.media }))
    },
  }
  return mql
}

function ThemeProbe() {
  const { themePreference, resolvedTheme, isDark, chartTokens } = useTheme()
  return (
    <div data-testid="theme-probe">
      <span data-testid="probe-pref">{themePreference}</span>
      <span data-testid="probe-resolved">{resolvedTheme}</span>
      <span data-testid="probe-isdark">{String(isDark)}</span>
      <span data-testid="probe-chart-primary">{chartTokens.primary}</span>
    </div>
  )
}

describe('Global Light, Dark & System Theme System', () => {
  let originalMatchMedia

  beforeEach(() => {
    originalMatchMedia = window.matchMedia
    document.documentElement.classList.remove('dark', 'light', 'cb-theme-ready')
    document.documentElement.removeAttribute('data-theme')
    document.documentElement.removeAttribute('data-theme-preference')
    window.localStorage.clear()
  })

  afterEach(() => {
    window.matchMedia = originalMatchMedia
  })

  it('supports Light and Dark modes only (no computer/system button) with document root classes and tokens', async () => {
    const user = userEvent.setup()
    const mql = createMockMatchMedia(false)
    window.matchMedia = vi.fn().mockReturnValue(mql)

    render(
      <ThemeProvider>
        <ThemeSwitcher />
        <ThemeProbe />
      </ThemeProvider>
    )

    expect(screen.queryByTestId('theme-option-system')).not.toBeInTheDocument()
    expect(screen.getByTestId('theme-option-light')).toBeInTheDocument()
    expect(screen.getByTestId('theme-option-dark')).toBeInTheDocument()
    expect(screen.getByTestId('probe-resolved')).toHaveTextContent('light')
    expect(document.documentElement.classList.contains('light')).toBe(true)
    expect(document.documentElement.getAttribute('data-theme')).toBe('light')
    expect(screen.getByTestId('probe-chart-primary')).toHaveTextContent('#2563EB')

    await user.click(screen.getByTestId('theme-option-dark'))
    expect(screen.getByTestId('probe-pref')).toHaveTextContent('dark')
    expect(screen.getByTestId('probe-resolved')).toHaveTextContent('dark')
    expect(screen.getByTestId('probe-isdark')).toHaveTextContent('true')
    expect(document.documentElement.classList.contains('dark')).toBe(true)
    expect(document.documentElement.getAttribute('data-theme')).toBe('dark')
    expect(screen.getByTestId('probe-chart-primary')).toHaveTextContent('#60A5FA')

    await user.click(screen.getByTestId('theme-option-light'))
    expect(screen.getByTestId('probe-pref')).toHaveTextContent('light')
    expect(screen.getByTestId('probe-resolved')).toHaveTextContent('light')
    expect(document.documentElement.classList.contains('dark')).toBe(false)
    expect(document.documentElement.classList.contains('light')).toBe(true)
  })

  it('respects explicit Light/Dark toggle independently of OS prefers-color-scheme changes', async () => {
    const user = userEvent.setup()
    const mql = createMockMatchMedia(false)
    window.matchMedia = vi.fn().mockReturnValue(mql)

    render(
      <ThemeProvider>
        <ThemeSwitcher />
        <ThemeProbe />
      </ThemeProvider>
    )

    expect(screen.getByTestId('probe-resolved')).toHaveTextContent('light')

    await user.click(screen.getByTestId('theme-option-light'))
    expect(screen.getByTestId('probe-resolved')).toHaveTextContent('light')

    act(() => {
      mql.dispatchChange(false)
      mql.dispatchChange(true)
    })
    // Manual light choice remains active regardless of OS changes
    expect(screen.getByTestId('probe-resolved')).toHaveTextContent('light')

    await user.click(screen.getByTestId('theme-option-dark'))
    expect(screen.getByTestId('probe-resolved')).toHaveTextContent('dark')
    expect(document.documentElement.classList.contains('dark')).toBe(true)
  })

  it('persists theme preference across reloads and preserves it when clearing demo workspace data', async () => {
    const user = userEvent.setup()
    window.matchMedia = vi.fn().mockReturnValue(createMockMatchMedia(false))

    const { unmount } = render(
      <ThemeProvider>
        <ThemeSwitcher />
        <ThemeProbe />
      </ThemeProvider>
    )

    await user.click(screen.getByTestId('theme-option-dark'))
    expect(window.localStorage.getItem(THEME_STORAGE_KEY)).toBe('dark')

    // clearDemoStorage resets ca_bharat_* data keys without wiping user's theme preference
    window.localStorage.setItem('ca_bharat_clients_v4', '[{"id":"tmp"}]')
    clearDemoStorage()
    expect(window.localStorage.getItem('ca_bharat_clients_v4')).toBeNull()
    expect(window.localStorage.getItem(THEME_STORAGE_KEY)).toBe('dark')

    unmount()

    render(
      <ThemeProvider>
        <ThemeProbe />
      </ThemeProvider>
    )
    expect(screen.getByTestId('probe-pref')).toHaveTextContent('dark')
    expect(screen.getByTestId('probe-resolved')).toHaveTextContent('dark')
    expect(document.documentElement.classList.contains('dark')).toBe(true)
  })

  it('switches themes inside Topbar without losing search state and preserves theme across landing and portal navigation', async () => {
    const user = userEvent.setup()
    window.matchMedia = vi.fn().mockReturnValue(createMockMatchMedia(false))

    render(
      <ThemeProvider>
        <AppProvider>
          <MemoryRouter initialEntries={['/dashboard']}>
            <Routes>
              <Route path="/" element={<WorkflowMainPage />} />
              <Route path="/dashboard" element={<Topbar />} />
              <Route path="/portal" element={<ClientPortalLayout />} />
              <Route path="/invite/:token" element={<AcceptInvitePage />} />
            </Routes>
          </MemoryRouter>
        </AppProvider>
      </ThemeProvider>
    )

    const searchInput = screen.getByLabelText('Search customers across workspace')
    await user.type(searchInput, 'Rahul')
    expect(searchInput).toHaveValue('Rahul')

    const topbarSwitcher = screen.getByTestId('topbar-theme-switcher')
    await user.click(within(topbarSwitcher).getByTestId('theme-option-dark'))

    expect(document.documentElement.classList.contains('dark')).toBe(true)
    expect(searchInput).toHaveValue('Rahul')
    expect(window.localStorage.getItem(THEME_STORAGE_KEY)).toBe('dark')

    expect(screen.queryByText(/Backend Live/i)).not.toBeInTheDocument()
    expect(screen.queryByRole('link', { name: /^Landing Page$/i })).not.toBeInTheDocument()

    // Navigate back to Landing Page via Topbar User Menu Home & Sign In link
    await user.click(screen.getByRole('button', { name: /Open partner account menu/i }))
    await user.click(screen.getByTestId('user-menu-home-link'))

    expect(await screen.findByText(/Unlimited possibilities\./i)).toBeInTheDocument()
    expect(document.documentElement.classList.contains('dark')).toBe(true)
    expect(screen.getByTestId('landing-theme-switcher')).toBeInTheDocument()

    // Navigate from Landing footer to Client Portal and verify portal switcher inherits Dark Mode
    await user.click(screen.getByRole('button', { name: /^Client Portal$/i }))
    expect(await screen.findByTestId('portal-theme-switcher')).toBeInTheDocument()
    expect(document.documentElement.classList.contains('dark')).toBe(true)

    // Switch back to Light from Client Portal without page reload
    const portalSwitcher = screen.getByTestId('portal-theme-switcher')
    await user.click(within(portalSwitcher).getByTestId('theme-option-light'))
    expect(document.documentElement.classList.contains('light')).toBe(true)
    expect(window.localStorage.getItem(THEME_STORAGE_KEY)).toBe('light')
  })
})
