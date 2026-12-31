import Header from '@/components/Header'
import Footer from '@/components/Footer'
import Hero from '@/components/Hero'
import CodeBlock from '@/components/CodeBlock'

const PILLARS = [
  {
    title: 'Cross-Agent Continuity',
    body: 'Switch between Claude, Cursor, or local models with verified project briefs and ADR history.',
    icon: (
      <svg className="w-5 h-5" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.75" strokeLinecap="round" strokeLinejoin="round">
        <path d="M12 2L2 7l10 5 10-5-10-5z" />
        <path d="M2 17l10 5 10-5" />
        <path d="M2 12l10 5 10-5" />
      </svg>
    ),
  },
  {
    title: 'Reversible Forgetting',
    body: 'Vismriti 3.0 compacts repetitive log noise into .jsonl.gz archives while protecting confirmed decisions.',
    icon: (
      <svg className="w-5 h-5" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.75" strokeLinecap="round" strokeLinejoin="round">
        <rect x="2" y="4" width="20" height="5" rx="1" />
        <path d="M4 9v9a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V9" />
        <path d="M10 13h4" />
      </svg>
    ),
  },
  {
    title: 'Local Trust Boundary',
    body: 'Runs 100% locally in SQLite WAL with unified secret redaction and optional LOCAL_ONLY LLM support.',
    icon: (
      <svg className="w-5 h-5" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.75" strokeLinecap="round" strokeLinejoin="round">
        <path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z" />
        <path d="m9 12 2 2 4-4" />
      </svg>
    ),
  },
]

const BENCHMARKS = [
  { value: '91.3%', label: 'Noise reduced' },
  { value: '100%', label: 'Decision survival' },
  { value: '12.76 ms', label: 'P95 local compile' },
  { value: '0', label: 'Cloud uploads' },
]

export default function Home() {
  return (
    <>
      <Header />

      <main className="flex-1 bg-vidurai-canvas">
        {/* Section 1: Code-First Hero */}
        <Hero />

        {/* Section 2: 3 Minimal Pillars */}
        <section className="border-t border-white/[0.06]">
          <div className="max-w-5xl mx-auto px-6 py-20 sm:py-24">
            <div className="grid grid-cols-1 md:grid-cols-3 gap-10">
              {PILLARS.map((pillar) => (
                <div key={pillar.title} className="flex flex-col">
                  <div className="w-9 h-9 rounded-lg border border-white/[0.1] bg-[#111521] flex items-center justify-center text-[#A78BFA] mb-4">
                    {pillar.icon}
                  </div>
                  <h2 className="text-base font-semibold text-vidurai-text mb-2">
                    {pillar.title}
                  </h2>
                  <p className="text-sm text-slate-400 leading-relaxed">
                    {pillar.body}
                  </p>
                </div>
              ))}
            </div>
          </div>
        </section>

        {/* Section 3: Compact Benchmark Strip */}
        <section className="border-t border-white/[0.06]">
          <div className="max-w-5xl mx-auto px-6 py-16 sm:py-20">
            <div className="grid grid-cols-2 sm:grid-cols-4 gap-8 text-left">
              {BENCHMARKS.map((stat) => (
                <div key={stat.label}>
                  <div className="text-3xl sm:text-4xl font-semibold tracking-tight tabular-nums text-vidurai-text mb-1">
                    {stat.value}
                  </div>
                  <div className="text-sm text-slate-400">
                    {stat.label}
                  </div>
                </div>
              ))}
            </div>
            <p className="mt-6 text-xs text-slate-500">
              Reproducible offline synthetic benchmark (
              <code className="text-slate-400">python -m vidurai.eval.vismriti_benchmark</code>
              ).{' '}
              <a
                href="https://docs.vidurai.ai/architecture/overview"
                target="_blank"
                rel="noopener noreferrer"
                className="text-[#A78BFA] hover:underline"
              >
                Methodology &amp; architecture →
              </a>
            </p>
          </div>
        </section>

        {/* Section 4: 3-Command Quickstart */}
        <section className="border-t border-white/[0.06]">
          <div className="max-w-5xl mx-auto px-6 py-20 sm:py-24">
            <h2 className="text-xl sm:text-2xl font-semibold tracking-tight text-vidurai-text mb-5">
              Quickstart
            </h2>
            <div className="max-w-3xl">
              <CodeBlock label="bash" compact>
                {'pipx install vidurai && vidurai init && vidurai resume'}
              </CodeBlock>
              <p className="mt-4 text-sm text-slate-400">
                Ready for Claude Desktop, Codex, or Cursor?{' '}
                <a
                  href="https://docs.vidurai.ai/quickstart"
                  target="_blank"
                  rel="noopener noreferrer"
                  className="text-[#A78BFA] hover:underline"
                >
                  Full MCP setup guide →
                </a>
              </p>
            </div>
          </div>
        </section>
      </main>

      <Footer />
    </>
  )
}
