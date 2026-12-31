'use client'

import { useState } from 'react'
import Link from 'next/link'

export default function Header() {
  const [open, setOpen] = useState(false)

  return (
    <header className="sticky top-0 z-50 h-[72px] backdrop-blur-md bg-[#0B0D19]/85 border-b border-v-border/70">
      <nav className="max-w-[1200px] mx-auto px-6 h-full flex items-center justify-between" aria-label="Main navigation">
        <Link href="/" className="flex items-center gap-2.5 hover:opacity-90 transition-opacity">
          <img
            src="/vidurai-mark.svg"
            alt="Vidurai"
            width={30}
            height={30}
            className="w-[30px] h-[30px] flex-shrink-0"
          />
          <span className="text-[17px] font-semibold tracking-tight text-v-text">
            Vidurai
          </span>
        </Link>

        {/* Desktop nav */}
        <div className="hidden md:flex items-center gap-7 text-[15px]">
          <Link href="/#product" className="text-v-text-secondary hover:text-v-text transition-colors duration-150">
            Product
          </Link>
          <a
            href="https://docs.vidurai.ai"
            target="_blank"
            rel="noopener noreferrer"
            className="text-v-text-secondary hover:text-v-text transition-colors duration-150"
          >
            Docs
          </a>
          <a
            href="https://github.com/chandantochandan/vidurai"
            target="_blank"
            rel="noopener noreferrer"
            className="text-v-text-secondary hover:text-v-text transition-colors duration-150"
          >
            GitHub ↗
          </a>
          <Link
            href="/#quickstart"
            className="inline-flex items-center justify-center px-4 py-2 rounded-lg text-[14px] font-medium bg-v-primary hover:bg-v-primary-hover text-white transition-colors duration-150"
          >
            Get started
          </Link>
        </div>

        {/* Mobile menu toggle */}
        <button
          type="button"
          onClick={() => setOpen((v) => !v)}
          className="md:hidden inline-flex items-center justify-center w-10 h-10 rounded-lg border border-v-border text-v-text-secondary hover:text-v-text hover:bg-v-surface transition-colors"
          aria-expanded={open}
          aria-label="Toggle navigation menu"
        >
          {open ? (
            <svg className="w-5 h-5" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round">
              <path d="M18 6 6 18M6 6l12 12" />
            </svg>
          ) : (
            <svg className="w-5 h-5" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round">
              <path d="M4 7h16M4 12h16M4 17h16" />
            </svg>
          )}
        </button>
      </nav>

      {/* Mobile menu panel */}
      {open && (
        <div className="md:hidden bg-v-section border-b border-v-border px-6 py-4 space-y-3 text-[15px]">
          <Link href="/#product" onClick={() => setOpen(false)} className="block py-1.5 text-v-text-secondary hover:text-v-text">
            Product
          </Link>
          <a href="https://docs.vidurai.ai" target="_blank" rel="noopener noreferrer" className="block py-1.5 text-v-text-secondary hover:text-v-text">
            Docs
          </a>
          <a href="https://github.com/chandantochandan/vidurai" target="_blank" rel="noopener noreferrer" className="block py-1.5 text-v-text-secondary hover:text-v-text">
            GitHub ↗
          </a>
          <Link
            href="/#quickstart"
            onClick={() => setOpen(false)}
            className="mt-2 inline-flex w-full items-center justify-center px-4 py-2.5 rounded-lg text-[14px] font-medium bg-v-primary hover:bg-v-primary-hover text-white"
          >
            Get started
          </Link>
        </div>
      )}
    </header>
  )
}
