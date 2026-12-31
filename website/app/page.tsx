import Header from '@/components/Header'
import Footer from '@/components/Footer'
import Hero from '@/components/Hero'
import Section from '@/components/Section'
import FeatureCard from '@/components/FeatureCard'
import StepCard from '@/components/StepCard'
import CodeBlock from '@/components/CodeBlock'
import Button from '@/components/Button'

const IconCompiler = (
  <svg className="w-5 h-5" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
    <path d="M12 2L2 7l10 5 10-5-10-5z" />
    <path d="M2 17l10 5 10-5" />
    <path d="M2 12l10 5 10-5" />
  </svg>
)

const IconCpu = (
  <svg className="w-5 h-5" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
    <rect x="4" y="4" width="16" height="16" rx="2" />
    <rect x="9" y="9" width="6" height="6" />
    <path d="M9 1v3M15 1v3M9 20v3M15 20v3M20 9h3M20 14h3M1 9h3M1 14h3" />
  </svg>
)

const IconPlug = (
  <svg className="w-5 h-5" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
    <path d="M12 22v-5" />
    <path d="M9 8V2M15 8V2" />
    <path d="M18 8v5a6 6 0 0 1-12 0V8z" />
  </svg>
)

const IconShield = (
  <svg className="w-5 h-5" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
    <path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z" />
    <path d="m9 12 2 2 4-4" />
  </svg>
)

const IconArchive = (
  <svg className="w-5 h-5" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
    <rect x="2" y="4" width="20" height="5" rx="1" />
    <path d="M4 9v9a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V9" />
    <path d="M10 13h4" />
  </svg>
)

const IconFeather = (
  <svg className="w-5 h-5" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
    <path d="M20 6L9 17l-5-5" />
  </svg>
)

const archLayers = [
  {
    layer: '01',
    title: 'Entry Surfaces',
    items: ['31-Tool MCP Gateway (stdio)', 'CLI (init · doctor · resume)', 'VS Code Extension IPC'],
    accent: 'border-[#7C6BFF]/40 bg-[#7C6BFF]/[0.07]',
  },
  {
    layer: '02',
    title: 'Local Trust Boundary',
    items: ['PIISanitizer (>100 KB chunked)', 'Scoped Auth & Audit Log', 'UNTRUSTED_DATA_BOUNDARY'],
    accent: 'border-amber-500/35 bg-amber-500/[0.06]',
  },
  {
    layer: '03',
    title: 'Core Engines',
    items: ['ContextCompiler (small / medium / large)', 'ProjectIntelligence & ADRs', 'Vismriti 3.0 Lifecycle'],
    accent: 'border-[#A78BFA]/35 bg-[#111521]',
  },
  {
    layer: '04',
    title: 'Optional Local AI',
    items: ['127.0.0.1:1234/v1 · LOCAL_ONLY', 'RAM/Swap Circuit Breaker', 'Deterministic Fallback'],
    accent: 'border-white/[0.12] bg-[#111521]',
  },
  {
    layer: '05',
    title: 'Local Data Plane',
    items: ['SQLite WAL (schema v15)', 'FTS5 Full-Text Index', 'Portable .jsonl.gz Archives'],
    accent: 'border-emerald-500/35 bg-emerald-500/[0.06]',
  },
]

const benchmarks = [
  {
    value: '91.3%',
    label: 'Noise Reduction',
    detail: '265 → 23 active items',
    color: 'text-[#A78BFA]',
  },
  {
    value: '100%',
    label: 'Decision Survival',
    detail: 'Confirmed ADRs protected',
    color: 'text-emerald-400',
  },
  {
    value: '88.9%',
    label: 'Retrieval Precision',
    detail: 'Up from 15.1% pre-compaction',
    color: 'text-[#A78BFA]',
  },
  {
    value: '12.76 ms',
    label: 'P95 Latency',
    detail: 'Local compile (265 items)',
    color: 'text-vidurai-text',
  },
  {
    value: '0',
    label: 'Leaks & Resurrections',
    detail: 'Zero cross-project bleed',
    color: 'text-emerald-400',
  },
]

