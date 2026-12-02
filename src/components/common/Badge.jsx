import React from 'react'

export default function Badge({ children, variant = 'default', size = 'sm', className = '' }) {
  const baseClasses = 'inline-flex items-center gap-1 font-medium rounded-full border transition-colors'

  const sizeClasses =
    {
      xs: 'px-2 py-0.5 text-[11px]',
      sm: 'px-2.5 py-0.5 text-xs',
      md: 'px-3 py-1 text-xs',
    }[size] || 'px-2.5 py-0.5 text-xs'

  const variantClasses =
    {
      default: 'bg-[var(--cb-surface-elevated)] text-[var(--cb-text)] border-[var(--cb-border)]',
      primary: 'bg-[var(--cb-info-bg)] text-[var(--cb-info-text)] border-[var(--cb-info-border)]',
      navy: 'bg-[#10243E] dark:bg-white text-white dark:text-[#09090B] border-[#17375B] dark:border-white font-semibold',
      indigo: 'bg-indigo-50 text-[#6366F1] border-indigo-200 dark:bg-white/10 dark:text-white dark:border-white/25',
      success: 'bg-[var(--cb-success-bg)] text-[var(--cb-success-text)] border-[var(--cb-success-border)]',
      warning: 'bg-[var(--cb-warning-bg)] text-[var(--cb-warning-text)] border-[var(--cb-warning-border)]',
      danger: 'bg-[var(--cb-error-bg)] text-[var(--cb-error-text)] border-[var(--cb-error-border)]',
      teal: 'bg-teal-50 text-[#0D9488] border-teal-200 dark:bg-[#5EEAD4]/15 dark:text-[#5EEAD4] dark:border-[#5EEAD4]/35',
      purple: 'bg-indigo-50 text-[#6366F1] border-indigo-200 dark:bg-[#6155F5]/20 dark:text-[#C7D2FE] dark:border-[#A5A0FF]/40',
      gold: 'bg-[var(--cb-warning-bg)] text-[var(--cb-warning-text)] border-[var(--cb-warning-border)] font-semibold',
      azure: 'bg-[var(--cb-info-bg)] text-[var(--cb-info-text)] border-[var(--cb-info-border)] font-medium',
    }[variant] || 'bg-[var(--cb-surface-elevated)] text-[var(--cb-text)] border-[var(--cb-border)]'

  return <span className={`${baseClasses} ${sizeClasses} ${variantClasses} ${className}`}>{children}</span>
}
