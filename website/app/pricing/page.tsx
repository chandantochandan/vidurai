import type { Metadata } from 'next'
import Header from '@/components/Header'
import Footer from '@/components/Footer'
import Button from '@/components/Button'

export const metadata: Metadata = {
  title: 'Pricing — Vidurai',
  description: 'Vidurai v3.0.0-beta.1 pricing plans. Free and MIT open source for individual developers; enterprise Tenant Intelligence Contracts available.',
  alternates: {
    canonical: '/pricing/',
  },
  openGraph: {
    title: 'Pricing — Vidurai',
    description: 'Free and MIT open source for individual developers; local-first context intelligence & governance.',
    url: 'https://vidurai.ai/pricing/',
  },
}

const check = (
  <svg className="w-4 h-4 text-[#A78BFA] mt-0.5 flex-shrink-0" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round">
    <polyline points="20 6 9 17 4 12" />
  </svg>
)

const mutedCheck = (
  <svg className="w-4 h-4 text-slate-600 mt-0.5 flex-shrink-0" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round">
    <polyline points="20 6 9 17 4 12" />
  </svg>
)

export default function Pricing() {
  return (
    <>
      <Header />

      <main className="flex-1 bg-vidurai-canvas">
        <div className="max-w-6xl mx-auto px-6 py-16 sm:py-20">
          <div className="text-center max-w-2xl mx-auto mb-14">
            <h1 className="text-3xl sm:text-4xl lg:text-5xl font-semibold tracking-tight text-vidurai-text mb-4">
              Pricing
            </h1>
            <p className="text-base text-vidurai-muted">
              Built for developers first. Simple, local-first, and open source.
            </p>
          </div>

          {/* Tier cards — flex-col h-full + mt-auto locks CTAs to exact bottom line */}
          <div className="grid grid-cols-1 md:grid-cols-3 gap-6 mb-20">
            {/* Community */}
            <div className="rounded-xl p-7 bg-[#111521] border border-[#7C6BFF]/50 flex flex-col h-full">
              <div className="mb-6">
                <h2 className="text-xl font-semibold text-vidurai-text mb-1">Community</h2>
                <p className="text-sm text-vidurai-muted">For individual developers</p>
              </div>
              <div className="mb-7">
                <div className="text-4xl font-semibold text-[#A78BFA] tabular-nums">Free</div>
                <p className="text-xs text-slate-400 mt-1">MIT Open Source · Forever</p>
              </div>
              <ul className="space-y-3 text-sm text-slate-300">
                <li className="flex items-start gap-2.5">{check}<span>Local SQLite WAL store (schema v15) + FTS5</span></li>
                <li className="flex items-start gap-2.5">{check}<span>31-tool permissioned stdio MCP gateway</span></li>
                <li className="flex items-start gap-2.5">{check}<span>Structured ADRs &amp; <code className="text-slate-200">vidurai resume</code></span></li>
                <li className="flex items-start gap-2.5">{check}<span>Vismriti 3.0 reversible hygiene &amp; safe backups</span></li>
                <li className="flex items-start gap-2.5">{check}<span>Optional local AI runtime (<code className="text-slate-200">LOCAL_ONLY</code>)</span></li>
              </ul>
              <div className="mt-auto pt-8">
                <Button href="https://github.com/chandantochandan/vidurai" external variant="primary" className="w-full">
                  Get Started on GitHub
                </Button>
              </div>
            </div>

            {/* Pro */}
            <div className="rounded-xl p-7 bg-[#111521] border border-white/[0.08] flex flex-col h-full">
              <div className="mb-6">
                <h2 className="text-xl font-semibold text-vidurai-text mb-1">Pro</h2>
                <p className="text-sm text-vidurai-muted">For power users &amp; small teams</p>
              </div>
              <div className="mb-7">
                <div className="text-4xl font-semibold text-slate-400">Soon</div>
                <p className="text-xs text-slate-500 mt-1">Planned post-beta</p>
              </div>
              <ul className="space-y-3 text-sm text-slate-400">
                <li className="flex items-start gap-2.5">{mutedCheck}<span>Multi-project governance presets</span></li>
                <li className="flex items-start gap-2.5">{mutedCheck}<span>Rich decision timelines &amp; drift views</span></li>
                <li className="flex items-start gap-2.5">{mutedCheck}<span>Team context export bundles</span></li>
                <li className="flex items-start gap-2.5">{mutedCheck}<span>Priority release updates</span></li>
              </ul>
              <div className="mt-auto pt-8">
                <button
                  disabled
                  className="w-full inline-flex items-center justify-center px-5 py-2.5 rounded-lg text-sm font-medium bg-white/[0.04] border border-white/[0.08] text-slate-500 cursor-not-allowed"
                >
                  Coming Soon
                </button>
              </div>
            </div>

            {/* Enterprise */}
            <div className="rounded-xl p-7 bg-[#111521] border border-white/[0.08] flex flex-col h-full">
              <div className="mb-6">
                <h2 className="text-xl font-semibold text-vidurai-text mb-1">Enterprise</h2>
                <p className="text-sm text-vidurai-muted">For regulated organizations</p>
              </div>
              <div className="mb-7">
                <div className="text-4xl font-semibold text-vidurai-text">Custom</div>
                <p className="text-xs text-slate-400 mt-1">Self-hosted / on-prem</p>
              </div>
              <ul className="space-y-3 text-sm text-slate-300">
                <li className="flex items-start gap-2.5">{check}<span>Tenant Intelligence Contracts (AI-00)</span></li>
                <li className="flex items-start gap-2.5">{check}<span>State-bound Class A–D approvals</span></li>
                <li className="flex items-start gap-2.5">{check}<span>Custom BusinessAppAdapter integrations</span></li>
                <li className="flex items-start gap-2.5">{check}<span>Security reviews &amp; dedicated support</span></li>
              </ul>
              <div className="mt-auto pt-8">
                <Button href="mailto:contact@vidurai.ai" external variant="secondary" className="w-full">
                  Contact Us
                </Button>
              </div>
            </div>
          </div>

          {/* FAQ */}
          <div className="max-w-4xl mx-auto">
            <h2 className="text-2xl sm:text-3xl font-semibold tracking-tight text-vidurai-text text-center mb-8">
              Frequently Asked Questions
            </h2>
            <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
              <div className="v-card rounded-xl p-6">
                <h3 className="text-base font-semibold text-vidurai-text mb-2">
                  Is Vidurai open source?
                </h3>
                <p className="text-sm text-vidurai-muted leading-relaxed">
                  Yes. Vidurai is MIT-licensed and available on GitHub so you can audit every security
                  invariant, sanitizer rule, and SQLite migration directly.
                </p>
              </div>

              <div className="v-card rounded-xl p-6">
                <h3 className="text-base font-semibold text-vidurai-text mb-2">
                  Does my data leave my machine?
                </h3>
                <p className="text-sm text-vidurai-muted leading-relaxed">
                  No. Memories, decisions, indexes, and cold archives stay under <code className="text-slate-200">~/.vidurai</code>.
                  Optional AI calls enforce strict <code className="text-slate-200">LOCAL_ONLY</code> loopback validation
                  with zero silent cloud fallback.
                </p>
              </div>

              <div className="v-card rounded-xl p-6">
                <h3 className="text-base font-semibold text-vidurai-text mb-2">
                  Can I use Vidurai at work?
                </h3>
                <p className="text-sm text-vidurai-muted leading-relaxed">
                  Yes. Because it runs locally with unified secret redaction and scoped MCP credentials,
                  it fits teams with strict proprietary-code policies.
                </p>
              </div>

              <div className="v-card rounded-xl p-6">
                <h3 className="text-base font-semibold text-vidurai-text mb-2">
                  Which AI tools does Vidurai work with?
                </h3>
                <p className="text-sm text-vidurai-muted leading-relaxed">
                  Connect MCP-compatible tools (Claude Desktop, Codex, Cursor) via <code className="text-slate-200">vidurai mcp-gateway</code>,
                  or pipe JSON from <code className="text-slate-200">vidurai resume --json</code>. Browser extension and proxy are frozen prototypes.
                </p>
              </div>
            </div>
          </div>
        </div>
      </main>

      <Footer />
    </>
  )
}
