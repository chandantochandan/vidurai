'use client'

import { useState } from 'react'

interface CodeBlockProps {
  children: string
  label?: string
  compact?: boolean
}

export default function CodeBlock({ children, label = 'bash', compact = false }: CodeBlockProps) {
  const [copied, setCopied] = useState(false)

  const handleCopy = async () => {
    try {
      await navigator.clipboard.writeText(children.trim())
      setCopied(true)
      window.setTimeout(() => setCopied(false), 1800)
    } catch {
      // Clipboard unavailable
    }
  }

  return (
    <div className="rounded-xl border border-v-border bg-v-surface overflow-hidden">
      <div className="flex items-center justify-between px-4 py-2 border-b border-v-border/70 bg-v-card/60">
        <span className="text-xs font-mono text-v-text-muted">{label}</span>
        <button
          type="button"
          onClick={handleCopy}
          className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-md text-xs font-medium text-v-text-secondary hover:text-v-text bg-v-bg/60 hover:bg-v-bg border border-v-border transition-colors duration-150"
          aria-label="Copy code"
        >
          {copied ? (
            <>
              <svg className="w-3.5 h-3.5 text-v-success" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round">
                <polyline points="20 6 9 17 4 12" />
              </svg>
              Copied
            </>
          ) : (
            <>
              <svg className="w-3.5 h-3.5 text-v-text-muted" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                <rect x="9" y="9" width="13" height="13" rx="2" ry="2" />
                <path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1" />
              </svg>
              Copy
            </>
          )}
        </button>
      </div>
      <pre className={`${compact ? 'px-4 py-3.5' : 'p-4 sm:p-5'} text-[13px] sm:text-[14px] leading-relaxed text-v-text font-mono overflow-x-auto whitespace-pre`}>
        {children.trim()}
      </pre>
    </div>
  )
}
