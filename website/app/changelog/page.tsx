import type { Metadata } from 'next'
import Header from '@/components/Header'
import Footer from '@/components/Footer'
import Section from '@/components/Section'
import ChangelogItem from '@/components/ChangelogItem'

export const metadata: Metadata = {
  title: 'Changelog — Vidurai',
  description: 'Release history for Vidurai, including v3.0.0-beta.1.',
}

export default function Changelog() {
  return (
    <>
      <Header />

      <main>
        <Section className="bg-gradient-to-b from-bg-deep to-black pt-24">
          <div className="text-center max-w-4xl mx-auto mb-16">
            <h1 className="text-4xl sm:text-5xl lg:text-6xl font-bold mb-6">
              Changelog
            </h1>
            <p className="text-lg sm:text-xl text-slate-400">
              Verified release milestones for Vidurai.<br />
              See the full repository <a href="https://github.com/chandantochandan/vidurai/blob/main/CHANGELOG.md" target="_blank" rel="noopener noreferrer" className="text-vidurai-purple hover:underline">CHANGELOG.md</a> for complete details.
            </p>
          </div>

          <div className="max-w-4xl mx-auto">
            <ChangelogItem version="v3.0.0-beta.1" title="Developer Beta Readiness (3.0.0b1)">
              <ul className="space-y-3 list-disc list-inside">
                <li>
                  <strong className="text-white">Onboarding &amp; Backup (V-PROD-01):</strong> Added <code className="text-slate-200">vidurai init</code>, <code className="text-slate-200">vidurai doctor</code>, WAL-safe <code className="text-slate-200">vidurai backup</code> / <code className="text-slate-200">backup-restore</code> (credentials excluded by default, TarSlip &amp; SHA-256 verification), and read-only <code className="text-slate-200">/api/v3/*</code> inspector endpoints.
                </li>
                <li>
                  <strong className="text-white">Vismriti 3.0 Lifecycle (V-VISM-01):</strong> Policy-driven duplicate consolidation, deterministic contradiction detection, hard protection for pinned and confirmed decisions, portable <code className="text-slate-200">.jsonl.gz</code> archives, <code className="text-slate-200">vidurai hygiene [--apply]</code>, <code className="text-slate-200">vidurai restore</code>, and read-only MCP <code className="text-slate-200">get_memory_hygiene_report</code> (31 total MCP tools).
                </li>
                <li>
                  <strong className="text-white">Project Intelligence (V-PROJ-01):</strong> Structured ADR decisions (<code className="text-slate-200">vidurai decide</code> / <code className="text-slate-200">decisions</code>), unified <code className="text-slate-200">ProjectBrief</code> (<code className="text-slate-200">vidurai resume</code>), and macOS dynamic swap calibration.
                </li>
                <li>
                  <strong className="text-white">Local AI Runtime (V-AI-01):</strong> Provider-neutral OpenAI-compatible local adapter (<code className="text-slate-200">127.0.0.1:1234/v1</code>, <code className="text-slate-200">LOCAL_ONLY</code>), RAM/swap circuit breaker, grounded citation validation, automatic deterministic fallback, and <code className="text-slate-200">vidurai ai-status</code>.
                </li>
                <li>
                  <strong className="text-white">ContextCompiler (V-CORE-01):</strong> Deterministic hybrid scoring, token budget tiers (<code className="text-slate-200">small</code> / <code className="text-slate-200">medium</code> / <code className="text-slate-200">large</code>), epistemic promotion firewall, and reproducible 3-way eval suite.
                </li>
                <li>
                  <strong className="text-white">Unified Security Gate (V-SEC-01):</strong> Upgraded <code className="text-slate-200">PIISanitizer</code> (multi-class vendor keys, JWT/Bearer, PEM/SSH, credentialed URLs, entropy KV, &gt;100 KB chunked scanning), <code className="text-slate-200">UNTRUSTED_DATA_BOUNDARY</code> prompt framing, strict loopback routing, and atomic SQLite + FTS5 + archive deletion.
                </li>
              </ul>
            </ChangelogItem>

            <ChangelogItem version="v2.2.0" title="Foundation &amp; VS Code Integration">
              <ul className="space-y-3 list-disc list-inside">
                <li>
                  <strong className="text-white">Storage &amp; IPC:</strong> Local-first SQLite storage under <code className="text-slate-200">~/.vidurai</code> with VS Code extension IPC bridge.
                </li>
                <li>
                  <strong className="text-white">Note:</strong> Legacy HTTP MCP server (<code className="text-slate-200">vidurai server</code>) is deprecated in v3.0.0-beta.1 in favor of <code className="text-slate-200">vidurai mcp-gateway</code>.
                </li>
              </ul>
            </ChangelogItem>

            <ChangelogItem version="v2.0.0" title="SF-V2 Architecture Rewrite">
              <ul className="space-y-3 list-disc list-inside">
                <li>
                  <strong className="text-white">Dual-trace memory:</strong> Introduced verbatim + gist storage, salience scoring, pinning, and append-only <code className="text-slate-200">forgetting_ledger.jsonl</code>.
                </li>
                <li>
                  <strong className="text-white">Shared event schema:</strong> Unified event envelope across SDK, daemon, and editor integrations.
                </li>
                <li>
                  <strong className="text-white">Prototypes:</strong> Browser extension and proxy components are currently frozen/experimental prototypes outside the v3.0 core.
                </li>
              </ul>
            </ChangelogItem>

            <div className="mt-16 p-6 sm:p-8 bg-bg-soft border border-slate-800 rounded-xl text-center">
              <p className="text-slate-400 italic">
                विस्मृति भी विद्या है — sometimes the best upgrade is retiring legacy claims and keeping what can be verified.
              </p>
            </div>
          </div>
        </Section>
      </main>

      <Footer />
    </>
  )
}
