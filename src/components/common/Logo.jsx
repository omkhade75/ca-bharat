import React from 'react'

/**
 * Reserved Empty Brand Slots
 * Official CA Firm Logo and Maker Company Logo will be placed here later.
 * Rendered completely plain/empty without placeholder text or wireframe borders.
 */
export function LogoMark({ size = 36, className = '' }) {
  return (
    <div
      style={{ width: size, height: size }}
      aria-label="Reserved Logo Space"
      className={`shrink-0 ${className}`}
    />
  )
}

export default function Logo({
  size = 'md',
  variant = 'full',
  className = '',
}) {
  const pixelSizes = {
    sm: 30,
    md: 36,
    lg: 42,
    xl: 48,
  }
  const px = pixelSizes[size] || 36

  if (variant === 'icon') {
    return <LogoMark size={px} className={className} />
  }

  return (
    <div
      style={{ height: px }}
      className={`flex items-center select-none ${className}`}
      aria-label="Reserved Brand Logos"
    />
  )
}
