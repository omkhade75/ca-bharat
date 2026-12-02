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
        ? 'bg-[#17375B] text-blue-100 border-[#2B4C7E]'
        : 'bg-[#10243E] text-white border-[#17375B]',
      teal: 'bg-teal-50 text-[#0D9488] border-teal-200',
      royal: 'bg-blue-50 text-[#2563EB] border-blue-200',
      indigo: 'bg-indigo-50 text-[#6366F1] border-indigo-200',
    }[eyebrowVariant] || 'bg-slate-100 text-[#172B45] border-[#E2E8F0]'

  return (
    <div
      className={`rounded-2xl p-5 sm:p-6 border flex flex-col lg:flex-row lg:items-center justify-between gap-4 ${
        isNavy
          ? 'bg-[#10243E] text-white border-[#17375B] shadow-sm'
          : 'bg-white text-[#172B45] border-[#E2E8F0] shadow-xs'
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
            isNavy ? 'text-white' : 'text-[#10243E]'
          }`}
        >
          {title}
        </h1>
        {tagline && (
          <p className={`text-xs sm:text-[13px] max-w-2xl leading-relaxed ${isNavy ? 'text-slate-300' : 'text-[#64748B]'}`}>
            {tagline}
          </p>
        )}
      </div>

      {actions && <div className="flex flex-wrap items-center gap-2.5 shrink-0">{actions}</div>}
    </div>
  )
}
