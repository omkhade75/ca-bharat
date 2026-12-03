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
      navy: 'bg-[#10243E] dark:bg-[#8B5CF6] text-white border-[#17375B] dark:border-[#A78BFA]/50 font-semibold',
      indigo: 'bg-indigo-50 text-[#6366F1] border-indigo-200 dark:bg-[#8B5CF6]/20 dark:text-[#DDD6FE] dark:border-[#A78BFA]/40',
      success: 'bg-[var(--cb-success-bg)] text-[var(--cb-success-text)] border-[var(--cb-success-border)]',
      warning: 'bg-[var(--cb-warning-bg)] text-[var(--cb-warning-text)] border-[var(--cb-warning-border)]',
      danger: 'bg-[var(--cb-error-bg)] text-[var(--cb-error-text)] border-[var(--cb-error-border)]',
      teal: 'bg-teal-50 text-[#0D9488] border-teal-200 dark:bg-[#D8A47F]/18 dark:text-[#F0C9A4] dark:border-[#D8A47F]/40',
      purple: 'bg-indigo-50 text-[#6366F1] border-indigo-200 dark:bg-[#7C3AED]/22 dark:text-[#DDD6FE] dark:border-[#A78BFA]/45',
      gold: 'bg-[var(--cb-warning-bg)] text-[var(--cb-warning-text)] border-[var(--cb-warning-border)] font-semibold',
      azure: 'bg-[var(--cb-info-bg)] text-[var(--cb-info-text)] border-[var(--cb-info-border)] font-medium',
    }[variant] || 'bg-[var(--cb-surface-elevated)] text-[var(--cb-text)] border-[var(--cb-border)]'

  return <span className={`${baseClasses} ${sizeClasses} ${variantClasses} ${className}`}>{children}</span>
}
