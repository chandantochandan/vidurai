'use client'

import { useState } from 'react'
import Button from './Button'

type TabId = 'resume' | 'decide' | 'mcp'

const TABS: { id: TabId; label: string }[] = [
  { id: 'resume', label: 'vidurai resume' },
  { id: 'decide', label: 'vidurai decide' },
  { id: 'mcp', label: 'MCP config' },
]

export default function Hero() {
  const [installCopied, setInstallCopied] = useState(false)
  const [tab, setTab] = useState<TabId>('resume')

  const copyInstall = async () => {
    try {
      await navigator.clipboard.writeText('pipx install vidurai')
      setInstallCopied(true)
      window.setTimeout(() => setInstallCopied(false), 1600)
    } catch {
      // Clipboard unavailable
    }
  }

  return (
    <section className="relative overflow-hidden">
      <div
        className="pointer-events-none absolute inset-x-0 top-0 h-[440px]"
        style={{
          background:
            'radial-gradient(55% 55% at 50% 0%, rgba(124, 107, 255, 0.14) 0%, rgba(9, 11, 17, 0) 75%)',
        }}
      />

      <div className="relative max-w-5xl mx-auto px-6 pt-20 pb-20 sm:pt-24 sm:pb-24">
        <div className="max-w-2xl">
          <div className="inline-flex items-center gap-2 mb-6 px-2.5 py-1 rounded-full border border-white/[0.1] bg-white/[0.03] text-xs font-mono text-[#A78BFA]">
            v3.0.0-beta.1 · MIT · Local-First
          </div>

          <h1 className="text-4xl sm:text-5xl font-semibold tracking-tight leading-[1.08] text-vidurai-text mb-5 text-balance">
            Persistent memory for AI coding agents.
          </h1>

          <p className="text-lg text-slate-400 leading-relaxed max-w-xl mb-8">
            Local SQLite context, decision tracking, and a 31-tool MCP gateway—so you never re-explain your repo.
          </p>

          <div className="flex flex-col sm:flex-row sm:items-center gap-3 mb-12">
            <div className="inline-flex items-center justify-between gap-4 px-4 py-2.5 rounded-lg bg-[#111521] border border-white/[0.1] sm:min-w-[260px]">
              <code className="text-sm font-mono text-slate-200 whitespace-nowrap">
                <span className="text-[#7C6BFF] select-none mr-2">$</span>
                pipx install vidurai
              </code>
              <button
                type="button"
                onClick={copyInstall}
                className="text-xs font-medium text-slate-400 hover:text-white transition-colors"
                aria-label="Copy install command"
              >
                {installCopied ? 'Copied' : 'Copy'}
              </button>
            </div>

            <div className="flex items-center gap-3">
              <Button href="https://docs.vidurai.ai" external variant="primary">
                Read Docs
              </Button>
              <Button href="https://github.com/chandantochandan/vidurai" external variant="secondary">
                GitHub
              </Button>
            </div>
          </div>
        </div>

        {/* Interactive Tabbed Terminal / Code Preview */}
        <div className="rounded-xl border border-white/[0.1] bg-[#0B0E17] overflow-hidden shadow-2xl shadow-black/50">
          <div className="flex items-center justify-between px-4 border-b border-white/[0.08] bg-[#111521]">
            <div className="flex items-center gap-1 overflow-x-auto">
              {TABS.map((t) => (
                <button
                  key={t.id}
                  type="button"
                  onClick={() => setTab(t.id)}
                  className={`px-3.5 py-3 text-xs font-mono border-b-2 transition-colors whitespace-nowrap ${
                    tab === t.id
                      ? 'border-[#7C6BFF] text-white'
                      : 'border-transparent text-slate-400 hover:text-slate-200'
                  }`}
                >
                  {t.label}
                </button>
              ))}
            </div>
            <span className="hidden sm:inline-block text-[11px] font-mono text-slate-500">
              schema v15 · local
            </span>
          </div>

          <div className="p-5 sm:p-6 font-mono text-[13px] leading-relaxed overflow-x-auto">
            {tab === 'resume' && (
              <pre className="m-0 text-slate-300">
                <span className="text-[#7C6BFF]">$</span> <span className="text-white">vidurai resume --path .</span>{'\n'}
                <span className="text-amber-300/90">[untrusted_historical_data · deterministic · 12.76 ms]</span>{'\n\n'}
                <span className="text-slate-500">Objective</span>{'\n'}
                {'  '}Prepare beta release and verify SQLite migration rollback.{'\n\n'}
                <span className="text-slate-500">Confirmed Decisions</span>{'\n'}
                {'  '}<span className="text-emerald-400">[#1]</span> Use SQLite WAL + FTS5 (no external DB server){'\n'}
                {'  '}<span className="text-slate-500">rejected:</span> Cloud vector DB, Standalone Postgres{'\n\n'}
                <span className="text-slate-500">Active Blockers</span>{'\n'}
                {'  '}<span className="text-rose-300">•</span> Migration v14→v15 rollback test pending review{'\n\n'}
                <span className="text-slate-500">Next</span>{'\n'}
                {'  '}<span className="text-[#A78BFA]">1.</span> vidurai hygiene --apply{'\n'}
                {'  '}<span className="text-[#A78BFA]">2.</span> vidurai backup
              </pre>
            )}

            {tab === 'decide' && (
              <pre className="m-0 text-slate-300">
                <span className="text-[#7C6BFF]">$</span> <span className="text-white">vidurai decide</span> <span className="text-emerald-300">&quot;Use SQLite WAL + FTS5&quot;</span> \{'\n'}
                {'    '}--rationale <span className="text-emerald-300">&quot;Deterministic local-first storage&quot;</span> \{'\n'}
                {'    '}--rejected <span className="text-emerald-300">&quot;Cloud vector DB,Postgres&quot;</span> \{'\n'}
                {'    '}--scope storage --confirmed{'\n\n'}
                <span className="text-slate-400">{'{'}</span>{'\n'}
                {'  '}<span className="text-[#A78BFA]">&quot;decision_id&quot;</span>: 1,{'\n'}
                {'  '}<span className="text-[#A78BFA]">&quot;confirmation_status&quot;</span>: <span className="text-emerald-300">&quot;user_confirmed&quot;</span>,{'\n'}
                {'  '}<span className="text-[#A78BFA]">&quot;scope&quot;</span>: <span className="text-emerald-300">&quot;storage&quot;</span>,{'\n'}
                {'  '}<span className="text-[#A78BFA]">&quot;epistemic_firewall&quot;</span>: <span className="text-emerald-300">&quot;protected&quot;</span>{'\n'}
                <span className="text-slate-400">{'}'}</span>
              </pre>
            )}

            {tab === 'mcp' && (
              <pre className="m-0 text-slate-300">
                <span className="text-slate-500">// Claude Desktop, Codex, or Cursor MCP config</span>{'\n'}
                <span className="text-slate-400">{'{'}</span>{'\n'}
                {'  '}<span className="text-[#A78BFA]">&quot;mcpServers&quot;</span>: {'{'}{'\n'}
                {'    '}<span className="text-[#A78BFA]">&quot;vidurai&quot;</span>: {'{'}{'\n'}
                {'      '}<span className="text-[#A78BFA]">&quot;command&quot;</span>: <span className="text-emerald-300">&quot;vidurai&quot;</span>,{'\n'}
                {'      '}<span className="text-[#A78BFA]">&quot;args&quot;</span>: [<span className="text-emerald-300">&quot;mcp-gateway&quot;</span>]{'\n'}
                {'    '}{'}'}{'\n'}
                {'  '}{'}'}{'\n'}
                <span className="text-slate-400">{'}'}</span>
              </pre>
            )}
          </div>
        </div>
      </div>
    </section>
  )
}
