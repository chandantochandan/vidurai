import Link from 'next/link'

export default function Header() {
  return (
    <header className="sticky top-0 z-50 backdrop-blur-md bg-[#090B11]/85 border-b border-white/[0.08]">
      <nav className="max-w-5xl mx-auto px-6 h-16 flex items-center justify-between">
        <Link href="/" className="flex items-center gap-2.5 hover:opacity-90 transition-opacity">
          <img
            src="/vidurai-mark.svg"
            alt="Vidurai"
            width={28}
            height={28}
            className="w-7 h-7 flex-shrink-0"
          />
          <span className="text-[16px] font-semibold tracking-tight text-vidurai-text">
            Vidurai
          </span>
        </Link>

        <div className="flex items-center gap-6">
          <a
            href="https://docs.vidurai.ai"
            target="_blank"
            rel="noopener noreferrer"
            className="text-sm text-vidurai-muted hover:text-vidurai-text transition-colors"
          >
            Docs
          </a>
          <Link href="/changelog/" className="text-sm text-vidurai-muted hover:text-vidurai-text transition-colors">
            Changelog
          </Link>
          <a
            href="https://github.com/chandantochandan/vidurai"
            target="_blank"
            rel="noopener noreferrer"
            className="text-sm text-vidurai-muted hover:text-vidurai-text transition-colors"
          >
            GitHub
          </a>
        </div>
      </nav>
    </header>
  )
}
