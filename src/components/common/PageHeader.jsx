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
        ? 'bg-[#17375B] dark:bg-[#8B5CF6]/25 text-blue-100 dark:text-[#EDE9FE] border-[#2B4C7E] dark:border-[#A78BFA]/40'
        : 'bg-[#10243E] dark:bg-[#8B5CF6] text-white border-[#17375B] dark:border-[#A78BFA]',
      teal: 'bg-teal-50 text-[#0D9488] border-teal-200 dark:bg-[#D8A47F]/18 dark:text-[#F0C9A4] dark:border-[#D8A47F]/40',
      royal: 'bg-[var(--cb-info-bg)] text-[var(--cb-info-text)] border-[var(--cb-info-border)]',
      indigo: 'bg-indigo-50 text-[#6366F1] border-indigo-200 dark:bg-[#8B5CF6]/20 dark:text-[#DDD6FE] dark:border-[#A78BFA]/40',
    }[eyebrowVariant] || 'bg-[var(--cb-surface-elevated)] text-[var(--cb-text)] border-[var(--cb-border)]'

  return (
    <div
      className={`rounded-2xl p-4 sm:p-6 border flex flex-col lg:flex-row lg:items-center justify-between gap-4 ${
        isNavy
          ? 'bg-[#10243E] dark:bg-gradient-to-br dark:from-[#261821] dark:via-[#1E151B] dark:to-[#160F14] text-white border-[#17375B] dark:border-[#44313C] shadow-sm dark:shadow-[inset_0_1px_0_rgba(248,232,214,0.12),0_10px_28px_rgba(8,4,6,0.55)]'
          : 'bg-[var(--cb-card)] text-[var(--cb-text)] border-[var(--cb-border)] shadow-xs dark:shadow-[inset_0_1px_0_rgba(248,232,214,0.10),0_8px_22px_rgba(8,4,6,0.5)]'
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
