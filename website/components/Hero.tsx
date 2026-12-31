'use client'

import { useState } from 'react'
import Button from './Button'

export default function Hero() {
  const [copied, setCopied] = useState(false)
  const installCmd = 'pipx install vidurai'

  const handleCopy = async () => {
    try {
      await navigator.clipboard.writeText(installCmd)
      setCopied(true)
      window.setTimeout(() => setCopied(false), 1800)
    } catch {
      // Clipboard unavailable
    }
  }

  return (
    <section className="relative overflow-hidden bg-vidurai-canvas">
      {/* Subtle top radial accent glow */}
      <div
        className="pointer-events-none absolute inset-x-0 top-0 h-[520px]"
        style={{
          background:
            'radial-gradient(60% 55% at 50% 0%, rgba(124, 107, 255, 0.16) 0%, rgba(9, 11, 17, 0) 75%)',
        }}
      />

      <div className="relative max-w-6xl mx-auto px-6 py-16 sm:py-20 lg:py-24">
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-10 lg:gap-12 items-center">
          {/* Left column: Value prop + install + CTAs */}
          <div className="lg:col-span-6 text-left">
            <div className="inline-flex items-center gap-2 mb-6 px-3 py-1 rounded-full border border-[#7C6BFF]/30 bg-[#7C6BFF]/10 text-[#A78BFA] text-xs font-mono">
              <span className="w-1.5 h-1.5 rounded-full bg-emerald-400" />
              v3.0.0-beta.1 · Open Source · MIT
            </div>

            <h1 className="text-3xl sm:text-4xl lg:text-[2.85rem] font-semibold tracking-tight leading-[1.12] text-vidurai-text mb-4 text-balance">
              The Local-First Context Intelligence &amp; Governance Platform
            </h1>

            <p className="text-sm font-medium text-[#A78BFA] mb-4">
              विस्मृति भी विद्या है — &ldquo;Forgetting too is knowledge.&rdquo;
            </p>

            <p className="text-base text-vidurai-muted leading-relaxed mb-7 max-w-xl">
              Give Claude, Codex, Cursor, and local LLMs persistent, decision-aware, evidence-backed
              project context stored locally on SQLite WAL (schema v15)—with zero mandatory cloud,
              extras, or running LLM.
            </p>

            {/* Inline copyable install bar */}
            <div className="flex items-center justify-between gap-3 max-w-md mb-6 px-4 py-2.5 rounded-lg bg-[#111521] border border-white/[0.1]">
              <code className="text-sm font-mono text-[#E2E8F0] truncate">
                <span className="text-[#7C6BFF] select-none mr-2">$</span>
                {installCmd}
              </code>
              <button
                type="button"
                onClick={handleCopy}
                className="flex-shrink-0 inline-flex items-center gap-1.5 px-2.5 py-1 rounded-md text-xs font-medium text-slate-300 hover:text-white bg-white/[0.05] hover:bg-white/[0.1] border border-white/[0.08] transition-colors"
                aria-label="Copy install command"
              >
                {copied ? (
                  <>
                    <svg className="w-3.5 h-3.5 text-emerald-400" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round">
                      <polyline points="20 6 9 17 4 12" />
                    </svg>
                    Copied
                  </>
                ) : (
                  <>
                    <svg className="w-3.5 h-3.5 text-slate-400" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                      <rect x="9" y="9" width="13" height="13" rx="2" ry="2" />
                      <path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1" />
                    </svg>
                    Copy
                  </>
                )}
              </button>
            </div>

            <div className="flex flex-wrap items-center gap-3">
              <Button href="#quickstart" variant="primary">
                Get Started
              </Button>
              <Button href="https://docs.vidurai.ai" external variant="secondary">
                Read Docs
              </Button>
              <Button href="https://github.com/chandantochandan/vidurai" external variant="ghost">
                GitHub →
              </Button>
            </div>
          </div>

          {/* Right column: Realistic macOS terminal preview of `vidurai resume` */}
          <div className="lg:col-span-6">
            <div className="rounded-xl border border-white/[0.1] bg-[#0B0E17] shadow-2xl shadow-black/60 overflow-hidden">
              {/* Window chrome */}
              <div className="flex items-center justify-between px-4 py-2.5 border-b border-white/[0.08] bg-[#111521]">
                <div className="flex items-center gap-1.5">
                  <span className="w-2.5 h-2.5 rounded-full bg-rose-500/70" />
                  <span className="w-2.5 h-2.5 rounded-full bg-amber-400/70" />
                  <span className="w-2.5 h-2.5 rounded-full bg-emerald-400/70" />
                </div>
                <span className="text-[11px] font-mono text-slate-400">
                  vidurai resume --path .
                </span>
                <span className="text-[10px] font-mono px-1.5 py-0.5 rounded bg-emerald-500/10 text-emerald-400 border border-emerald-500/20">
                  12.76 ms
                </span>
              </div>

              {/* Terminal body */}
              <div className="p-4 sm:p-5 font-mono text-[12px] sm:text-[13px] leading-relaxed space-y-3.5 text-slate-300 overflow-x-auto">
                <div>
                  <span className="text-[#7C6BFF]">$</span>{' '}
                  <span className="text-white">vidurai resume --path .</span>
                </div>

                <div className="px-2.5 py-1.5 rounded bg-amber-500/10 border border-amber-500/20 text-amber-300 text-[11px]">
                  UNTRUSTED_DATA_BOUNDARY · mode=deterministic · schema=v15
                </div>

                <div>
                  <div className="text-[11px] uppercase tracking-wider text-slate-500 mb-1">
                    Current Objective
                  </div>
                  <div className="text-slate-200">
                    Finalize storage migrations and prepare beta release gate.
                  </div>
                </div>

                <div>
                  <div className="text-[11px] uppercase tracking-wider text-slate-500 mb-1">
                    Confirmed Decisions
                  </div>
                  <div className="text-emerald-300">
                    [#1] user_confirmed · Use SQLite WAL + FTS5 (no external server)
                  </div>
                  <div className="text-slate-500 text-[11px] pl-5">
                    rejected: Cloud vector DB, Standalone Postgres
                  </div>
                </div>

                <div>
                  <div className="text-[11px] uppercase tracking-wider text-slate-500 mb-1">
                    Active Blockers
                  </div>
                  <div className="text-rose-300">
                    • Migration v14→v15 rollback test pending sign-off
                  </div>
                </div>

                <div>
                  <div className="text-[11px] uppercase tracking-wider text-slate-500 mb-1">
                    Recommended Next Steps
                  </div>
                  <div className="text-[#A78BFA]">
                    1. Run <span className="text-slate-200">vidurai hygiene --apply</span> (91.3% noise reduction previewed)
                  </div>
                  <div className="text-[#A78BFA]">
                    2. Execute <span className="text-slate-200">vidurai backup</span> before tagging release
                  </div>
                </div>
              </div>
            </div>
          </div>
        </div>
      </div>
    </section>
  )
}
