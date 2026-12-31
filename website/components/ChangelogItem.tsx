import { ReactNode } from 'react'

interface ChangelogItemProps {
  version: string
  title: string
  date?: string
  latest?: boolean
  children: ReactNode
}

export default function ChangelogItem({ version, title, date, latest = false, children }: ChangelogItemProps) {
  return (
    <article className="v-card rounded-xl p-6 sm:p-7 mb-5">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-2 pb-4 mb-4 border-b border-white/[0.06]">
        <div className="flex items-center gap-3">
          <span className={`px-2.5 py-1 rounded-md text-xs font-mono font-semibold border ${
            latest
              ? 'bg-[#7C6BFF]/15 text-[#A78BFA] border-[#7C6BFF]/40'
              : 'bg-white/[0.04] text-slate-300 border-white/[0.1]'
          }`}>
            {version}
          </span>
          <h2 className="text-lg font-semibold text-vidurai-text">
            {title}
          </h2>
        </div>
        {date && (
          <span className="text-xs font-mono text-slate-500">
            {date}
          </span>
        )}
      </div>
      <div className="text-sm text-vidurai-muted leading-relaxed space-y-2">
        {children}
      </div>
    </article>
  )
}
