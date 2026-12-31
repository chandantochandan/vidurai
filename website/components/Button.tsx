import Link from 'next/link'
import { ReactNode } from 'react'

interface ButtonProps {
  href: string
  children: ReactNode
  variant?: 'primary' | 'secondary' | 'ghost'
  external?: boolean
  className?: string
}

export default function Button({
  href,
  children,
  variant = 'primary',
  external = false,
  className = '',
}: ButtonProps) {
  const baseStyles =
    'inline-flex items-center justify-center px-5 py-2.5 rounded-lg font-medium text-sm transition-all duration-150 whitespace-nowrap'

  const variants = {
    primary:
      'bg-[#7C6BFF] hover:bg-[#6B59F5] text-white shadow-sm shadow-[#7C6BFF]/25 border border-[#8B7BFF]/40',
    secondary:
      'bg-[#111521] hover:bg-[#192033] text-[#ECEFF4] border border-white/[0.12] hover:border-white/[0.22]',
    ghost:
      'bg-transparent text-vidurai-muted hover:text-vidurai-text hover:bg-white/[0.05] border border-transparent',
  }

  const combinedClassName = `${baseStyles} ${variants[variant]} ${className}`

  if (external) {
    return (
      <a
        href={href}
        target="_blank"
        rel="noopener noreferrer"
        className={combinedClassName}
      >
        {children}
      </a>
    )
  }

  return (
    <Link href={href} className={combinedClassName}>
      {children}
    </Link>
  )
}
