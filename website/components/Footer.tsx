import Link from 'next/link'

export default function Footer() {
  return (
    <footer className="mt-auto border-t border-white/[0.08] bg-vidurai-footer">
      <div className="max-w-6xl mx-auto px-6 py-10 flex flex-col sm:flex-row items-center justify-between gap-6">
        <div className="flex items-center gap-2.5 text-sm text-vidurai-muted">
          <img src="/vidurai-mark.svg" alt="Vidurai" width={22} height={22} className="w-[22px] h-[22px]" />
          <span>Vidurai — local-first context intelligence &amp; governance.</span>
        </div>

        <div className="flex flex-wrap items-center justify-center gap-6 text-sm">
          <Link href="/" className="text-vidurai-muted hover:text-vidurai-text transition-colors">
            Home
          </Link>
          <Link href="/pricing/" className="text-vidurai-muted hover:text-vidurai-text transition-colors">
            Pricing
          </Link>
          <Link href="/changelog/" className="text-vidurai-muted hover:text-vidurai-text transition-colors">
            Changelog
          </Link>
          <a
            href="https://docs.vidurai.ai"
            target="_blank"
            rel="noopener noreferrer"
            className="text-vidurai-muted hover:text-vidurai-text transition-colors"
          >
            Docs
          </a>
          <a
            href="https://github.com/chandantochandan/vidurai"
            target="_blank"
            rel="noopener noreferrer"
            className="text-vidurai-muted hover:text-vidurai-text transition-colors"
          >
            GitHub
          </a>
        </div>

        <p className="text-xs text-slate-500">
          विस्मृति भी विद्या है · MIT License
        </p>
      </div>
    </footer>
  )
}
