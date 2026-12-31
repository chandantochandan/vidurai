import Link from 'next/link'

export default function Footer() {
  return (
    <footer className="mt-auto border-t border-white/[0.08] bg-vidurai-canvas">
      <div className="max-w-5xl mx-auto px-6 py-8 flex flex-col sm:flex-row items-center justify-between gap-4 text-sm text-vidurai-muted">
        <span>Vidurai · MIT License</span>
        <div className="flex items-center gap-5">
          <a
            href="https://docs.vidurai.ai"
            target="_blank"
            rel="noopener noreferrer"
            className="hover:text-vidurai-text transition-colors"
          >
            Docs
          </a>
          <span className="text-slate-700" aria-hidden="true">·</span>
          <Link href="/changelog/" className="hover:text-vidurai-text transition-colors">
            Changelog
          </Link>
          <span className="text-slate-700" aria-hidden="true">·</span>
          <a
            href="https://github.com/chandantochandan/vidurai"
            target="_blank"
            rel="noopener noreferrer"
            className="hover:text-vidurai-text transition-colors"
          >
            GitHub
          </a>
        </div>
      </div>
    </footer>
  )
}
