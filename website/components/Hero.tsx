import Button from './Button'

export default function Hero() {
  return (
    <section className="relative overflow-hidden bg-v-bg">
      {/* Subtle centered purple radial glow */}
      <div
        className="pointer-events-none absolute inset-x-0 top-0 h-[500px]"
        style={{
          background:
            'radial-gradient(50% 50% at 50% 10%, rgba(124, 58, 237, 0.16) 0%, rgba(11, 13, 25, 0) 75%)',
        }}
      />

      <div className="relative max-w-[1200px] mx-auto px-6 pt-14 pb-10 sm:pt-16 sm:pb-12 text-center">
        <div className="inline-flex items-center gap-2 mb-5 px-3 py-1 rounded-full border border-v-border bg-v-surface text-xs font-mono text-v-accent">
          <span className="w-1.5 h-1.5 rounded-full bg-v-success" />
          v3.0 Developer Beta
        </div>

        <h1 className="max-w-[850px] mx-auto text-[36px] sm:text-[52px] lg:text-[64px] font-semibold tracking-tight leading-[1.08] text-v-text mb-5 text-balance">
          Your AI agents should remember your project.{' '}
          <span className="text-v-accent">Vidurai gives them continuity.</span>
        </h1>

        <p className="max-w-2xl mx-auto text-[16px] sm:text-[18px] text-v-text-secondary leading-relaxed mb-7">
          Local-first context, protected architectural decisions, and governed handoffs—across
          every session and AI coding agent you use.
        </p>

        <div className="flex flex-wrap items-center justify-center gap-3 mb-4">
          <Button href="#quickstart" variant="primary">
            Get started →
          </Button>
          <Button href="https://github.com/chandantochandan/vidurai" external variant="secondary">
            View on GitHub ↗
          </Button>
        </div>

        <p className="text-xs sm:text-sm text-v-text-muted">
          Local-first · Open source · No mandatory LLM
        </p>
      </div>
    </section>
  )
}
