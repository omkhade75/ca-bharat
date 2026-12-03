import React from 'react'
import { useTheme } from '../../context/ThemeContext'

/**
 * CA Bharat AI — Amazon-inspired Forward Smile-Arrow Brand Identity
 *
 * Visual Language:
 * - Architectural badge featuring crisp "CA" monogram + warm amber-to-emerald curved smile-arrow
 * - Wordmark carries an expressive curved swoosh from "CA" upward toward "AI"
 *   representing smooth end-to-end client filing and year-round trust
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
        <linearGradient id="cb-smile-grad" x1="10" y1="31" x2="39" y2="28" gradientUnits="userSpaceOnUse">
          <stop offset="0%" stopColor="#FF9900" />
          <stop offset="60%" stopColor="#F59E0B" />
          <stop offset="100%" stopColor="#10B981" />
        </linearGradient>
      </defs>

      <rect
        x="3"
        y="3"
        width="42"
        height="42"
        rx="12"
        fill={isDark ? '#1B1218' : '#0F172A'}
        stroke={isDark ? '#4E3845' : '#1E293B'}
        strokeWidth="1.5"
      />

      {/* Crisp Geometric "C" */}
      <path
        d="M 22 14.5 C 16 14.5 12.5 18 12.5 22.5 C 12.5 27 16 30 22 30"
        stroke="#FFFFFF"
        strokeWidth="3.2"
        strokeLinecap="round"
      />

      {/* Crisp Geometric "A" */}
      <path
        d="M 25.5 29.5 L 30.8 14.5 L 36 29.5"
        stroke="#FFFFFF"
        strokeWidth="3.2"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
      <path
        d="M 27.6 25 L 34 25"
        stroke={isDark ? '#A78BFA' : '#60A5FA'}
        strokeWidth="2.1"
        strokeLinecap="round"
      />

      {/* Signature Smile-Arrow Swoosh underneath (a -> z flow inspiration) */}
      <path
        d="M 11.5 34.5 Q 24 41.5 36.8 33.8"
        stroke="url(#cb-smile-grad)"
        strokeWidth="2.7"
        strokeLinecap="round"
      />
      <path
        d="M 33.4 33 L 37.3 33.5 L 35.6 37.2"
        stroke="#10B981"
        strokeWidth="2.3"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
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
    sm: 32,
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
    <div className={`flex items-center gap-2.5 select-none group ${className}`}>
      <LogoMark size={px} theme={resolvedLogoTheme} className="transition-transform duration-200 group-hover:scale-105" />
      <div className="min-w-0">
        <div className="relative inline-flex items-center gap-1.5 pb-1.5">
          <span
            className={`font-extrabold tracking-tight text-[17px] sm:text-[18.5px] leading-none font-display ${
              isDark ? 'text-white' : 'text-[#0F172A]'
            }`}
          >
            CA Bharat
          </span>
          <span
            className={`text-[9.5px] uppercase font-extrabold tracking-wider px-1.5 py-0.5 rounded-md ${
              isDark
                ? 'bg-[#8B5CF6] text-white border border-[#A78BFA]/50'
                : 'bg-[#FF9900]/15 text-[#B45309] border border-[#FF9900]/35'
            }`}
          >
            AI
          </span>
          {/* Iconic Wordmark Smile-Arrow Swoosh */}
          <svg
            aria-hidden="true"
            viewBox="0 0 112 14"
            className="absolute -bottom-0.5 left-0 w-[92px] h-[10px] pointer-events-none"
            fill="none"
          >
            <defs>
              <linearGradient id="cb-word-swoosh" x1="0" y1="7" x2="108" y2="5" gradientUnits="userSpaceOnUse">
                <stop offset="0%" stopColor="#FF9900" />
                <stop offset="70%" stopColor="#F59E0B" />
                <stop offset="100%" stopColor="#10B981" />
              </linearGradient>
            </defs>
            <path
              d="M 4 3.5 Q 54 14.5 103 4"
              stroke="url(#cb-word-swoosh)"
              strokeWidth="2.3"
              strokeLinecap="round"
            />
            <path
              d="M 97.5 2.5 L 104 3.8 L 100.5 9.2"
              stroke="#10B981"
              strokeWidth="2.1"
              strokeLinecap="round"
              strokeLinejoin="round"
            />
          </svg>
        </div>
        {!compactSubtitle && (
          <p
            className={`text-[10.5px] font-medium tracking-tight mt-0.5 truncate ${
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
