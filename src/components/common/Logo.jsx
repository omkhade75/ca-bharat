import React from 'react'
import { useTheme } from '../../context/ThemeContext'

/**
 * CA Bharat AI — Authoritative Financial Intelligence Brand Mark
 *
 * Visual Language:
 * - Deep Navy (#10243E) architectural slate housing (or Secondary Navy #17375B on dark surfaces)
 * - Left Precision Arc ("C"): Teal (#0D9488) representing statutory control & CA judgment
 * - Right Ascending Apex ("A"): Royal Blue (#2563EB / #60A5FA) representing AI extraction & growth
 * - Center Verified Diamond: Emerald (#10B981) uniting Debits, Credits & 3-Way Audit
 * - Designed with zero government-seal imitation or noisy neon glows
 */
export function LogoMark({ size = 38, theme = 'auto', className = '' }) {
  const { isDark: contextDark } = useTheme()
  const isDark = theme === 'auto' ? contextDark : theme === 'dark'
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 48 48"
      fill="none"
      xmlns="http://www.w3.org/2000/svg"
      className={`shrink-0 ${className}`}
      aria-hidden="true"
    >
      <defs>
        <linearGradient id="cb-brand-teal" x1="12" y1="14" x2="23" y2="34" gradientUnits="userSpaceOnUse">
          <stop offset="0%" stopColor={isDark ? '#2DD4BF' : '#14B8A6'} />
          <stop offset="100%" stopColor="#0D9488" />
        </linearGradient>
        <linearGradient id="cb-brand-royal" x1="25" y1="13" x2="37" y2="35" gradientUnits="userSpaceOnUse">
          <stop offset="0%" stopColor="#60A5FA" />
          <stop offset="100%" stopColor="#2563EB" />
        </linearGradient>
      </defs>

      <rect
        x="3"
        y="3"
        width="42"
        height="42"
        rx="11"
        fill={isDark ? '#181715' : '#10243E'}
        stroke={isDark ? '#3F3B34' : '#1E3A5F'}
        strokeWidth="1.5"
      />

      {/* Precision "C" Ledger Arc */}
      <path
        d="M 22.5 15.5 C 16.5 15.5 12.5 19.2 12.5 24 C 12.5 28.8 16.5 32.5 22.5 32.5"
        stroke="url(#cb-brand-teal)"
        strokeWidth="3.3"
        strokeLinecap="round"
      />

      {/* Ascending "A" Apex */}
      <path
        d="M 25.5 32.5 L 31 15.5 L 36.5 32.5"
        stroke="url(#cb-brand-royal)"
        strokeWidth="3.3"
        strokeLinecap="round"
        strokeLinejoin="round"
      />

      {/* Crossbar */}
      <path
        d="M 27.5 27.5 L 34.5 27.5"
        stroke="#93C5FD"
        strokeWidth="2.1"
        strokeLinecap="round"
      />

      {/* Reconciliation Axis */}
      <line
        x1="18"
        y1="24"
        x2="28"
        y2="24"
        stroke="#5EEAD4"
        strokeWidth="1.15"
        strokeDasharray="1.5 1.5"
        opacity="0.85"
      />

      {/* Reconciled Emerald Node */}
      <polygon
        points="24,20.8 26.8,24 24,27.2 21.2,24"
        fill="#10B981"
        stroke="#10243E"
        strokeWidth="0.7"
      />
      <circle cx="24" cy="24" r="1.1" fill="#FFFFFF" />

      {/* Intelligence Apex Accent */}
      <circle cx="31" cy="12" r="1.35" fill="#F59E0B" />
    </svg>
  )
}

export default function Logo({
  size = 'md', // 'sm' | 'md' | 'lg' | 'xl'
  variant = 'full', // 'full' | 'icon'
  theme = 'auto', // 'auto' | 'light' | 'dark'
  tagline = 'File better. Understand more. Advise all year.',
  compactSubtitle = false,
  className = '',
}) {
  const { isDark: contextDark } = useTheme()
  const resolvedLogoTheme = theme === 'auto' ? (contextDark ? 'dark' : 'light') : theme
  const pixelSizes = {
    sm: 30,
    md: 38,
    lg: 46,
    xl: 56,
  }
  const px = pixelSizes[size] || 38

  if (variant === 'icon') {
    return <LogoMark size={px} theme={resolvedLogoTheme} className={className} />
  }

  const isDark = resolvedLogoTheme === 'dark'

  return (
    <div className={`flex items-center gap-3 select-none ${className}`}>
      <LogoMark size={px} theme={resolvedLogoTheme} />
      <div className="min-w-0">
        <div className="flex items-center gap-1.5">
          <span
            className={`font-extrabold tracking-tight text-base sm:text-[17px] leading-none font-display ${
              isDark ? 'text-white' : 'text-[#10243E]'
            }`}
          >
            CA Bharat
          </span>
          <span
            className={`text-[10px] uppercase font-bold tracking-wider px-1.5 py-0.5 rounded-md ${
              isDark
                ? 'bg-white text-[#09090B] border border-white'
                : 'bg-blue-50 text-[#2563EB] border border-blue-200'
            }`}
          >
            AI
          </span>
        </div>
        {!compactSubtitle && (
          <p
            className={`text-[10.5px] font-medium tracking-tight mt-1 truncate ${
              isDark ? 'text-slate-300' : 'text-[#64748B]'
            }`}
          >
            {tagline}
          </p>
        )}
      </div>
    </div>
  )
}
