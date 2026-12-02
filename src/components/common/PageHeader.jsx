import React from 'react'

/**
 * Shared Page Header for CA Bharat AI workspaces.
 * Maintains consistent typography, engine attribution, status pills, and action alignment.
 */
export default function PageHeader({
  eyebrow = null,
  eyebrowVariant = 'navy', // 'navy' | 'teal' | 'royal' | 'indigo'
  title,
  tagline = null,
  meta = null,
  actions = null,
  variant = 'light', // 'light' | 'navy'
  className = '',
}) {
  const isNavy = variant === 'navy'
  const eyebrowClass =
    {
      navy: isNavy
        ? 'bg-[#17375B] dark:bg-[#23211C] text-blue-100 dark:text-[#F5F2EB] border-[#2B4C7E] dark:border-[#454139]'
        : 'bg-[#10243E] dark:bg-white text-white dark:text-[#09090B] border-[#17375B] dark:border-white',
      teal: 'bg-teal-50 text-[#0D9488] border-teal-200 dark:bg-[#5EEAD4]/15 dark:text-[#5EEAD4] dark:border-[#5EEAD4]/35',
      royal: 'bg-[var(--cb-info-bg)] text-[var(--cb-info-text)] border-[var(--cb-info-border)]',
      indigo: 'bg-indigo-50 text-[#6366F1] border-indigo-200 dark:bg-white/10 dark:text-white dark:border-white/25',
    }[eyebrowVariant] || 'bg-[var(--cb-surface-elevated)] text-[var(--cb-text)] border-[var(--cb-border)]'

  return (
    <div
      className={`rounded-2xl p-5 sm:p-6 border flex flex-col lg:flex-row lg:items-center justify-between gap-4 ${
        isNavy
          ? 'bg-[#10243E] dark:bg-gradient-to-b dark:from-[#211F1B] dark:to-[#151412] text-white border-[#17375B] dark:border-[#36332D] shadow-sm dark:shadow-[inset_0_1px_0_rgba(255,250,240,0.12),0_10px_28px_rgba(0,0,0,0.55)]'
          : 'bg-[var(--cb-card)] text-[var(--cb-text)] border-[var(--cb-border)] shadow-xs dark:shadow-[inset_0_1px_0_rgba(255,250,240,0.10),0_8px_22px_rgba(0,0,0,0.5)]'
      } ${className}`}
    >
      <div className="min-w-0 space-y-1.5">
        {(eyebrow || meta) && (
          <div className="flex flex-wrap items-center gap-2">
            {eyebrow && (
              <span
                className={`inline-flex items-center px-2.5 py-0.5 rounded-md text-[11px] font-bold tracking-wide uppercase border ${eyebrowClass}`}
              >
                {eyebrow}
              </span>
            )}
            {meta}
          </div>
        )}
        <h1
          className={`text-xl sm:text-2xl font-extrabold tracking-tight font-display leading-snug ${
            isNavy ? 'text-white' : 'text-[var(--cb-text)]'
          }`}
        >
          {title}
        </h1>
        {tagline && (
          <p className={`text-xs sm:text-[13px] max-w-2xl leading-relaxed ${isNavy ? 'text-slate-300' : 'text-[var(--cb-text-secondary)]'}`}>
            {tagline}
          </p>
        )}
      </div>

      {actions && <div className="flex flex-wrap items-center gap-2.5 shrink-0">{actions}</div>}
    </div>
  )
}
