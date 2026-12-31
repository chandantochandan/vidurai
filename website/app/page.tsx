import Header from '@/components/Header'
import Footer from '@/components/Footer'
import Hero from '@/components/Hero'
import CodeBlock from '@/components/CodeBlock'
import Button from '@/components/Button'

const WORKFLOW_STEPS = [
  { step: '01', title: 'Remember', desc: 'Capture decisions, tasks, blockers, and session evidence locally.' },
  { step: '02', title: 'Govern', desc: 'Enforce scope, secret redaction, and epistemic protection.' },
  { step: '03', title: 'Refine', desc: 'Consolidate noise and archive stale logs reversibly.' },
  { step: '04', title: 'Continue', desc: 'Resume any agent with a concise, citation-backed brief.' },
]

const CAPABILITIES = [
  {
    title: 'Project Continuity',
    desc: 'Compile deterministic briefs with objectives, blockers, and handoffs so new agent sessions start aligned.',
    icon: (
      <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.75" strokeLinecap="round" strokeLinejoin="round">
        <path d="M12 2L2 7l10 5 10-5-10-5z" />
        <path d="M2 17l10 5 10-5" />
        <path d="M2 12l10 5 10-5" />
      </svg>
    ),
  },
  {
    title: 'Decision Intelligence',
    desc: 'Record structured ADRs with rationale and rejected alternatives while blocking unconfirmed overwrites.',
    icon: (
      <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.75" strokeLinecap="round" strokeLinejoin="round">
        <circle cx="12" cy="12" r="9" />
        <path d="m9 12 2 2 4-4" />
      </svg>
    ),
  },
  {
    title: 'Context Governance',
    desc: 'Scope MCP access with audited credentials, unified secret redaction, and untrusted-data framing.',
    icon: (
      <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.75" strokeLinecap="round" strokeLinejoin="round">
        <path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z" />
        <path d="M12 8v4M12 16h.01" />
      </svg>
    ),
  },
  {
    title: 'Vismriti Lifecycle',
    desc: 'Preview hygiene safely, compact duplicate noise into SHA-256 verified archives, and restore anytime.',
    icon: (
      <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.75" strokeLinecap="round" strokeLinejoin="round">
        <rect x="2" y="4" width="20" height="5" rx="1" />
        <path d="M4 9v9a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V9" />
        <path d="M10 13h4" />
      </svg>
    ),
  },
]