export default function Home() {
  return (
    <>
      <Header />

      <main className="flex-1 bg-vidurai-canvas">
        <Hero />

        {/* Problem Statement */}
        <Section>
          <div className="max-w-3xl mx-auto text-center">
            <h2 className="text-2xl sm:text-3xl lg:text-4xl font-semibold tracking-tight text-vidurai-text mb-5 text-balance">
              Stop re-explaining your repository{' '}
              <span className="text-[#A78BFA]">to every new AI session.</span>
            </h2>
            <p className="text-base text-vidurai-muted leading-relaxed mb-4">
              Every time you switch coding agents or reopen a session, context resets. Architectural
              decisions get forgotten, superseded ideas reappear, and raw terminal noise hides the
              real blocker.
            </p>
            <p className="text-sm sm:text-base text-slate-200 font-medium">
              Vidurai compiles governed project continuity locally in{' '}
              <code className="px-1.5 py-0.5 rounded bg-white/[0.06] text-[#A78BFA] text-sm">~/.vidurai</code>
              —confirmed decisions stay protected, routine noise is reversibly archived.
            </p>
          </div>
        </Section>

        {/* 4-Card Multi-Agent Continuity */}
        <Section>
          <div className="text-center max-w-2xl mx-auto mb-12">
            <h2 className="text-2xl sm:text-3xl font-semibold tracking-tight text-vidurai-text mb-3">
              Built for governed multi-agent continuity
            </h2>
            <p className="text-sm sm:text-base text-vidurai-muted">
              Four core primitives that keep humans, agents, and repositories aligned locally.
            </p>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
            <StepCard number="1" title="Project Continuity & Resume">
              <p className="mb-3">
                Compile a deterministic <code className="text-slate-200">ProjectBrief</code> with{' '}
                <code className="text-slate-200">vidurai resume</code> or MCP{' '}
                <code className="text-slate-200">get_project_brief</code>.
              </p>
              <ul className="space-y-1.5 list-disc list-inside text-slate-400">
                <li>Active tasks, objectives, and pending handoffs</li>
                <li>Confirmed decisions, blockers, and contradictions</li>
                <li>Advisory drag findings (<code className="text-slate-300">advisory_only=True</code>)</li>
                <li>Evidence citations with zero cross-project bleed</li>
              </ul>
            </StepCard>

            <StepCard number="2" title="Structured ADR Decisions">
              <p className="mb-3">
                Record Architecture Decision Records on schema v15 with{' '}
                <code className="text-slate-200">vidurai decide</code> and inspect history via{' '}
                <code className="text-slate-200">vidurai decisions</code>.
              </p>
              <ul className="space-y-1.5 list-disc list-inside text-slate-400">
                <li>Rationale, rejected alternatives, scope, and reconsider triggers</li>
                <li>Storage-layer epistemic promotion firewall</li>
                <li><code className="text-slate-300">ai_inferred</code> cannot overwrite <code className="text-slate-300">user_confirmed</code></li>
                <li>Supersession history preserved without silent deletion</li>
              </ul>
            </StepCard>

            <StepCard number="3" title="31-Tool Permissioned MCP Gateway">
              <p className="mb-3">
                Connect Claude, Codex, and Cursor through{' '}
                <code className="text-slate-200">vidurai mcp-gateway</code> over stdio.
              </p>
              <ul className="space-y-1.5 list-disc list-inside text-slate-400">
                <li>Scoped credentials (<code className="text-slate-300">mcp-grant</code> / <code className="text-slate-300">mcp-revoke</code>) and audit logs</li>
                <li><code className="text-slate-300">UNTRUSTED_DATA_BOUNDARY</code> prompt-injection framing</li>
                <li>Unified <code className="text-slate-300">PIISanitizer</code> across ingress, egress, and prompts</li>
                <li>Chunked redaction for payloads &gt;100 KB (zero silent bypass)</li>
              </ul>
            </StepCard>

            <StepCard number="4" title="Vismriti 3.0 Reversible Lifecycle">
              <p className="mb-3">
                Preview safely with <code className="text-slate-200">vidurai hygiene</code>, apply with{' '}
                <code className="text-slate-200">--apply</code>, and restore via{' '}
                <code className="text-slate-200">vidurai restore &lt;archive_id&gt;</code>.
              </p>
              <ul className="space-y-1.5 list-disc list-inside text-slate-400">
                <li>Hard immunity for pinned and confirmed decisions</li>
                <li>Deterministic duplicate consolidation &amp; contradiction checks</li>
                <li>Stdlib <code className="text-slate-300">.jsonl.gz</code> archives verified by SHA-256</li>
                <li>Hard deletion cascades to SQLite, FTS5, and archives</li>
              </ul>
            </StepCard>
          </div>
        </Section>

        {/* Engineered Layered Architecture Diagram */}
        <Section>
          <div className="text-center max-w-2xl mx-auto mb-12">
            <h2 className="text-2xl sm:text-3xl font-semibold tracking-tight text-vidurai-text mb-3">
              Local-First Architecture
            </h2>
            <p className="text-sm sm:text-base text-vidurai-muted">
              Five strict runtime layers keeping secrets local, decisions immutable, and models replaceable.
            </p>
          </div>

          <div className="max-w-4xl mx-auto space-y-2.5">
            {archLayers.map((row, idx) => (
              <div key={row.layer}>
                <div className={`rounded-xl border p-4 sm:px-5 sm:py-4 flex flex-col sm:flex-row sm:items-center gap-3 sm:gap-5 ${row.accent}`}>
                  <div className="flex items-center gap-3 sm:w-52 flex-shrink-0">
                    <span className="text-[11px] font-mono text-slate-500">
                      {row.layer}
                    </span>
                    <span className="text-sm font-semibold text-vidurai-text whitespace-nowrap">
                      {row.title}
                    </span>
                  </div>
                  <div className="flex flex-wrap gap-2 flex-1">
                    {row.items.map((item) => (
                      <span
                        key={item}
                        className="px-2.5 py-1 rounded-md text-xs font-mono bg-[#090B11]/70 border border-white/[0.08] text-slate-300"
                      >
                        {item}
                      </span>
                    ))}
                  </div>
                </div>
                {idx < archLayers.length - 1 && (
                  <div className="flex justify-center py-0.5" aria-hidden="true">
                    <svg className="w-4 h-4 text-slate-600" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                      <path d="M12 5v14" />
                      <path d="m19 12-7 7-7-7" />
                    </svg>
                  </div>
                )}
              </div>
            ))}
          </div>

          <p className="mt-8 text-center text-xs sm:text-sm text-vidurai-muted">
            Note: <code className="text-slate-300">vidurai-proxy</code> and{' '}
            <code className="text-slate-300">vidurai-browser-extension</code> are{' '}
            <span className="text-amber-400">frozen / experimental prototypes</span> outside the v3.0.0-beta.1 core.
          </p>
        </Section>

        {/* Verified Local Benchmark Results */}
        <Section>
          <div className="text-center max-w-3xl mx-auto mb-10">
            <h2 className="text-2xl sm:text-3xl font-semibold tracking-tight text-vidurai-text mb-3">
              Verified Local Benchmark Results
            </h2>
            <p className="text-sm text-vidurai-muted leading-relaxed">
              Measured offline on synthetic deterministic fixtures via Vidurai&rsquo;s reproducible local suite
              (<code className="text-slate-300">python -m vidurai.eval.benchmark</code> &amp;{' '}
              <code className="text-slate-300">python -m vidurai.eval.vismriti_benchmark</code>).
              Measures retrieval, compaction, governance, and latency—not live-LLM downstream answer quality.
            </p>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-4 mb-8">
            {benchmarks.map((b) => (
              <div key={b.label} className="v-card rounded-xl p-5 text-center flex flex-col justify-center">
                <div className={`text-2xl xl:text-3xl font-semibold tracking-tight tabular-nums mb-1.5 ${b.color}`}>
                  {b.value}
                </div>
                <div className="text-xs font-medium text-vidurai-text mb-0.5">
                  {b.label}
                </div>
                <div className="text-[11px] text-slate-400">
                  {b.detail}
                </div>
              </div>
            ))}
          </div>

          <div className="text-center">
            <a
              href="https://github.com/chandantochandan/vidurai/blob/main/docs/BENCHMARKS.md"
              target="_blank"
              rel="noopener noreferrer"
              className="text-sm text-[#A78BFA] hover:text-white transition-colors"
            >
              Inspect full V-CORE-01 &amp; V-VISM-01 methodology in docs/BENCHMARKS.md →
            </a>
          </div>
        </Section>

        {/* 6-Card Features Grid */}
        <Section>
          <div className="text-center max-w-2xl mx-auto mb-12">
            <h2 className="text-2xl sm:text-3xl font-semibold tracking-tight text-vidurai-text mb-3">
              Engineered for real developer workflows
            </h2>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
            <FeatureCard title="Canonical ContextCompiler" icon={IconCompiler}>
              Deterministic hybrid scoring (FTS5 BM25, optional embeddings, task/epistemic/recency) with small, medium, and large token budgets.
            </FeatureCard>

            <FeatureCard title="Optional Local AI Runtime" icon={IconCpu}>
              Connect any OpenAI-compatible local server (<code className="text-slate-300">127.0.0.1:1234/v1</code>) with <code className="text-slate-300">LOCAL_ONLY</code> routing, RAM/swap circuit breaker, and deterministic fallback.
            </FeatureCard>

            <FeatureCard title="31-Tool MCP Gateway" icon={IconPlug}>
              Standard stdio MCP integration with scoped client credentials, audit logs, and strictly read-only hygiene inspection.
            </FeatureCard>

            <FeatureCard title="Unified Secret Redaction" icon={IconShield}>
              Redacts vendor API keys, JWT/Bearer tokens, PEM/SSH keys, credentialed URLs, and high-entropy secrets across ingress, egress, and prompts.
            </FeatureCard>

            <FeatureCard title="Safe Backup & Restore" icon={IconArchive}>
              WAL-safe SQLite snapshots with SHA-256 verification, TarSlip path defense, and credential files excluded by default.
            </FeatureCard>

            <FeatureCard title="Zero Mandatory Extras" icon={IconFeather}>
              Core Python 3.12 install works standalone—no required torch, pandas, cloud SDKs, or running LLM server.
            </FeatureCard>
          </div>
        </Section>

        {/* 3-Step Quickstart with Copy Buttons */}
        <Section id="quickstart">
          <div className="max-w-3xl mx-auto">
            <div className="text-center mb-12">
              <h2 className="text-2xl sm:text-3xl font-semibold tracking-tight text-vidurai-text mb-3">
                Get started in under 2 minutes
              </h2>
              <p className="text-sm sm:text-base text-vidurai-muted">
                Requires Python 3.12. No cloud account or API key needed.
              </p>
            </div>

            <div className="space-y-8">
              <div>
                <h3 className="text-base font-semibold text-vidurai-text mb-3">
                  1. Install &amp; initialize
                </h3>
                <CodeBlock label="bash">{`pipx install vidurai
vidurai init --path .
vidurai doctor --path .`}</CodeBlock>
              </div>

              <div>
                <h3 className="text-base font-semibold text-vidurai-text mb-3">
                  2. Record a decision &amp; resume deterministically
                </h3>
                <CodeBlock label="bash">{`vidurai decide "Use SQLite WAL + FTS5" --rationale "Zero-server local memory" --confirmed
vidurai resume --path .`}</CodeBlock>
              </div>

              <div>
                <h3 className="text-base font-semibold text-vidurai-text mb-3">
                  3. Connect your MCP client
                </h3>
                <CodeBlock label="json">{`{
  "mcpServers": {
    "vidurai": {
      "command": "vidurai",
      "args": ["mcp-gateway"]
    }
  }
}`}</CodeBlock>
              </div>
            </div>
          </div>
        </Section>

        {/* Final CTA */}
        <Section>
          <div className="max-w-3xl mx-auto text-center">
            <h2 className="text-2xl sm:text-3xl lg:text-4xl font-semibold tracking-tight text-vidurai-text mb-4 text-balance">
              Local-first memory you can{' '}
              <span className="text-[#A78BFA]">audit, govern, and trust.</span>
            </h2>
            <p className="text-sm sm:text-base text-vidurai-muted mb-8">
              Install Vidurai v3.0.0-beta.1 and run <code className="text-slate-200">vidurai resume</code> on your repository today.
            </p>
            <div className="flex flex-wrap items-center justify-center gap-3">
              <Button href="https://github.com/chandantochandan/vidurai" external variant="primary">
                View on GitHub
              </Button>
              <Button href="https://docs.vidurai.ai" external variant="secondary">
                Read the Docs
              </Button>
            </div>
          </div>
        </Section>
      </main>

      <Footer />
    </>
  )
}
