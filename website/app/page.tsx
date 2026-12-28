import Header from '@/components/Header'
import Footer from '@/components/Footer'
import Hero from '@/components/Hero'
import Section from '@/components/Section'
import FeatureCard from '@/components/FeatureCard'
import StepCard from '@/components/StepCard'
import CodeBlock from '@/components/CodeBlock'
import Button from '@/components/Button'

export default function Home() {
  return (
    <>
      <Header />

      <main>
        {/* Hero Section */}
        <Hero />

        {/* Why Vidurai Exists */}
        <Section className="bg-bg-deep">
          <div className="text-center max-w-4xl mx-auto">
            <h2 className="text-3xl sm:text-4xl lg:text-5xl font-bold mb-8 sm:mb-12 text-balance">
              Stop re-explaining your project{' '}
              <span className="text-vidurai-purple">to every new AI session.</span>
            </h2>

            <div className="text-left space-y-6 text-base sm:text-lg lg:text-xl text-slate-400 leading-relaxed">
              <p>
                Every time you switch between coding agents or open a new session, context resets.
                Architectural decisions get forgotten, superseded ideas come back as suggestions,
                and noisy terminal logs drown out the real blocker.
              </p>

              <p className="pt-4 text-xl sm:text-2xl text-white font-semibold">
                Vidurai compiles governed project continuity locally in <code className="text-vidurai-purple">~/.vidurai</code>.
              </p>

              <p className="text-vidurai-purple text-lg sm:text-xl font-medium">
                Confirmed decisions stay protected. Routine noise is consolidated and reversibly archived.
              </p>
            </div>
          </div>
        </Section>

        {/* Core Capabilities */}
        <Section className="bg-black">
          <h2 className="text-3xl sm:text-4xl lg:text-5xl font-bold mb-12 sm:mb-16 text-center">
            Built for governed multi-agent continuity
          </h2>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-6 sm:gap-8">
            <StepCard number="1" title="Project Continuity &amp; Resume">
              <p className="mb-4">
                Generate a deterministic <code className="text-vidurai-purple">ProjectBrief</code> with{' '}
                <code className="text-slate-200">vidurai resume</code> or MCP{' '}
                <code className="text-slate-200">get_project_brief</code>.
              </p>
              <ul className="space-y-2 list-disc list-inside">
                <li>Active tasks, objectives, and pending handoffs</li>
                <li>Confirmed decisions, blockers, and contradictions</li>
                <li>Advisory drag findings (<code className="text-slate-300">advisory_only=True</code>)</li>
                <li>Evidence citations with zero cross-project bleed</li>
              </ul>
            </StepCard>

            <StepCard number="2" title="Structured ADR Decisions">
              <p className="mb-4">
                Record Architecture Decision Records on schema v15 with{' '}
                <code className="text-slate-200">vidurai decide</code> and list history via{' '}
                <code className="text-slate-200">vidurai decisions</code>.
              </p>
              <ul className="space-y-2 list-disc list-inside">
                <li>Rationale, rejected alternatives, scope, and reconsider triggers</li>
                <li>Epistemic promotion firewall in the storage layer</li>
                <li><code className="text-slate-300">ai_inferred</code> claims cannot overwrite <code className="text-slate-300">user_confirmed</code> facts</li>
                <li>Full supersession history preserved without silent deletion</li>
              </ul>
            </StepCard>

            <StepCard number="3" title="31-Tool Permissioned MCP Gateway">
              <p className="mb-4">
                Connect Claude, Codex, and Cursor through{' '}
                <code className="text-slate-200">vidurai mcp-gateway</code> over stdio.
              </p>
              <ul className="space-y-2 list-disc list-inside">
                <li>Scoped credentials (<code className="text-slate-300">mcp-grant</code> / <code className="text-slate-300">mcp-revoke</code>) and audit logging</li>
                <li>Context Capsules with <code className="text-slate-300">UNTRUSTED_DATA_BOUNDARY</code> framing</li>
                <li>Unified <code className="text-slate-300">PIISanitizer</code> across ingress, egress, and outbound prompts</li>
                <li>Chunked redaction for payloads &gt;100 KB (zero silent bypass)</li>
              </ul>
            </StepCard>

            <StepCard number="4" title="Vismriti 3.0 Reversible Lifecycle">
              <p className="mb-4">
                Preview safely with <code className="text-slate-200">vidurai hygiene</code>, apply compaction with{' '}
                <code className="text-slate-200">--apply</code>, and restore anytime via{' '}
                <code className="text-slate-200">vidurai restore &lt;archive_id&gt;</code>.
              </p>
              <ul className="space-y-2 list-disc list-inside">
                <li>Hard immunity for pinned memories and confirmed decisions</li>
                <li>Deterministic duplicate consolidation &amp; contradiction detection</li>
                <li>Stdlib <code className="text-slate-300">.jsonl.gz</code> cold archives verified by SHA-256</li>
                <li>Hard deletion cascades to SQLite, FTS5, and cold archives</li>
              </ul>
            </StepCard>
          </div>
        </Section>

        {/* Architecture */}
        <Section className="bg-bg-soft">
          <h2 className="text-3xl sm:text-4xl lg:text-5xl font-bold mb-12 text-center">
            7-Layer Local-First Architecture
          </h2>

          <div className="max-w-3xl mx-auto">
            <CodeBlock>
{`Developer & Agent Surfaces
├─ CLI (init, doctor, decide, resume, hygiene, restore, backup)
├─ 31-Tool Stdio MCP Gateway (vidurai mcp-gateway)
└─ Loopback Human Control Inspector (127.0.0.1:7788, /api/v3/* RO)
     ↓
Project Intelligence & Canonical ContextCompiler
├─ Structured ADRs (DecisionRegistry) & ProjectBrief
├─ Hard Scope & Supersession Filters → Hybrid Scoring
└─ Token Budget Tiers: small (1000) / medium (2500) / large (6000)
     ↓
Security, Vismriti 3.0 & Optional Local AI
├─ PIISanitizer + UNTRUSTED_DATA_BOUNDARY + Epistemic Firewall
├─ Reversible .jsonl.gz Archives (SHA-256) + Purge Propagation
└─ Optional LOCAL_ONLY Runtime (127.0.0.1:1234/v1, RAM/Swap Breaker)
     ↓
~/.vidurai/memory.db (SQLite WAL, schema v15 + FTS5)`}
            </CodeBlock>

            <p className="mt-8 text-center text-sm sm:text-base text-slate-400">
              Optional components: <span className="text-slate-200">vidurai-proxy</span> and{' '}
              <span className="text-slate-200">vidurai-browser-extension</span> are currently{' '}
              <span className="text-amber-400 font-medium">frozen / experimental prototypes</span> outside the v3.0.0-beta.1 core.
            </p>
          </div>
        </Section>

        {/* Reproducible Benchmark Highlights */}
        <Section className="bg-black">
          <h2 className="text-3xl sm:text-4xl lg:text-5xl font-bold mb-6 text-center">
            Verified Local Benchmark Results
          </h2>
          <p className="text-center text-sm sm:text-base text-slate-400 max-w-3xl mx-auto mb-12">
            Measured offline on synthetic deterministic fixtures via Vidurai&rsquo;s reproducible local benchmark suite
            (<code className="text-vidurai-purple">python -m vidurai.eval.benchmark</code> and{' '}
            <code className="text-vidurai-purple">python -m vidurai.eval.vismriti_benchmark</code>).
            These measure retrieval, compaction, governance, and latency—not live-LLM downstream answer quality.
          </p>

          <div className="grid grid-cols-2 lg:grid-cols-5 gap-4 sm:gap-6 max-w-6xl mx-auto mb-8">
            <div className="bg-bg-soft border border-slate-800 rounded-xl p-6 text-center">
              <div className="text-3xl sm:text-4xl font-bold text-vidurai-purple mb-2">91.3%</div>
              <div className="text-xs sm:text-sm text-slate-400">Noise reduction<br />(265 → 23 active)</div>
            </div>
            <div className="bg-bg-soft border border-slate-800 rounded-xl p-6 text-center">
              <div className="text-3xl sm:text-4xl font-bold text-emerald-400 mb-2">100%</div>
              <div className="text-xs sm:text-sm text-slate-400">Confirmed decision<br />survival rate</div>
            </div>
            <div className="bg-bg-soft border border-slate-800 rounded-xl p-6 text-center">
              <div className="text-3xl sm:text-4xl font-bold text-vidurai-purple mb-2">15.1→88.9%</div>
              <div className="text-xs sm:text-sm text-slate-400">Retrieval precision<br />(before → after)</div>
            </div>
            <div className="bg-bg-soft border border-slate-800 rounded-xl p-6 text-center">
              <div className="text-3xl sm:text-4xl font-bold text-white mb-2">12.76 ms</div>
              <div className="text-xs sm:text-sm text-slate-400">P95 compilation<br />latency (265 items)</div>
            </div>
            <div className="bg-bg-soft border border-slate-800 rounded-xl p-6 text-center col-span-2 lg:col-span-1">
              <div className="text-3xl sm:text-4xl font-bold text-emerald-400 mb-2">0</div>
              <div className="text-xs sm:text-sm text-slate-400">Cross-project leaks<br />&amp; resurrections</div>
            </div>
          </div>

          <div className="text-center text-sm text-slate-400">
            <a
              href="https://github.com/chandantochandan/vidurai/blob/main/docs/BENCHMARKS.md"
              target="_blank"
              rel="noopener noreferrer"
              className="text-vidurai-purple hover:underline"
            >
              Inspect full V-CORE-01 &amp; V-VISM-01 methodology in docs/BENCHMARKS.md →
            </a>
          </div>
        </Section>

        {/* Features */}
        <Section className="bg-bg-deep">
          <h2 className="text-3xl sm:text-4xl lg:text-5xl font-bold mb-12 sm:mb-16 text-center">
            Features built for real engineering teams
          </h2>

          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6 sm:gap-8">
            <FeatureCard title="Canonical ContextCompiler" icon="🧠">
              Deterministic hybrid scoring (FTS5 BM25, optional embeddings, task/epistemic/recency) with small, medium, and large token budgets.
            </FeatureCard>

            <FeatureCard title="Optional Local AI Runtime" icon="🖥️">
              Connect any OpenAI-compatible local server (<code className="text-slate-300">127.0.0.1:1234/v1</code>) with <code className="text-slate-300">LOCAL_ONLY</code> routing, RAM/swap circuit breaker, and deterministic fallback.
            </FeatureCard>

            <FeatureCard title="31-Tool MCP Gateway" icon="🔌">
              Standard stdio MCP integration with scoped client credentials, audit logs, and read-only hygiene inspection.
            </FeatureCard>

            <FeatureCard title="Unified Secret Redaction" icon="🔒">
              Redacts vendor API keys, JWT/Bearer tokens, PEM/SSH keys, credentialed URLs, and high-entropy secrets across ingress, egress, and outbound prompts.
            </FeatureCard>

            <FeatureCard title="Safe Backup &amp; Restore" icon="💾">
              WAL-safe SQLite snapshots with SHA-256 verification, TarSlip path defense, and credential files excluded by default.
            </FeatureCard>

            <FeatureCard title="Zero Mandatory Extras" icon="⚡">
              Core Python 3.12 install works standalone—no required torch, pandas, cloud SDKs, or running LLM server.
            </FeatureCard>
          </div>
        </Section>

        {/* Installation */}
        <Section id="quickstart" className="bg-black">
          <h2 className="text-3xl sm:text-4xl lg:text-5xl font-bold mb-12 sm:mb-16 text-center">
            Get started in under 2 minutes
          </h2>

          <div className="space-y-8 sm:space-y-12 max-w-3xl mx-auto">
            <div>
              <h3 className="text-2xl sm:text-3xl font-bold mb-4 text-white">
                1. Install &amp; initialize
              </h3>
              <CodeBlock>
{`pipx install vidurai
vidurai init --path .
vidurai doctor --path .`}
              </CodeBlock>
              <p className="mt-4 text-slate-400">
                Requires Python 3.12. Creates <code className="text-slate-200">~/.vidurai/memory.db</code> (SQLite WAL, schema v15) and verifies FTS5 and <code className="text-slate-200">PIISanitizer</code> health.
              </p>
            </div>

            <div>
              <h3 className="text-2xl sm:text-3xl font-bold mb-4 text-white">
                2. Resume context deterministically
              </h3>
              <CodeBlock>
{`vidurai decide "Use SQLite WAL + FTS5" --rationale "Zero-server local memory" --confirmed
vidurai resume --path .`}
              </CodeBlock>
              <p className="mt-4 text-slate-400">
                Produces a structured, citation-backed continuity brief—no LLM required. Add <code className="text-slate-200">--ai</code> when a local server is running.
              </p>
            </div>

            <div>
              <h3 className="text-2xl sm:text-3xl font-bold mb-4 text-white">
                3. Connect your MCP client
              </h3>
              <CodeBlock>
{`{
  "mcpServers": {
    "vidurai": {
      "command": "vidurai",
      "args": ["mcp-gateway"]
    }
  }
}`}
              </CodeBlock>
            </div>
          </div>
        </Section>

        {/* Philosophy */}
        <Section className="bg-gradient-to-b from-bg-soft to-bg-deep">
          <div className="text-center max-w-4xl mx-auto">
            <h2 className="text-3xl sm:text-4xl lg:text-5xl font-bold mb-8">
              <span className="text-vidurai-purple">विस्मृति भी विद्या है</span>
              <br />
              <span className="text-2xl sm:text-3xl lg:text-4xl mt-4 block text-slate-300">
                — Forgetting too is knowledge.
              </span>
            </h2>

            <div className="text-left space-y-6 text-base sm:text-lg lg:text-xl text-slate-400 leading-relaxed mt-12">
              <p>
                Good engineering memory is not an infinite log dump. It keeps confirmed decisions,
                active blockers, and open contradictions sharp while consolidating and reversibly
                archiving routine noise.
              </p>

              <ul className="space-y-2 list-disc list-inside pl-6">
                <li>Evidence is separated from interpretation, counsel, and human decision.</li>
                <li>Retrieved context is always framed as untrusted historical data.</li>
                <li>Hard deletions propagate atomically to SQLite, FTS5, and cold archives.</li>
              </ul>
            </div>
          </div>
        </Section>

        {/* Final CTA */}
        <Section className="bg-black">
          <div className="text-center max-w-4xl mx-auto">
            <h2 className="text-3xl sm:text-4xl lg:text-5xl font-bold mb-6 sm:mb-8 text-balance">
              Local-first memory you can{' '}
              <span className="text-vidurai-purple">audit, govern, and trust.</span>
            </h2>

            <p className="text-lg sm:text-xl lg:text-2xl text-slate-400 mb-8 sm:mb-12">
              Install Vidurai v3.0.0-beta.1 and run <code className="text-slate-200">vidurai resume</code> on your repository today.
            </p>

            <div className="flex flex-col sm:flex-row items-center justify-center gap-4 sm:gap-6 mb-6">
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