export default function Home() {
  return (
    <>
      <Header />

      <main className="flex-1 bg-v-bg">
        {/* Section 1: Hero */}
        <Hero />

        {/* Section 2: Visual Centerpiece (Product Brief Preview) */}
        <section id="product" className="pb-20 sm:pb-24 px-6">
          <div className="max-w-[920px] mx-auto">
            <div className="rounded-2xl border border-v-border bg-v-surface shadow-2xl shadow-black/50 overflow-hidden">
              {/* Top chrome */}
              <div className="flex items-center justify-between px-5 py-3.5 border-b border-v-border bg-v-card/70">
                <div className="flex items-center gap-2.5 text-sm font-medium text-v-text">
                  <span className="w-2 h-2 rounded-full bg-v-accent" />
                  Vidurai · Project Brief
                  <span className="text-v-text-muted font-mono text-xs">/ payment-service</span>
                </div>
                <span className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-xs font-medium bg-v-success/10 text-v-success border border-v-success/30">
                  <span className="w-1.5 h-1.5 rounded-full bg-v-success" />
                  Context ready
                </span>
              </div>

              {/* Brief body */}
              <div className="grid grid-cols-1 md:grid-cols-2 divide-y md:divide-y-0 md:divide-x divide-v-border/70">
                <div className="p-6 space-y-5">
                  <div>
                    <div className="text-[11px] font-mono uppercase tracking-wider text-v-text-muted mb-1.5">
                      Current objective
                    </div>
                    <p className="text-[15px] text-v-text leading-relaxed">
                      Ship idempotent webhook retries and finalize refund reconciliation before v2 cutover.
                    </p>
                  </div>

                  <div>
                    <div className="text-[11px] font-mono uppercase tracking-wider text-v-text-muted mb-1.5">
                      Confirmed decision
                    </div>
                    <div className="rounded-xl border border-v-border bg-v-card/60 p-3.5">
                      <div className="flex items-center justify-between gap-2 mb-1">
                        <span className="text-xs font-mono text-v-accent">ADR-012</span>
                        <span className="text-[11px] font-mono text-v-success">User confirmed</span>
                      </div>
                      <p className="text-sm text-v-text-secondary">
                        Persist outbound idempotency keys in SQLite WAL before enqueueing payment retries.
                      </p>
                    </div>
                  </div>
                </div>

                <div className="p-6 space-y-5">
                  <div>
                    <div className="text-[11px] font-mono uppercase tracking-wider text-v-text-muted mb-1.5">
                      Active blocker
                    </div>
                    <div className="rounded-xl border border-v-error/25 bg-v-error/[0.06] p-3.5 text-sm text-v-text-secondary">
                      Stripe duplicate-delivery test fails intermittently under concurrent worker restart.
                    </div>
                  </div>

                  <div>
                    <div className="text-[11px] font-mono uppercase tracking-wider text-v-text-muted mb-1.5">
                      Pending handoff
                    </div>
                    <div className="rounded-xl border border-v-border bg-v-card/60 p-3.5 text-sm text-v-text-secondary">
                      Verify <code className="text-v-text text-[13px]">webhooks/retry.py</code> lock acquisition against timeout fixture.
                    </div>
                  </div>
                </div>
              </div>

              {/* CLI output strip */}
              <div className="border-t border-v-border bg-v-bg/90 px-5 py-4 font-mono text-[13px] flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
                <div className="text-v-text">
                  <span className="text-v-accent mr-2">❯</span>
                  vidurai resume --path .
                </div>
                <div className="flex flex-wrap items-center gap-x-5 gap-y-1 text-xs text-v-success">
                  <span>✓ Project context compiled</span>
                  <span>✓ Confirmed decisions included</span>
                  <span>✓ Relevant evidence attached</span>
                </div>
              </div>
            </div>
            <p className="mt-3 text-center text-xs text-v-text-muted">
              Illustrative example based on Vidurai CLI brief structure.
            </p>
          </div>
        </section>

        {/* Section 3: The Problem (Before / After) */}
        <section className="bg-v-section border-t border-v-border/70 py-20 sm:py-24 px-6">
          <div className="max-w-[1200px] mx-auto">
            <h2 className="text-[28px] sm:text-[40px] font-semibold tracking-tight text-v-text text-center mb-12 text-balance">
              AI agents are powerful. Their project memory isn&apos;t.
            </h2>

            <div className="grid grid-cols-1 md:grid-cols-2 gap-6 max-w-4xl mx-auto">
              <div className="rounded-2xl border border-v-border bg-v-surface p-7">
                <h3 className="text-[20px] sm:text-[22px] font-semibold text-v-text mb-5">
                  Without Vidurai
                </h3>
                <ul className="space-y-3.5 text-[16px] text-v-text-secondary">
                  <li className="flex items-start gap-3">
                    <span className="text-v-error font-semibold mt-0.5">×</span>
                    <span>Repeated explanations every time a session resets</span>
                  </li>
                  <li className="flex items-start gap-3">
                    <span className="text-v-error font-semibold mt-0.5">×</span>
                    <span>Forgotten decisions and resurrected rejected ideas</span>
                  </li>
                  <li className="flex items-start gap-3">
                    <span className="text-v-error font-semibold mt-0.5">×</span>
                    <span>Conflicting assumptions hidden inside noisy logs</span>
                  </li>
                  <li className="flex items-start gap-3">
                    <span className="text-v-error font-semibold mt-0.5">×</span>
                    <span>Fragmented handoffs across editors and agents</span>
                  </li>
                </ul>
              </div>

              <div className="rounded-2xl border border-v-primary/50 bg-v-surface p-7">
                <h3 className="text-[20px] sm:text-[22px] font-semibold text-v-text mb-5">
                  With Vidurai
                </h3>
                <ul className="space-y-3.5 text-[16px] text-v-text-secondary">
                  <li className="flex items-start gap-3">
                    <span className="text-v-success font-semibold mt-0.5">✓</span>
                    <span>Persistent context compiled deterministically from local state</span>
                  </li>
                  <li className="flex items-start gap-3">
                    <span className="text-v-success font-semibold mt-0.5">✓</span>
                    <span>Protected decisions shielded from unconfirmed overwrites</span>
                  </li>
                  <li className="flex items-start gap-3">
                    <span className="text-v-success font-semibold mt-0.5">✓</span>
                    <span>Evidence-backed knowledge with explicit source citations</span>
                  </li>
                  <li className="flex items-start gap-3">
                    <span className="text-v-success font-semibold mt-0.5">✓</span>
                    <span>Structured continuity across Claude, Codex, and Cursor</span>
                  </li>
                </ul>
              </div>
            </div>
          </div>
        </section>

        {/* Section 4: Workflow & Core Capabilities */}
        <section className="bg-v-bg border-t border-v-border/70 py-20 sm:py-24 px-6">
          <div className="max-w-[1200px] mx-auto">
            {/* 4-step workflow bar */}
            <div className="relative grid grid-cols-1 md:grid-cols-4 gap-6 mb-16">
              <div className="hidden md:block absolute top-[19px] left-[8%] right-[8%] h-px bg-v-border" aria-hidden="true" />
              {WORKFLOW_STEPS.map((item) => (
                <div key={item.step} className="relative flex md:flex-col items-start md:items-center md:text-center gap-4 md:gap-3">
                  <span className="relative z-10 inline-flex items-center justify-center w-10 h-10 rounded-full bg-v-card border border-v-border text-xs font-mono font-semibold text-v-accent flex-shrink-0">
                    {item.step}
                  </span>
                  <div>
                    <h3 className="text-[18px] font-semibold text-v-text mb-1">{item.title}</h3>
                    <p className="text-sm text-v-text-muted leading-relaxed">{item.desc}</p>
                  </div>
                </div>
              ))}
            </div>

            {/* 2x2 capabilities grid */}
            <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
              {CAPABILITIES.map((cap) => (
                <div
                  key={cap.title}
                  className="v-card-lift rounded-2xl border border-v-border bg-v-surface p-7 flex flex-col h-full"
                >
                  <div className="w-11 h-11 rounded-xl bg-v-card border border-v-border flex items-center justify-center text-v-accent mb-5">
                    {cap.icon}
                  </div>
                  <h3 className="text-[20px] sm:text-[22px] font-semibold text-v-text mb-2.5">
                    {cap.title}
                  </h3>
                  <p className="text-[16px] text-v-text-secondary leading-relaxed">
                    {cap.desc}
                  </p>
                </div>
              ))}
            </div>
          </div>
        </section>

        {/* Section 5: Vismriti Signature Section */}
        <section className="bg-v-section border-t border-v-border/70 py-20 sm:py-24 px-6">
          <div className="max-w-[1200px] mx-auto grid grid-cols-1 lg:grid-cols-12 gap-12 items-center">
            <div className="lg:col-span-6">
              <p className="text-sm font-mono text-v-accent mb-3">Vismriti Lifecycle</p>
              <h2 className="text-[28px] sm:text-[40px] font-semibold tracking-tight text-v-text mb-3 leading-tight">
                विस्मृति भी विद्या है
              </h2>
              <p className="text-[20px] text-v-text-secondary mb-5">
                Forgetting too is knowledge.
              </p>
              <p className="text-[16px] sm:text-[18px] text-v-text-muted leading-relaxed max-w-lg">
                Memory without curation decays into noise. Vidurai consolidates repetitive logs into
                reversible archives while keeping confirmed decisions and open contradictions crisp.
              </p>
            </div>

            <div className="lg:col-span-6 flex justify-center">
              <svg
                viewBox="0 0 460 220"
                className="w-full max-w-[460px] h-auto rounded-2xl border border-v-border bg-v-surface p-4"
                role="img"
                aria-label="Scattered raw nodes filtered through a violet plane into aligned protected nodes"
              >
                {/* Scattered noisy nodes (left) */}
                <g fill="#8892A8" opacity="0.45">
                  <circle cx="48" cy="44" r="5" />
                  <circle cx="96" cy="36" r="4" />
                  <circle cx="64" cy="86" r="6" />
                  <circle cx="132" cy="70" r="4" />
                  <circle cx="40" cy="128" r="4" />
                  <circle cx="108" cy="118" r="5" />
                  <circle cx="76" cy="162" r="4" />
                  <circle cx="138" cy="154" r="5" />
                  <circle cx="54" cy="186" r="3.5" />
                  <circle cx="116" cy="184" r="4" />
                </g>

                {/* Subtle connecting flow lines */}
                <g stroke="#30364B" strokeWidth="1.2">
                  <line x1="138" y1="70" x2="230" y2="62" />
                  <line x1="114" y1="118" x2="230" y2="110" />
                  <line x1="143" y1="154" x2="230" y2="158" />
                  <line x1="230" y1="62" x2="328" y2="62" stroke="#7C3AED" strokeOpacity="0.65" />
                  <line x1="230" y1="110" x2="328" y2="110" stroke="#7C3AED" strokeOpacity="0.65" />
                  <line x1="230" y1="158" x2="328" y2="158" stroke="#7C3AED" strokeOpacity="0.65" />
                </g>

                {/* Filter plane */}
                <rect x="224" y="26" width="12" height="168" rx="6" fill="#7C3AED" fillOpacity="0.25" stroke="#A78BFA" strokeWidth="1.5" />

                {/* Clean aligned protected nodes (right) */}
                <g>
                  <rect x="330" y="48" width="90" height="28" rx="8" fill="#1D2336" stroke="#34D399" strokeOpacity="0.6" strokeWidth="1.2" />
                  <circle cx="346" cy="62" r="4" fill="#34D399" />
                  <rect x="358" y="59" width="46" height="6" rx="3" fill="#B8C0D4" opacity="0.7" />

                  <rect x="330" y="96" width="90" height="28" rx="8" fill="#1D2336" stroke="#A78BFA" strokeOpacity="0.6" strokeWidth="1.2" />
                  <circle cx="346" cy="110" r="4" fill="#A78BFA" />
                  <rect x="358" y="107" width="40" height="6" rx="3" fill="#B8C0D4" opacity="0.7" />

                  <rect x="330" y="144" width="90" height="28" rx="8" fill="#1D2336" stroke="#34D399" strokeOpacity="0.6" strokeWidth="1.2" />
                  <circle cx="346" cy="158" r="4" fill="#34D399" />
                  <rect x="358" y="155" width="48" height="6" rx="3" fill="#B8C0D4" opacity="0.7" />
                </g>
              </svg>
            </div>
          </div>
        </section>

        {/* Section 6: Local-First Trust & Verified Benchmarks */}
        <section className="bg-v-bg border-t border-v-border/70 py-20 sm:py-24 px-6">
          <div className="max-w-[1200px] mx-auto">
            <div className="grid grid-cols-1 lg:grid-cols-12 gap-12 items-start mb-14">
              <div className="lg:col-span-6">
                <h2 className="text-[28px] sm:text-[40px] font-semibold tracking-tight text-v-text mb-4">
                  Your project context. Your control.
                </h2>
                <p className="text-[16px] sm:text-[18px] text-v-text-secondary leading-relaxed mb-6">
                  Memories, decision records, search indexes, and cold archives live locally in
                  SQLite WAL under <code className="text-v-accent text-[15px]">~/.vidurai</code>.
                  Secret redaction and scoped credentials guard every context exchange.
                </p>
                <div className="rounded-xl border border-v-warning/30 bg-v-warning/[0.06] p-4 text-sm text-v-text-secondary leading-relaxed">
                  Local-first storage does not mean every connected AI client processes data locally.
                  External provider handling depends on your configured client and integrations.
                </div>
              </div>

              <div className="lg:col-span-6">
                <div className="rounded-2xl border border-v-border bg-v-surface p-6 space-y-4">
                  <div className="rounded-xl border border-v-border bg-v-card/70 p-4">
                    <div className="text-xs font-mono uppercase tracking-wider text-v-accent mb-3">
                      Your machine
                    </div>
                    <div className="grid grid-cols-2 gap-2.5 text-sm text-v-text">
                      <div className="rounded-lg border border-v-border bg-v-bg/60 px-3 py-2">Local memory</div>
                      <div className="rounded-lg border border-v-border bg-v-bg/60 px-3 py-2">Governance</div>
                      <div className="rounded-lg border border-v-border bg-v-bg/60 px-3 py-2">Context compiler</div>
                      <div className="rounded-lg border border-v-border bg-v-bg/60 px-3 py-2">Security controls</div>
                    </div>
                  </div>

                  <div className="flex items-center justify-center gap-2 text-xs font-mono text-v-text-muted py-1">
                    <span>↕</span>
                    <span>Scoped context exchange</span>
                    <span>↕</span>
                  </div>

                  <div className="rounded-xl border border-v-border bg-v-card/70 p-4">
                    <div className="text-xs font-mono uppercase tracking-wider text-v-text-muted mb-1.5">
                      Compatible AI clients
                    </div>
                    <div className="text-sm text-v-text-secondary">
                      Claude · Codex · Cursor · Local agents
                    </div>
                  </div>
                </div>
              </div>
            </div>

            {/* Quiet 2-metric verified benchmark strip */}
            <div className="rounded-2xl border border-v-border bg-v-section px-7 py-6 flex flex-col md:flex-row md:items-center md:justify-between gap-6">
              <div>
                <p className="text-xs font-mono uppercase tracking-wider text-v-text-muted mb-1">
                  Measured locally · Controlled synthetic benchmarks
                </p>
                <a
                  href="https://docs.vidurai.ai/architecture/vismriti-engine"
                  target="_blank"
                  rel="noopener noreferrer"
                  className="text-sm text-v-accent hover:underline"
                >
                  Inspect methodology in docs →
                </a>
              </div>

              <div className="flex flex-wrap items-center gap-10">
                <div>
                  <div className="text-3xl font-semibold tracking-tight tabular-nums text-v-text">
                    91.3%
                  </div>
                  <div className="text-xs text-v-text-muted">
                    Noise reduction · 265 → 23 active memories
                  </div>
                </div>
                <div>
                  <div className="text-3xl font-semibold tracking-tight tabular-nums text-v-text">
                    12.76 ms
                  </div>
                  <div className="text-xs text-v-text-muted">
                    P95 compilation · 265-item test fixture
                  </div>
                </div>
              </div>
            </div>
          </div>
        </section>

        {/* Section 7: 3-Step Quickstart + Final CTA */}
        <section id="quickstart" className="bg-v-section border-t border-v-border/70 py-20 sm:py-24 px-6">
          <div className="max-w-3xl mx-auto">
            <div className="text-center mb-12">
              <h2 className="text-[28px] sm:text-[40px] font-semibold tracking-tight text-v-text mb-3">
                Get started in minutes
              </h2>
              <p className="text-[16px] text-v-text-secondary">
                Python 3.12 · zero optional extras · no running LLM required.
              </p>
            </div>

            <div className="space-y-6 mb-10">
              <div>
                <p className="text-sm font-medium text-v-text mb-2">1. Install Vidurai</p>
                <CodeBlock label="bash" compact>pipx install vidurai</CodeBlock>
              </div>
              <div>
                <p className="text-sm font-medium text-v-text mb-2">2. Initialize and verify your workspace</p>
                <CodeBlock label="bash" compact>{`vidurai init --path .
vidurai doctor --path .`}</CodeBlock>
              </div>
              <div>
                <p className="text-sm font-medium text-v-text mb-2">3. Compile your project brief</p>
                <CodeBlock label="bash" compact>vidurai resume --path .</CodeBlock>
              </div>
            </div>

            <div className="text-center mb-20">
              <a
                href="https://docs.vidurai.ai/quickstart"
                target="_blank"
                rel="noopener noreferrer"
                className="text-[15px] text-v-accent hover:underline"
              >
                Read the full quickstart →
              </a>
            </div>

            {/* Final CTA */}
            <div className="pt-14 border-t border-v-border/70 text-center">
              <h2 className="text-[28px] sm:text-[40px] font-semibold tracking-tight text-v-text mb-6">
                Give your agents continuity.
              </h2>
              <div className="flex flex-wrap items-center justify-center gap-3">
                <Button href="https://docs.vidurai.ai/quickstart" external variant="primary">
                  Get started →
                </Button>
                <Button href="https://github.com/chandantochandan/vidurai" external variant="secondary">
                  View on GitHub
                </Button>
              </div>
            </div>
          </div>
        </section>
      </main>

      <Footer />
    </>
  )
}
