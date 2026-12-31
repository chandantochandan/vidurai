import type { Metadata } from 'next'
import Header from '@/components/Header'
import Footer from '@/components/Footer'
import ChangelogItem from '@/components/ChangelogItem'

export const metadata: Metadata = {
  title: 'Changelog — Vidurai',
  description: 'Release history for Vidurai, including v3.0.0-beta.1 (ContextCompiler, Vismriti 3.0, 31-tool MCP gateway, and local AI runtime).',
  alternates: {
    canonical: '/changelog/',
  },
  openGraph: {
    title: 'Changelog — Vidurai',
    description: 'Verified release milestones for Vidurai v3.0.0-beta.1.',
    url: 'https://vidurai.ai/changelog/',
  },
}

export default function Changelog() {
  return (
    <>
      <Header />

      <main className="flex-1 bg-vidurai-canvas">
        <div className="max-w-4xl mx-auto px-6 py-16 sm:py-20">
          <div className="text-center max-w-2xl mx-auto mb-14">
            <h1 className="text-3xl sm:text-4xl lg:text-5xl font-semibold tracking-tight text-vidurai-text mb-4">
              Changelog
            </h1>
            <p className="text-base text-vidurai-muted">
              Verified release milestones. See{' '}
              <a
                href="https://github.com/chandantochandan/vidurai/blob/main/CHANGELOG.md"
                target="_blank"
                rel="noopener noreferrer"
                className="text-[#A78BFA] hover:underline"
              >
                CHANGELOG.md
              </a>{' '}
              on GitHub for full notes.
            </p>
          </div>

          <ChangelogItem version="v3.0.0-beta.1" title="Developer Beta Readiness (3.0.0b1)" date="2026-12-28" latest>
            <ul className="space-y-2.5 list-disc list-inside">
              <li>
                <strong className="text-vidurai-text">Onboarding &amp; Backup (V-PROD-01):</strong> Added <code className="text-slate-200">vidurai init</code>, <code className="text-slate-200">vidurai doctor</code>, WAL-safe <code className="text-slate-200">vidurai backup</code> / <code className="text-slate-200">backup-restore</code> (credentials excluded by default, TarSlip &amp; SHA-256 verification), and read-only <code className="text-slate-200">/api/v3/*</code> inspector endpoints.
              </li>
              <li>
                <strong className="text-vidurai-text">Vismriti 3.0 Lifecycle (V-VISM-01):</strong> Policy-driven duplicate consolidation, deterministic contradiction detection, hard protection for pinned and confirmed decisions, portable <code className="text-slate-200">.jsonl.gz</code> archives, <code className="text-slate-200">vidurai hygiene [--apply]</code>, <code className="text-slate-200">vidurai restore</code>, and read-only MCP <code className="text-slate-200">get_memory_hygiene_report</code> (31 total MCP tools).
              </li>
              <li>
                <strong className="text-vidurai-text">Project Intelligence (V-PROJ-01):</strong> Structured ADR decisions (<code className="text-slate-200">vidurai decide</code> / <code className="text-slate-200">decisions</code>), unified <code className="text-slate-200">ProjectBrief</code> (<code className="text-slate-200">vidurai resume</code>), and macOS dynamic swap calibration.
              </li>
              <li>
                <strong className="text-vidurai-text">Local AI Runtime (V-AI-01):</strong> Provider-neutral OpenAI-compatible local adapter (<code className="text-slate-200">127.0.0.1:1234/v1</code>, <code className="text-slate-200">LOCAL_ONLY</code>), RAM/swap circuit breaker, grounded citation validation, automatic deterministic fallback, and <code className="text-slate-200">vidurai ai-status</code>.
              </li>
              <li>
                <strong className="text-vidurai-text">ContextCompiler (V-CORE-01):</strong> Deterministic hybrid scoring, token budget tiers (<code className="text-slate-200">small</code> / <code className="text-slate-200">medium</code> / <code className="text-slate-200">large</code>), epistemic promotion firewall, and reproducible 3-way eval suite.
              </li>
              <li>
                <strong className="text-vidurai-text">Unified Security Gate (V-SEC-01):</strong> Upgraded <code className="text-slate-200">PIISanitizer</code> (multi-class vendor keys, JWT/Bearer, PEM/SSH, credentialed URLs, entropy KV, &gt;100 KB chunked scanning), <code className="text-slate-200">UNTRUSTED_DATA_BOUNDARY</code> prompt framing, strict loopback routing, and atomic SQLite + FTS5 + archive deletion.
              </li>
              <li>
                <strong className="text-vidurai-text">Enterprise Governance (V-ENT-01):</strong> Added generic <code className="text-slate-200">BusinessAppAdapter</code>, versioned <code className="text-slate-200">TenantIntelligenceContract</code>, and state-bound Class A–D approval registry.
              </li>
            </ul>
          </ChangelogItem>

          <ChangelogItem version="v2.2.0" title="Foundation & VS Code Integration">
            <ul className="space-y-2 list-disc list-inside">
              <li>
                <strong className="text-vidurai-text">Storage &amp; IPC:</strong> Local-first SQLite storage under <code className="text-slate-200">~/.vidurai</code> with VS Code extension IPC bridge.
              </li>
              <li>
                <strong className="text-vidurai-text">Deprecation:</strong> Legacy HTTP MCP server (<code className="text-slate-200">vidurai server</code>) is deprecated in v3.0.0-beta.1 in favor of <code className="text-slate-200">vidurai mcp-gateway</code>.
              </li>
            </ul>
          </ChangelogItem>

          <ChangelogItem version="v2.0.0" title="SF-V2 Architecture Rewrite">
            <ul className="space-y-2 list-disc list-inside">
              <li>
                <strong className="text-vidurai-text">Dual-trace memory:</strong> Introduced verbatim + gist storage, salience scoring, pinning, and append-only <code className="text-slate-200">forgetting_ledger.jsonl</code>.
              </li>
              <li>
                <strong className="text-vidurai-text">Shared event schema:</strong> Unified event envelope across SDK, daemon, and editor integrations.
              </li>
              <li>
                <strong className="text-vidurai-text">Prototypes:</strong> Browser extension and proxy components are currently frozen/experimental prototypes outside the v3.0 core.
              </li>
            </ul>
          </ChangelogItem>
        </div>
      </main>

      <Footer />
    </>
  )
}
