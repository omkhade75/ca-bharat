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
      default: 'bg-slate-100 text-[#172B45] border-[#E2E8F0]',
      primary: 'bg-blue-50 text-[#2563EB] border-blue-200',
      navy: 'bg-[#10243E] text-white border-[#17375B]',
      indigo: 'bg-indigo-50 text-[#6366F1] border-indigo-200',
      success: 'bg-emerald-50 text-emerald-800 border-emerald-200',
      warning: 'bg-amber-50 text-amber-900 border-amber-200',
      danger: 'bg-red-50 text-[#DC2626] border-red-200',
      teal: 'bg-teal-50 text-[#0D9488] border-teal-200',
      purple: 'bg-indigo-50 text-[#6366F1] border-indigo-200',
      gold: 'bg-amber-50 text-amber-900 border-amber-300 font-semibold',
      azure: 'bg-blue-50 text-[#2563EB] border-blue-200 font-medium',
    }[variant] || 'bg-slate-100 text-[#172B45] border-[#E2E8F0]'

  return <span className={`${baseClasses} ${sizeClasses} ${variantClasses} ${className}`}>{children}</span>
}
