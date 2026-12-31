import Link from 'next/link'

export default function Header() {
  return (
    <header className="sticky top-0 z-50 backdrop-blur-md bg-[#090B11]/85 border-b border-white/[0.08]">
      <nav className="max-w-6xl mx-auto px-6 h-16 flex items-center justify-between">
        <Link href="/" className="flex items-center gap-2.5 hover:opacity-90 transition-opacity">
          <img
            src="/vidurai-mark.svg"
            alt="Vidurai"
            width={30}
            height={30}
            className="w-[30px] h-[30px] flex-shrink-0"
          />
          <span className="text-[17px] font-semibold tracking-tight text-vidurai-text">
            Vidurai
          </span>
          <span className="hidden sm:inline-block ml-1 px-2 py-0.5 text-[11px] font-mono rounded-full border border-white/[0.1] text-vidurai-accent bg-[#7C6BFF]/10">
            v3.0-beta
          </span>
        </Link>

        <div className="flex items-center gap-5 sm:gap-7">
          <Link href="/pricing/" className="text-sm text-vidurai-muted hover:text-vidurai-text transition-colors">
            Pricing
          </Link>
          <Link href="/changelog/" className="text-sm text-vidurai-muted hover:text-vidurai-text transition-colors">
            Changelog
          </Link>
          <a
            href="https://docs.vidurai.ai"
            target="_blank"
            rel="noopener noreferrer"
            className="text-sm text-vidurai-muted hover:text-vidurai-text transition-colors"
          >
            Docs
          </a>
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
