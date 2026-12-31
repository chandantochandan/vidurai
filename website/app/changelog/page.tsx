import type { Metadata } from 'next'
import Header from '@/components/Header'
import Footer from '@/components/Footer'
import ChangelogItem from '@/components/ChangelogItem'

export const metadata: Metadata = {
  title: 'Changelog — Vidurai',
  description: 'Release notes for Vidurai v3.0.0-beta.1.',
  alternates: {
    canonical: '/changelog/',
  },
  openGraph: {
    title: 'Changelog — Vidurai',
    description: 'Release notes for Vidurai v3.0.0-beta.1.',
    url: 'https://vidurai.ai/changelog/',
  },
}

export default function Changelog() {
  return (
    <>
      <Header />

      <main className="flex-1 bg-vidurai-canvas">
        <div className="max-w-3xl mx-auto px-6 py-16 sm:py-20">
          <div className="mb-12">
            <h1 className="text-3xl sm:text-4xl font-semibold tracking-tight text-vidurai-text mb-3">
              Changelog
            </h1>
            <p className="text-base text-slate-400">
              Full commit history on{' '}
              <a
                href="https://github.com/chandantochandan/vidurai/blob/main/CHANGELOG.md"
                target="_blank"
                rel="noopener noreferrer"
                className="text-[#A78BFA] hover:underline"
              >
                GitHub
              </a>
              .
            </p>
          </div>

          <ChangelogItem version="v3.0.0-beta.1" title="Developer Beta" date="2026-12-28" latest>
            <ul className="space-y-2.5 list-disc list-inside text-sm sm:text-base">
              <li>Added <code className="text-slate-200">vidurai init</code>, <code className="text-slate-200">doctor</code>, and WAL-safe <code className="text-slate-200">backup</code> / <code className="text-slate-200">backup-restore</code> (credentials excluded by default).</li>
              <li>Added structured ADR decisions (<code className="text-slate-200">vidurai decide</code>) and deterministic continuity briefs (<code className="text-slate-200">vidurai resume</code>).</li>
              <li>Shipped Vismriti 3.0 lifecycle compaction (<code className="text-slate-200">vidurai hygiene</code>) and SHA-256 verified <code className="text-slate-200">.jsonl.gz</code> restores.</li>
              <li>Expanded the permissioned stdio MCP gateway (<code className="text-slate-200">vidurai mcp-gateway</code>) to 31 tools with secret redaction and untrusted-data framing.</li>
              <li>Added optional OpenAI-compatible <code className="text-slate-200">LOCAL_ONLY</code> AI runtime (<code className="text-slate-200">vidurai ai-status</code>) with RAM/swap circuit breaker and deterministic fallback.</li>
            </ul>
          </ChangelogItem>

          <ChangelogItem version="v2.2.0" title="Foundation & VS Code IPC">
            <ul className="space-y-2 list-disc list-inside text-sm sm:text-base">
              <li>Local SQLite storage under <code className="text-slate-200">~/.vidurai</code> and VS Code extension IPC bridge.</li>
              <li>Legacy HTTP MCP server (<code className="text-slate-200">vidurai server</code>) deprecated in favor of <code className="text-slate-200">vidurai mcp-gateway</code>.</li>
            </ul>
          </ChangelogItem>
        </div>
      </main>

      <Footer />
    </>
  )
}
