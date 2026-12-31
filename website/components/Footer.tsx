import Link from 'next/link'

export default function Footer() {
  return (
    <footer className="mt-auto border-t border-v-border bg-v-section">
      <div className="max-w-[1200px] mx-auto px-6 py-14">
        <div className="grid grid-cols-2 sm:grid-cols-4 gap-10 pb-12 border-b border-v-border/70">
          <div className="col-span-2 sm:col-span-1">
            <Link href="/" className="inline-flex items-center gap-2.5 mb-3">
              <img src="/vidurai-mark.svg" alt="Vidurai" width={24} height={24} className="w-6 h-6" />
              <span className="text-[16px] font-semibold text-v-text">Vidurai</span>
            </Link>
            <p className="text-sm text-v-text-muted leading-relaxed">
              Local-first context intelligence and governance for AI coding agents.
            </p>
          </div>

          <div>
            <h3 className="text-xs font-semibold uppercase tracking-wider text-v-text-muted mb-4">
              Product
            </h3>
            <ul className="space-y-2.5 text-sm">
              <li>
                <Link href="/#product" className="text-v-text-secondary hover:text-v-text transition-colors">
                  Overview
                </Link>
              </li>
              <li>
                <Link href="/changelog/" className="text-v-text-secondary hover:text-v-text transition-colors">
                  Changelog
                </Link>
              </li>
            </ul>
          </div>

          <div>
            <h3 className="text-xs font-semibold uppercase tracking-wider text-v-text-muted mb-4">
              Developers
            </h3>
            <ul className="space-y-2.5 text-sm">
              <li>
                <a href="https://docs.vidurai.ai" target="_blank" rel="noopener noreferrer" className="text-v-text-secondary hover:text-v-text transition-colors">
                  Documentation
                </a>
              </li>
              <li>
                <a href="https://docs.vidurai.ai/quickstart" target="_blank" rel="noopener noreferrer" className="text-v-text-secondary hover:text-v-text transition-colors">
                  Quickstart
                </a>
              </li>
              <li>
                <a href="https://github.com/chandantochandan/vidurai" target="_blank" rel="noopener noreferrer" className="text-v-text-secondary hover:text-v-text transition-colors">
                  GitHub
                </a>
              </li>
            </ul>
          </div>

          <div>
            <h3 className="text-xs font-semibold uppercase tracking-wider text-v-text-muted mb-4">
              Community
            </h3>
            <ul className="space-y-2.5 text-sm">
              <li>
                <a href="https://discord.gg/DHdgS8eA" target="_blank" rel="noopener noreferrer" className="text-v-text-secondary hover:text-v-text transition-colors">
                  Discord
                </a>
              </li>
              <li>
                <a href="https://github.com/chandantochandan/vidurai/issues" target="_blank" rel="noopener noreferrer" className="text-v-text-secondary hover:text-v-text transition-colors">
                  Contribute
                </a>
              </li>
            </ul>
          </div>
        </div>

        <div className="pt-6 flex flex-col sm:flex-row items-center justify-between gap-3 text-sm text-v-text-muted">
          <span>Vidurai · विस्मृति भी विद्या है — Forgetting too is knowledge.</span>
          <span>MIT License</span>
        </div>
      </div>
    </footer>
  )
}
