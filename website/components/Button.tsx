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
    'inline-flex items-center justify-center px-5 py-3 rounded-lg font-medium text-[15px] transition-all duration-150 whitespace-nowrap'

  const variants = {
    primary: 'bg-v-primary hover:bg-v-primary-hover text-white shadow-sm shadow-v-primary/25',
    secondary: 'bg-v-surface hover:bg-v-card text-v-text border border-v-border hover:border-v-accent/40',
    ghost: 'bg-transparent text-v-text-secondary hover:text-v-text hover:bg-v-surface',
  }

  const combined = `${baseStyles} ${variants[variant]} ${className}`

  if (external) {
    return (
      <a href={href} target="_blank" rel="noopener noreferrer" className={combined}>
        {children}
      </a>
    )
  }

  return (
    <Link href={href} className={combined}>
      {children}
    </Link>
  )
}
