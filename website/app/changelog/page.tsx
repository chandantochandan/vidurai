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

      <main className="flex-1 bg-v-bg">
        <div className="max-w-3xl mx-auto px-6 py-16 sm:py-20">
          <div className="mb-12">
            <h1 className="text-[36px] sm:text-[44px] font-semibold tracking-tight text-v-text mb-3">
              Changelog
            </h1>
            <p className="text-[16px] text-v-text-secondary">
              Full release history is maintained on{' '}
              <a
                href="https://github.com/chandantochandan/vidurai/blob/main/CHANGELOG.md"
                target="_blank"
                rel="noopener noreferrer"
                className="text-v-accent hover:underline"
              >
                GitHub
              </a>
              .
            </p>
          </div>

          <ChangelogItem version="v3.0.0-beta.1" title="Developer Beta" date="2026-12-28" latest>
            <ul className="space-y-2.5 list-disc list-inside">
              <li>Added <code className="text-v-text text-[14px]">vidurai init</code>, <code className="text-v-text text-[14px]">doctor</code>, and WAL-safe <code className="text-v-text text-[14px]">backup</code> / <code className="text-v-text text-[14px]">backup-restore</code> with credentials excluded by default.</li>
              <li>Added structured ADR decisions (<code className="text-v-text text-[14px]">vidurai decide</code>) and deterministic continuity briefs (<code className="text-v-text text-[14px]">vidurai resume</code>).</li>
              <li>Shipped Vismriti 3.0 lifecycle compaction (<code className="text-v-text text-[14px]">vidurai hygiene</code>) and SHA-256 verified <code className="text-v-text text-[14px]">.jsonl.gz</code> restores.</li>
              <li>Expanded the permissioned stdio MCP gateway (<code className="text-v-text text-[14px]">vidurai mcp-gateway</code>) to 31 tools with unified secret redaction and untrusted-data framing.</li>
              <li>Added optional OpenAI-compatible <code className="text-v-text text-[14px]">LOCAL_ONLY</code> AI runtime (<code className="text-v-text text-[14px]">vidurai ai-status</code>) with RAM/swap circuit breaker and deterministic fallback.</li>
            </ul>
          </ChangelogItem>

          <ChangelogItem version="v2.2.0" title="Foundation & VS Code IPC">
            <ul className="space-y-2 list-disc list-inside">
              <li>Local SQLite storage under <code className="text-v-text text-[14px]">~/.vidurai</code> and VS Code extension IPC bridge.</li>
              <li>Legacy HTTP MCP server (<code className="text-v-text text-[14px]">vidurai server</code>) deprecated in favor of <code className="text-v-text text-[14px]">vidurai mcp-gateway</code>.</li>
            </ul>
          </ChangelogItem>
        </div>
      </main>

      <Footer />
    </>
  )
}
