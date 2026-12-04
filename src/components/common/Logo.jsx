import React from 'react'
import { useTheme } from '../../context/ThemeContext'

/**
 * Reserved Empty Brand Slots
 * Official CA Firm Logo and Maker Company Logo will be placed here.
 * Kept intentionally empty/minimal without placeholder graphics.
 */
export function LogoMark({ size = 36, theme = 'auto', className = '' }) {
  const { isDark: contextDark } = useTheme()
  const isDark = theme === 'auto' ? contextDark : theme === 'dark'
  return (
    <div
      style={{ width: size, height: size }}
      aria-label="Reserved Logo Slot"
      title="Reserved for Official CA Logo"
      className={`shrink-0 rounded-lg border border-dashed flex items-center justify-center text-[9px] font-semibold select-none ${
        isDark
          ? 'border-[#4D3744] bg-[#140E12] text-[#9D8A84]'
          : 'border-slate-300 bg-slate-50/70 text-slate-400'
      } ${className}`}
    >
      Logo
    </div>
  )
}

export default function Logo({
  size = 'md',
  variant = 'full',
  theme = 'auto',
  className = '',
}) {
  const { isDark: contextDark } = useTheme()
  const resolvedLogoTheme = theme === 'auto' ? (contextDark ? 'dark' : 'light') : theme
  const pixelSizes = {
    sm: 30,
    md: 36,
    lg: 42,
    xl: 48,
  }
  const px = pixelSizes[size] || 36

  if (variant === 'icon') {
    return <LogoMark size={px} theme={resolvedLogoTheme} className={className} />
  }

  const isDark = resolvedLogoTheme === 'dark'
  const slotClass = isDark
    ? 'border-[#4D3744] bg-[#140E12] text-[#9D8A84]'
    : 'border-slate-300 bg-slate-50/70 text-slate-400'

  return (
    <div className={`flex items-center gap-2 select-none ${className}`} aria-label="Reserved Brand Logos">
      <div
        style={{ height: px }}
        title="Reserved slot for Official CA Firm Logo"
        className={`px-2.5 rounded-lg border border-dashed flex items-center justify-center text-[10px] font-semibold tracking-tight whitespace-nowrap ${slotClass}`}
      >
        CA Logo
      </div>
      <div
        style={{ height: px }}
        title="Reserved slot for Company Logo"
        className={`px-2.5 rounded-lg border border-dashed flex items-center justify-center text-[10px] font-semibold tracking-tight whitespace-nowrap ${slotClass}`}
      >
        Company Logo
      </div>
    </div>
  )
}
